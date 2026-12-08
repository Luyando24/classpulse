export default function BrandMark({ className = "h-10 w-10", inverse = false }) {
  return (
    <svg viewBox="0 0 400 400" className={className} role="img" aria-label="ClassPulse">
      <rect x="36" y="36" width="328" height="328" rx="92" fill={inverse ? "#FFCC00" : "#0B0F1A"} />
      <path
        d="M96 212h50l26-64 40 134 34-98 20 28h38"
        fill="none"
        stroke={inverse ? "#0B0F1A" : "#FFCC00"}
        strokeWidth="30"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}
