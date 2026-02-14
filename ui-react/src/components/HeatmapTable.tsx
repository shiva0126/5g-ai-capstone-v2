type HeatmapProps = {
  labels: (string | number)[];
  matrix: number[][];
  title?: string;
};

function cellColor(v: number, vmax: number) {
  if (vmax <= 0) return "rgba(255,255,255,0.04)";
  const t = Math.max(0, Math.min(1, v / vmax));
  // teal-blue scale
  const a = 0.08 + 0.55 * t;
  return `rgba(126,240,255,${a})`;
}

export function HeatmapTable(props: HeatmapProps) {
  const vmax = Math.max(0, ...props.matrix.flat().map((x) => Number(x) || 0));
  return (
    <div className="card">
      <div className="cardTitle">{props.title ?? "Confusion Matrix"}</div>
      <div style={{ overflowX: "auto" }}>
        <table className="table">
          <thead>
            <tr>
              <th className="mono">true\\pred</th>
              {props.labels.map((l) => (
                <th key={String(l)} className="mono">
                  {String(l)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {props.matrix.map((row, i) => (
              <tr key={i}>
                <th className="mono">{String(props.labels[i] ?? i)}</th>
                {row.map((v, j) => (
                  <td
                    key={j}
                    className="mono"
                    style={{
                      background: cellColor(Number(v) || 0, vmax),
                      borderColor: "rgba(255,255,255,0.08)",
                    }}
                    title={`${v}`}
                  >
                    {v}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="sub" style={{ marginTop: 10 }}>
        Higher intensity indicates higher count.
      </div>
    </div>
  );
}

