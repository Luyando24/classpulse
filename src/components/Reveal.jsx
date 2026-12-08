export default function Reveal({ children, className = "", delay = 0, as: Tag = "div", ...rest }) {
  return (
    <Tag
      className={`animate-fade-in-up ${className}`}
      style={delay ? { animationDelay: `${delay}ms` } : undefined}
      {...rest}
    >
      {children}
    </Tag>
  );
}
