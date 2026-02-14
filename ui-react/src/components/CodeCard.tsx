import { useState } from "react";

export function CodeCard(props: { title: string; subtitle?: string; cmd: string }) {
  const [copied, setCopied] = useState(false);

  async function copy() {
    try {
      await navigator.clipboard.writeText(props.cmd);
      setCopied(true);
      setTimeout(() => setCopied(false), 900);
    } catch {
      setCopied(false);
    }
  }

  return (
    <div className="card" style={{ background: "rgba(255,255,255,0.04)" }}>
      <div className="row" style={{ justifyContent: "space-between" }}>
        <div>
          <div className="cardTitle">{props.title}</div>
          {props.subtitle ? <div className="sub">{props.subtitle}</div> : null}
        </div>
        <button className="btn" onClick={copy}>
          {copied ? "Copied" : "Copy"}
        </button>
      </div>
      <pre
        style={{
          marginTop: 10,
          marginBottom: 0,
          whiteSpace: "pre-wrap",
          color: "rgba(255,255,255,0.78)",
          fontSize: 12,
        }}
        className="mono"
      >
        {props.cmd}
      </pre>
    </div>
  );
}

