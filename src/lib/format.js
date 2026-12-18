export function fmtPct(value, digits = 1) {
  return value === null || value === undefined ? "—" : `${Number(value).toFixed(digits)}%`;
}

export function shortDate(iso) {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
}

export function shortDateTime(iso) {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString(undefined, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
}

export function errorText(err) {
  if (!err) return "";
  const errors = err?.data?.detail?.errors;
  if (Array.isArray(errors)) return errors.join("; ");
  return err.message || "Something went wrong";
}

export function errorList(err) {
  const errors = err?.data?.detail?.errors;
  if (Array.isArray(errors)) return errors;
  if (err?.message) return [err.message];
  return ["Something went wrong"];
}
