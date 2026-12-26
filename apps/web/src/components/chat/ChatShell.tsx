"use client";

import { useCallback, useEffect, useState } from "react";
import SessionSidebar from "@/components/chat/SessionSidebar";
import ChatWorkspace from "@/components/chat/ChatWorkspace";
import ContextRail from "@/components/chat/ContextRail";
import type { CitationCard, TraceStep } from "@/components/chat/ContextRail";
import { getSession, updateSessionContext } from "@/lib/session-store";
import type { OpsTool } from "@/lib/ops-tools";
import { Typography } from "antd";

type Props = {
  sessionId?: string;
};

export default function ChatShell({ sessionId }: Props) {
  const [refreshKey, setRefreshKey] = useState(0);
  const [draftPrompt, setDraftPrompt] = useState<string | null>(null);
  const [traceId, setTraceId] = useState("");
  const [nodeTrace, setNodeTrace] = useState<TraceStep[]>([]);
  const [citations, setCitations] = useState<CitationCard[]>([]);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);

  const onChanged = useCallback(() => setRefreshKey((k) => k + 1), []);

  const session = sessionId ? getSession(sessionId) : undefined;

  useEffect(() => {
    setTraceId("");
    setNodeTrace([]);
    setCitations([]);
  }, [sessionId]);

  function onPickTool(tool: OpsTool) {
    setDraftPrompt(tool.prompt);
  }

  return (
    <div className="eo-shell" data-collapsed={sidebarCollapsed ? "true" : "false"}>
      <SessionSidebar
        activeId={sessionId}
        refreshKey={refreshKey}
        collapsed={sidebarCollapsed}
        onToggleCollapse={() => setSidebarCollapsed((c) => !c)}
        onChanged={onChanged}
        onPickTool={onPickTool}
      />

      {sessionId ? (
        <ChatWorkspace
          sessionId={sessionId}
          refreshKey={refreshKey}
          onChanged={onChanged}
          draftPrompt={draftPrompt}
          onDraftConsumed={() => setDraftPrompt(null)}
          onTrace={(payload) => {
            setTraceId(payload.traceId);
            setNodeTrace(payload.nodeTrace);
            setCitations(payload.citations);
          }}
        />
      ) : (
        <div className="eo-center" style={{ display: "grid", placeItems: "center", padding: 24 }}>
          <div className="eo-fade-up" style={{ textAlign: "center", maxWidth: 460 }}>
            <Typography.Title level={3} style={{ color: "var(--eo-fg)", marginBottom: 8 }}>
              运维 Agent 工作台
            </Typography.Title>
            <Typography.Paragraph style={{ color: "var(--eo-fg-muted)" }}>
              左侧切换「会话 / 运维工具」。点工具可快速填入诊断提示；右侧查看 Trace 与 Citations。
            </Typography.Paragraph>
          </div>
        </div>
      )}

      <ContextRail
        cluster={session?.cluster ?? "vm-131"}
        namespace={session?.namespace ?? "default"}
        remoteId={session?.remoteId}
        traceId={traceId}
        nodeTrace={nodeTrace}
        citations={citations}
        onContextChange={(cluster, namespace) => {
          if (!sessionId) return;
          updateSessionContext(sessionId, cluster, namespace);
          onChanged();
        }}
      />
    </div>
  );
}
