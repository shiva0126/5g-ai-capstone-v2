export function PlaceholderPage(props: { title: string; note: string }) {
  return (
    <div className="card">
      <div className="cardTitle">{props.title}</div>
      <div className="metric">In Progress</div>
      <p className="sub" style={{ marginTop: 8, marginBottom: 0, maxWidth: 760, lineHeight: 1.55 }}>
        {props.note}
      </p>
      <p className="sub" style={{ marginTop: 10, marginBottom: 0, maxWidth: 760, lineHeight: 1.55 }}>
        You can already do inference/evaluation/training through API-2 endpoints; this page will become the visual front
        door for it.
      </p>
    </div>
  );
}

