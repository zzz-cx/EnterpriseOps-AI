"use client";

import { useEffect, useRef, useState } from "react";
import { App, Button, Input, Typography } from "antd";
import { apiBaseUrl, createChatSession, postChatMessageStream } from "@/lib/api";
import {
  appendMessages,
  bindRemoteSessionId,
  getSession,
} from "@/lib/session-store";
import { OPS_TOOLS } from "@/lib/ops-tools";
import { IconSend, ToolIcon } from "@/components/common/Icons";
import MarkdownContent from "@/components/chat/MarkdownContent";
import type { ChatMessage, ChatSession } from "@/types/chat";
import type { CitationCard, TraceStep } from "@/components/chat/ContextRail";

type Props = {
  sessionId: string;
  refreshKey: number;
  onChanged: () => void;
  draftPrompt: string | null;
  onDraftConsumed: () => void;
  onTrace: (payload: {
    traceId: string;
    nodeTrace: TraceStep[];
    citations: CitationCard[];
  }) => void;
};

const PIPELINE_STEPS = ["Intent", "Planner", "RAG", "Tool-runner", "Reflection"] as const;

export default function ChatWorkspace({
  sessionId,
  refreshKey,
  onChanged,
  draftPrompt,
  onDraftConsumed,
  onTrace,
}: Props) {
  const { message } = App.useApp();
  const [session, setSession] = useState<ChatSession | undefined>();
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [streamingText, setStreamingText] = useState("");
  const [liveNodes, setLiveNodes] = useState<TraceStep[]>([]);
  const [statusLine, setStatusLine] = useState("");
  const [activePhase, setActivePhase] = useState(0);
  const scrollContainerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    setSession(getSession(sessionId));
    if (typeof window !== "undefined") {
      const pending = window.sessionStorage.getItem("eo_pending_prompt");
      if (pending) {
        window.sessionStorage.removeItem("eo_pending_prompt");
        setInput(pending);
      }
    }
  }, [sessionId, refreshKey]);

  useEffect(() => {
    if (draftPrompt) {
      setInput(draftPrompt);
      onDraftConsumed();
    }
  }, [draftPrompt, onDraftConsumed]);

  // Scroll ONLY the middle message container (never scroll the outer page/sidebars)
  useEffect(() => {
    const el = scrollContainerRef.current;
    if (!el) return;
    el.scrollTo({ top: el.scrollHeight, behavior: streamingText ? "auto" : "smooth" });
  }, [session?.messages.length, loading, streamingText]);

  useEffect(() => {
    if (!loading) {
      setActivePhase(0);
      return;
    }
    const timer = window.setInterval(() => {
      setActivePhase((prev) => (prev + 1) % PIPELINE_STEPS.length);
    }, 1100);
    return () => window.clearInterval(timer);
  }, [loading]);

  function reload() {
    setSession(getSession(sessionId));
    onChanged();
  }

  if (!session) {
    return (
      <div className="eo-center" style={{ padding: 48 }}>
        <Typography.Title level={4} style={{ color: "var(--eo-fg)" }}>
          会话不存在
        </Typography.Title>
        <Typography.Text style={{ color: "var(--eo-fg-dim)" }}>API: {apiBaseUrl()}</Typography.Text>
      </div>
    );
  }

  async function onSend() {
    const text = input.trim();
    if (!text || loading) return;
    const current = getSession(sessionId);
    if (!current) return;

    setLoading(true);
    setStreamingText("");
    setLiveNodes([]);
    setInput("");
    setStatusLine("Intent → Plan → Tools …");

    const userMsg: ChatMessage = {
      id: `m_${crypto.randomUUID().slice(0, 8)}`,
      role: "user",
      content: text,
      createdAt: new Date().toISOString(),
    };
    appendMessages(sessionId, [userMsg], text);
    reload();

    const context = {
      cluster: current.cluster,
      namespace: current.namespace,
    };

    try {
      let apiSessionId = current.remoteId;
      if (!apiSessionId) {
        if (sessionId.startsWith("local_")) {
          const created = await createChatSession(text.slice(0, 40), context);
          apiSessionId = created.session_id;
          bindRemoteSessionId(sessionId, apiSessionId);
        } else {
          apiSessionId = sessionId;
        }
      }

      let liveTraceId = "";
      const data = await postChatMessageStream(apiSessionId, text, context, {
        onMeta: (meta) => {
          liveTraceId = meta.trace_id;
          onTrace({ traceId: meta.trace_id, nodeTrace: [], citations: [] });
        },
        onNode: (step, fullTrace) => {
          setLiveNodes(fullTrace);
          setStatusLine(`${step.node ?? "agent"}: ${step.detail ?? ""}`);
          onTrace({ traceId: liveTraceId, nodeTrace: fullTrace, citations: [] });
        },
        onToken: (delta) => {
          setStreamingText((prev) => prev + delta);
        },
      });
      const assistantMsg: ChatMessage = {
        id: `m_${crypto.randomUUID().slice(0, 8)}`,
        role: "assistant",
        content: data.content,
        traceId: data.trace_id,
        model: data.model,
        createdAt: new Date().toISOString(),
      };
      appendMessages(sessionId, [assistantMsg]);
      const nodeTrace = data.node_trace ?? [];
      onTrace({
        traceId: data.trace_id,
        nodeTrace,
        citations: (data.citations ?? []).map((c) => ({
          title: c.title,
          score: c.score,
          snippet: c.snippet,
        })),
      });
      const toolBits = nodeTrace
        .filter((n) => n.node === "tool" || n.node === "retriever")
        .map((n) => `${n.node}:${n.detail}`)
        .join(" · ");
      setStatusLine(toolBits || "done");
      reload();
    } catch (err) {
      message.error(String(err));
      appendMessages(sessionId, [
        {
          id: `m_${crypto.randomUUID().slice(0, 8)}`,
          role: "assistant",
          content: `**请求失败**：\`${String(err)}\``,
          createdAt: new Date().toISOString(),
        },
      ]);
      setStatusLine("failed");
      reload();
    } finally {
      setStreamingText("");
      setLiveNodes([]);
      setLoading(false);
    }
  }

  const dotState = loading ? "running" : statusLine === "failed" ? "error" : "ready";

  return (
    <div className="eo-center">
      <div className="eo-center-head">
        <Typography.Text style={{ color: "var(--eo-fg)", fontWeight: 600 }} ellipsis>
          {session.title}
        </Typography.Text>
        <span className="eo-pill">
          {session.cluster} / {session.namespace}
        </span>
        <div style={{ flex: 1 }} />
        <span style={{ display: "inline-flex", alignItems: "center", gap: 6, flexShrink: 0 }}>
          <span className="eo-status-dot" data-state={dotState} />
          <Typography.Text style={{ fontSize: 11, color: "var(--eo-fg-dim)" }}>
            {statusLine || "就绪"}
          </Typography.Text>
        </span>
      </div>

      <div ref={scrollContainerRef} className="eo-center-scroll">
        {session.messages.length === 0 ? (
          <div className="eo-fade-up" style={{ maxWidth: 560, margin: "48px auto", textAlign: "center" }}>
            <Typography.Title level={3} style={{ color: "var(--eo-fg)" }}>
              描述一个运维任务
            </Typography.Title>
            <Typography.Paragraph style={{ color: "var(--eo-fg-muted)" }}>
              例如「查询集群状态」或从左侧「运维工具」点选 List Pods / Events / Logs / Prometheus。
            </Typography.Paragraph>
            <div style={{ display: "flex", flexWrap: "wrap", gap: 8, justifyContent: "center" }}>
              {OPS_TOOLS.filter((t) => t.group === "k8s" || t.group === "obs")
                .slice(0, 5)
                .map((t) => (
                  <button
                    key={t.name}
                    type="button"
                    className="eo-chip eo-icon-chip"
                    onClick={() => setInput(t.prompt)}
                  >
                    <ToolIcon name={t.name} size={13} />
                    <span>{t.label}</span>
                  </button>
                ))}
            </div>
          </div>
        ) : (
          session.messages.map((m) => <MessageBubble key={m.id} message={m} />)
        )}
        {loading ? (
          <div className="eo-msg-assistant">
            <div className="eo-msg-meta">
              <span className="eo-status-dot" data-state="running" />
              <span>{streamingText ? "助手（流式生成中）" : "Agent 编排中"}</span>
            </div>
            {streamingText ? (
              <MarkdownContent content={streamingText} streaming />
            ) : (
              <>
                <div style={{ display: "flex", flexWrap: "wrap", gap: 6, marginBottom: 10 }}>
                  {(liveNodes.length > 0
                    ? liveNodes.map((n) => `${n.node}`)
                    : [...PIPELINE_STEPS]
                  ).map((step, idx, arr) => (
                    <span
                      key={`${step}-${idx}`}
                      className="eo-pipeline-pill"
                      data-active={
                        liveNodes.length > 0
                          ? idx === arr.length - 1
                            ? "true"
                            : "false"
                          : idx === activePhase
                            ? "true"
                            : "false"
                      }
                    >
                      {step}
                    </span>
                  ))}
                </div>
                <div className="eo-shimmer-bar" />
                <div className="eo-tool-card">
                  <div className="eo-tool-card-head">
                    <span>running</span>
                    <span style={{ marginLeft: "auto" }}>SSE live</span>
                  </div>
                  <div className="eo-tool-card-body">{statusLine || "waiting observations…"}</div>
                </div>
              </>
            )}
          </div>
        ) : null}
      </div>

      <div className="eo-center-composer-wrap">
        <div className="eo-composer" style={{ maxWidth: 880, margin: "0 auto" }}>
          <Input.TextArea
            value={input}
            autoSize={{ minRows: 2, maxRows: 6 }}
            variant="borderless"
            placeholder="描述任务或提问…（Enter 发送，Shift+Enter 换行）"
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                void onSend();
              }
            }}
            style={{ color: "var(--eo-fg)", background: "transparent", resize: "none" }}
          />
          <div className="eo-composer-toolbar">
            <span className="eo-chip" style={{ cursor: "default" }}>
              Auto · LangGraph
            </span>
            <span className="eo-chip" style={{ cursor: "default" }}>
              {session.namespace}
            </span>
            <span style={{ flex: 1 }} />
            <Typography.Text style={{ fontSize: 11, color: "var(--eo-fg-dim)" }}>
              {apiBaseUrl()}
            </Typography.Text>
            <Button
              type="primary"
              loading={loading}
              disabled={!input.trim() && !loading}
              icon={!loading ? <IconSend size={14} /> : undefined}
              onClick={() => void onSend()}
            >
              <span className="eo-nav-label">发送</span>
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
}

function MessageBubble({ message }: { message: ChatMessage }) {
  const isUser = message.role === "user";
  return (
    <div className={isUser ? "eo-msg-user" : "eo-msg-assistant"}>
      <div className="eo-msg-meta">
        <span className="eo-role-badge" data-role={isUser ? "user" : "assistant"}>
          {isUser ? "你" : "EnterpriseOps"}
        </span>
        {message.model ? <span className="eo-meta-chip">{message.model}</span> : null}
        {message.traceId ? (
          <span className="eo-meta-trace" title={message.traceId}>
            {message.traceId.slice(0, 18)}…
          </span>
        ) : null}
      </div>
      {isUser ? (
        <div className="eo-user-text">{message.content}</div>
      ) : (
        <MarkdownContent content={message.content} />
      )}
    </div>
  );
}
