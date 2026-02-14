export function StatusPill(props: { label: string; ok?: boolean; detail?: string }) {
  const color = props.ok ? "var(--good)" : "var(--bad)";
  return (
    <span className="pill" title={props.detail ?? ""}>
      <span className="dot" style={{ background: color }} />
      <span>{props.label}</span>
    </span>
  );
}
