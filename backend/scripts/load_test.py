"""Simple load test for dashboards and chat (Thesis Table in 6.2: performance row).

Simulates concurrent teacher and student users against a running API server and
reports request counts, errors and latency percentiles per endpoint.

Example (against the dev server on :8000, 20 concurrent users, 3 cycles):
    LOAD_TEST_PASSWORD=ChangeMe123 python scripts/load_test.py --users 20 --cycles 3

Each worker logs in as its own student (student1..studentN by default) and shares
the teacher account. Chat requests are real POSTs and may be stored depending on
each student's chat consent, so point this at a staging or dev database.
"""

import argparse
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

import httpx  # noqa: E402


def _percentile(sorted_values: list[float], pct: float) -> float:
    if not sorted_values:
        return 0.0
    if len(sorted_values) == 1:
        return sorted_values[0]
    rank = (len(sorted_values) - 1) * (pct / 100.0)
    low = int(rank)
    high = min(low + 1, len(sorted_values) - 1)
    frac = rank - low
    return sorted_values[low] + (sorted_values[high] - sorted_values[low]) * frac


def _login(client: httpx.Client, email: str, password: str) -> str:
    res = client.post("/auth/login", json={"email": email, "password": password})
    res.raise_for_status()
    return res.json()["token"]


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description="Concurrent load test for dashboards and chat.")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000/api")
    parser.add_argument("--users", type=int, default=20, help="Concurrent virtual users.")
    parser.add_argument("--cycles", type=int, default=3, help="Full request mix per user.")
    parser.add_argument("--students", type=int, default=20, help="Distinct student accounts used by workers.")
    parser.add_argument("--student-template", default="student{n}@example.com")
    parser.add_argument("--teacher-email", default="teacher@example.com")
    parser.add_argument("--password", default=os.getenv("LOAD_TEST_PASSWORD", ""))
    parser.add_argument("--term", type=int, default=1)
    parser.add_argument("--subject", default="Mathematics", help="Subject used for the what-if request.")
    parser.add_argument("--chat-message", default="How am I doing in Mathematics?")
    parser.add_argument("--timeout", type=float, default=30.0)
    args = parser.parse_args(argv)

    if not args.password:
        raise SystemExit("Provide --password or set LOAD_TEST_PASSWORD.")

    client = httpx.Client(base_url=args.base_url, timeout=args.timeout)
    try:
        teacher_token = _login(client, args.teacher_email, args.password)
        teacher_headers = {"Authorization": f"Bearer {teacher_token}"}
        classes = client.get("/teacher/classes", headers=teacher_headers).json()
        if not classes:
            raise SystemExit("Teacher account has no classes to load-test.")
        class_id = classes[0]["id"]

        n_students = max(1, min(args.students, args.users))
        student_tokens = []
        for i in range(1, n_students + 1):
            email = args.student_template.format(n=i)
            try:
                student_tokens.append(_login(client, email, args.password))
            except httpx.HTTPStatusError as exc:
                print(f"Skipping student {email}: login failed ({exc.response.status_code})")
        if not student_tokens:
            raise SystemExit("No student accounts could log in.")
    finally:
        client.close()

    results: dict[str, list[dict]] = {}
    lock = threading.Lock()

    def record(label: str, status: int, latency_ms: float, error: str = "") -> None:
        with lock:
            results.setdefault(label, []).append(
                {"status": status, "latency_ms": latency_ms, "error": error, "ok": 200 <= status < 300}
            )

    def cycle(worker_idx: int) -> None:
        student_token = student_tokens[worker_idx % len(student_tokens)]
        student_headers = {"Authorization": f"Bearer {student_token}"}
        with httpx.Client(base_url=args.base_url, timeout=args.timeout) as c:
            for _ in range(args.cycles):
                requests = [
                    ("teacher overview", "GET", f"/teacher/classes/{class_id}/overview?term={args.term}", teacher_headers, None),
                    ("teacher risk list", "GET", f"/teacher/classes/{class_id}/risk?term={args.term}", teacher_headers, None),
                    ("student summary", "GET", "/student/me/summary", student_headers, None),
                    ("student what-if", "GET", f"/student/me/what-if?subject={args.subject}&target=70", student_headers, None),
                    ("student chat", "POST", "/student/me/chat", student_headers, {"message": args.chat_message}),
                ]
                for label, method, path, headers, body in requests:
                    start = time.perf_counter()
                    status, error = 0, ""
                    try:
                        res = c.request(method, path, headers=headers, json=body)
                        status = res.status_code
                    except Exception as exc:  # noqa: BLE001 - count transport errors in the report
                        error = f"{type(exc).__name__}: {exc}"
                    record(label, status, (time.perf_counter() - start) * 1000, error)

    started = time.perf_counter()
    with ThreadPoolExecutor(max_workers=args.users) as pool:
        futures = [pool.submit(cycle, i) for i in range(args.users)]
        for future in futures:
            future.result()
    wall = time.perf_counter() - started

    lines = [
        f"Load test: {args.users} concurrent users x {args.cycles} cycles, wall time {wall:.2f}s",
        "",
        "| Endpoint | Requests | OK | Errors | Non-2xx | Mean ms | p50 ms | p95 ms | p99 ms | Max ms |",
        "| :---- | ----: | ----: | ----: | ----: | ----: | ----: | ----: | ----: | ----: |",
    ]
    total_requests = 0
    total_errors = 0
    for label in ["teacher overview", "teacher risk list", "student summary", "student what-if", "student chat"]:
        entries = results.get(label, [])
        if not entries:
            continue
        latencies = sorted(e["latency_ms"] for e in entries)
        errors = [e for e in entries if not e["ok"]]
        non_2xx = [e for e in errors if e["status"] != 0]
        total_requests += len(entries)
        total_errors += len(errors)
        lines.append(
            f"| {label} | {len(entries)} | {len(entries) - len(errors)} | {len(errors)} | {len(non_2xx)} | "
            f"{sum(latencies) / len(latencies):.1f} | {_percentile(latencies, 50):.1f} | "
            f"{_percentile(latencies, 95):.1f} | {_percentile(latencies, 99):.1f} | {latencies[-1]:.1f} |"
        )
    lines += [
        "",
        f"Total requests: {total_requests} in {wall:.2f}s ({total_requests / wall:.1f} req/s), errors: {total_errors}",
    ]
    status_counts: dict[tuple[str, int], int] = {}
    for label, entries in results.items():
        for e in entries:
            if not e["ok"]:
                status_counts[(label, e["status"])] = status_counts.get((label, e["status"]), 0) + 1
    if status_counts:
        lines.append("Error breakdown: " + ", ".join(f"{label} -> {code} x{count}" for (label, code), count in sorted(status_counts.items())))
    text = "\n".join(lines) + "\n"
    print(text)


if __name__ == "__main__":
    main()
