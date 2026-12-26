"use client";

import { Select, Typography } from "antd";

export type TraceStep = { node?: string; detail?: string };
export type CitationCard = { title: string; score: number; snippet: string };

type Props = {
  cluster: string;
  namespace: string;
  onContextChange: (cluster: string, namespace: string) => void;
  traceId: string;
  nodeTrace: TraceStep[];
  citations: CitationCard[];
  remoteId?: string;
};

export default function ContextRail({
  cluster,
  namespace,
  onContextChange,
  traceId,
  nodeTrace,
  citations,
  remoteId,
}: Props) {
  return (
    <aside className="eo-right">
      <div className="eo-section-label">Context</div>
      <div style={{ padding: "0 12px 12px", display: "grid", gap: 8 }}>
        <div>
          <Typography.Text style={{ fontSize: 11, color: "var(--eo-fg-dim)" }}>Cluster</Typography.Text>
          <Select
            size="small"
            style={{ width: "100%", marginTop: 4 }}
            value={cluster}
            options={[
              { value: "vm-131", label: "vm-131" },
              { value: "prod-1", label: "prod-1" },
              { value: "test-1", label: "test-1" },
            ]}
            onChange={(c) => onContextChange(c, namespace)}
          />
        </div>
        <div>
          <Typography.Text style={{ fontSize: 11, color: "var(--eo-fg-dim)" }}>Namespace</Typography.Text>
          <Select
            size="small"
            style={{ width: "100%", marginTop: 4 }}
            value={namespace}
            options={[
              { value: "default", label: "default" },
              { value: "ops-lab", label: "ops-lab" },
              { value: "kube-system", label: "kube-system" },
              { value: "kube-flannel", label: "kube-flannel" },
              { value: "istio-system", label: "istio-system" },
              { value: "payments", label: "payments" },
              { value: "demo", label: "demo" },
            ]}
            onChange={(ns) => onContextChange(cluster, ns)}
          />
        </div>
        {remoteId ? (
          <Typography.Text style={{ fontSize: 11, color: "var(--eo-fg-dim)" }}>
            remote: <code>{remoteId}</code>
          </Typography.Text>
        ) : null}
      </div>

      <div className="eo-section-label">Trace</div>
      <div style={{ padding: "0 14px 12px", flex: 1, overflow: "auto" }}>
        <Typography.Paragraph style={{ fontSize: 12, color: "var(--eo-fg-muted)", marginBottom: 8 }}>
          {traceId ? (
            <code style={{ fontSize: 11 }}>{traceId}</code>
          ) : (
            "发送消息后显示节点轨迹"
          )}
        </Typography.Paragraph>
        {nodeTrace.length === 0 ? (
          <Typography.Text style={{ fontSize: 12, color: "var(--eo-fg-dim)" }}>暂无 node_trace</Typography.Text>
        ) : (
          nodeTrace.map((n, i) => (
            <div
              className="eo-trace-step"
              key={`${n.node}-${i}`}
              style={{ animationDelay: `${i * 55}ms` }}
            >
              <span className="eo-dot" />
              <div>
                <div style={{ fontSize: 13, fontWeight: 600 }}>{n.node}</div>
                <div style={{ fontSize: 12, color: "var(--eo-fg-muted)" }}>{n.detail}</div>
              </div>
            </div>
          ))
        )}
      </div>

      <div className="eo-section-label">Citations</div>
      <div style={{ padding: "0 14px 16px", maxHeight: 220, overflow: "auto" }}>
        {citations.length === 0 ? (
          <Typography.Text style={{ fontSize: 12, color: "var(--eo-fg-dim)" }}>暂无知识库引用</Typography.Text>
        ) : (
          citations.map((c, i) => (
            <div
              key={`${c.title}-${i}`}
              className="eo-fade-up"
              style={{ marginBottom: 10, animationDelay: `${i * 50}ms` }}
            >
              <div style={{ fontSize: 13 }}>
                {c.title}{" "}
                <span style={{ color: "var(--eo-fg-dim)", fontSize: 11 }}>({c.score.toFixed(3)})</span>
              </div>
              <div style={{ fontSize: 11, color: "var(--eo-fg-muted)", marginTop: 2 }}>
                {c.snippet.slice(0, 120)}
              </div>
            </div>
          ))
        )}
      </div>
    </aside>
  );
}
