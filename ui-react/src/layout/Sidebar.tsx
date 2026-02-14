import { NavLink } from "react-router-dom";

const links = [
  { to: "/", label: "Dashboard" },
  { to: "/datasets", label: "Datasets" },
  { to: "/inference", label: "Inference" },
  { to: "/evaluation", label: "Evaluation" },
  { to: "/jobs", label: "Jobs" },
  { to: "/training", label: "Training" },
  { to: "/lab", label: "Lab" },
  { to: "/history", label: "Runs" },
];

export function Sidebar() {
  return (
    <aside className="sidebar">
      <div className="brand">
        <div className="brandMark" />
        <div>
          <div className="brandTitle">5G IDS</div>
          <div className="brandSub">Control Center</div>
        </div>
      </div>

      <div className="nav">
        {links.map((l) => (
          <NavLink
            key={l.to}
            to={l.to}
            className={({ isActive }) => (isActive ? "navItem navItemActive" : "navItem")}
            end={l.to === "/"}
          >
            <span>{l.label}</span>
          </NavLink>
        ))}
      </div>

      <div style={{ marginTop: 18, color: "var(--muted2)", fontSize: 12, lineHeight: 1.4 }}>
        <div className="mono">API base</div>
        <div className="mono">{import.meta.env.VITE_API_BASE ?? "/api"}</div>
      </div>
    </aside>
  );
}
