import { useQuery } from "@tanstack/react-query";
import { getApi1Health, getHealth, getModels } from "../api/client";
import { StatusPill } from "../components/StatusPill";

export function Topbar(props: { title: string }) {
  const q2 = useQuery({ queryKey: ["api2.health"], queryFn: getHealth, refetchInterval: 10_000 });
  const q1 = useQuery({ queryKey: ["api1.health"], queryFn: getApi1Health, refetchInterval: 10_000 });
  const qm = useQuery({ queryKey: ["api1.models"], queryFn: getModels, refetchInterval: 20_000 });

  const api2ok = q2.data?.status === "ok";
  const api1ok = q1.data?.status === "ok";
  const champion = (qm.data as any)?.champion_model as string | undefined;

  return (
    <div className="topbar">
      <div>
        <div className="topTitle">{props.title}</div>
        <div className="sub">Professional dashboard on top of API-2 orchestration.</div>
      </div>
      <div className="topMeta">
        <StatusPill label={`API-2: ${api2ok ? "ok" : "down"}`} ok={api2ok} detail={q2.error?.toString()} />
        <StatusPill label={`API-1: ${api1ok ? "ok" : "down"}`} ok={api1ok} detail={q1.error?.toString()} />
        <span className="pill">
          <span className="dot" style={{ background: "var(--accent2)" }} />
          <span>Champion</span>
          <span className="mono">{champion ?? "-"}</span>
        </span>
      </div>
    </div>
  );
}

