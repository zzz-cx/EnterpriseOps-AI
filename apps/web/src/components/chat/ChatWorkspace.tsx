"use client";

import { useEffect, useState } from "react";
import { Button, Drawer, Input, Select, Space, Typography, message } from "antd";
import { createChatSession, postChatMessage } from "@/lib/api";
import {
  appendMessages,
  getSession,
  updateSessionContext,
} from "@/lib/session-store";
import type { ChatMessage, ChatSession } from "@/types/chat";

type Props = {
  sessionId: string;
  refreshKey: number;
  onChanged: () => void;
};

export default function ChatWorkspace({ sessionId, refreshKey, onChanged }: Props) {
  const [session, setSession] = useState<ChatSession | undefined>();
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [traceOpen, setTraceOpen] = useState(false);
  const [lastTrace, setLastTrace] = useState<string>("");

  useEffect(() => {
    setSession(getSession(sessionId));
  }, [sessionId, refreshKey]);

  if (!session) {
    return (
      <div style={{ padding: 48 }}>
        <Typography.Title level={4} style={{ color: "#e7ecf1" }}>
          会话不存在
        </Typography.Title>
        <Typography.Paragraph type="secondary">请从左侧新建或选择会话。</Typography.Paragraph>
      </div>
    );
  }

  async function onSend() {
    const text = input.trim();
    if (!text || loading) return;
    setLoading(true);
    setInput("");

    const userMsg: ChatMessage = {
      id: `m_${crypto.randomUUID().slice(0, 8)}`,
      role: "user",
      content: text,
      createdAt: new Date().toISOString(),
    };
    appendMessages(sessionId, [userMsg], text);
    onChanged();

    try {
      // Bind local session to API session id on first remote call if still local_*
      let apiSessionId = sessionId;
      if (sessionId.startsWith("local_")) {
        const created = await createChatSession(text.slice(0, 40));
        apiSessionId = created.session_id;
      }

      const data = await postChatMessage(apiSessionId, text);
      const assistantMsg: ChatMessage = {
        id: `m_${crypto.randomUUID().slice(0, 8)}`,
        role: "assistant",
        content: data.content,
        traceId: data.trace_id,
        model: data.model,
        createdAt: new Date().toISOString(),
      };
      appendMessages(sessionId, [assistantMsg]);
      setLastTrace(data.trace_id);
      onChanged();
    } catch (err) {
      message.error(String(err));
      const errMsg: ChatMessage = {
        id: `m_${crypto.randomUUID().slice(0, 8)}`,
        role: "assistant",
        content: `请求失败：${String(err)}`,
        createdAt: new Date().toISOString(),
      };
      appendMessages(sessionId, [errMsg]);
      onChanged();
    } finally {
      setLoading(false);
    }
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", height: "calc(100vh - 56px)", flex: 1 }}>
      <div
        style={{
          padding: "10px 16px",
          borderBottom: "1px solid rgba(255,255,255,0.08)",
          display: "flex",
          gap: 12,
          alignItems: "center",
        }}
      >
        <Typography.Text style={{ color: "#e7ecf1" }}>{session.title}</Typography.Text>
        <Select
          size="small"
          style={{ width: 140 }}
          value={session.cluster}
          options={[
            { value: "prod-1", label: "prod-1" },
            { value: "test-1", label: "test-1" },
          ]}
          onChange={(cluster) => {
            updateSessionContext(sessionId, cluster, session.namespace);
            onChanged();
          }}
        />
        <Select
          size="small"
          style={{ width: 160 }}
          value={session.namespace}
          options={[
            { value: "default", label: "default" },
            { value: "payments", label: "payments" },
            { value: "demo", label: "demo" },
          ]}
          onChange={(namespace) => {
            updateSessionContext(sessionId, session.cluster, namespace);
            onChanged();
          }}
        />
        <div style={{ flex: 1 }} />
        <Button size="small" onClick={() => setTraceOpen(true)}>
          Trace / 进度
        </Button>
      </div>

      <div style={{ flex: 1, overflow: "auto", padding: 20 }}>
        {session.messages.length === 0 ? (
          <div style={{ maxWidth: 560, margin: "64px auto", textAlign: "center" }}>
            <Typography.Title level={3} style={{ color: "#e7ecf1" }}>
              开始一段运维对话
            </Typography.Title>
            <Typography.Paragraph type="secondary">
              例如：为什么 payment Pod CrashLoopBackOff？会话相互独立，可随时从左侧切换。
            </Typography.Paragraph>
          </div>
        ) : (
          <Space direction="vertical" size="middle" style={{ width: "100%", maxWidth: 800, margin: "0 auto" }}>
            {session.messages.map((m) => (
              <div
                key={m.id}
                style={{
                  alignSelf: m.role === "user" ? "flex-end" : "flex-start",
                  background:
                    m.role === "user" ? "rgba(61,139,253,0.25)" : "rgba(255,255,255,0.06)",
                  borderRadius: 12,
                  padding: "12px 14px",
                  whiteSpace: "pre-wrap",
                  color: "#e7ecf1",
                  lineHeight: 1.6,
                }}
              >
                <Typography.Text type="secondary" style={{ fontSize: 11, display: "block", marginBottom: 4 }}>
                  {m.role === "user" ? "你" : "助手"}
                  {m.traceId ? ` · ${m.traceId}` : ""}
                </Typography.Text>
                {m.content}
              </div>
            ))}
          </Space>
        )}
      </div>

      <div style={{ padding: 16, borderTop: "1px solid rgba(255,255,255,0.08)" }}>
        <div style={{ maxWidth: 800, margin: "0 auto" }}>
          <Input.TextArea
            rows={3}
            value={input}
            placeholder="输入运维问题，Enter 发送（Shift+Enter 换行）"
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                void onSend();
              }
            }}
          />
          <div style={{ display: "flex", justifyContent: "flex-end", marginTop: 8 }}>
            <Button type="primary" loading={loading} onClick={() => void onSend()}>
              发送
            </Button>
          </div>
        </div>
      </div>

      <Drawer
        title="本轮 Trace / 工具进度"
        open={traceOpen}
        onClose={() => setTraceOpen(false)}
        width={360}
      >
        <Typography.Paragraph>
          最近 TraceID：<code>{lastTrace || "尚无（发送消息后生成）"}</code>
        </Typography.Paragraph>
        <Typography.Paragraph type="secondary">
          Phase 2 将在此展示 Intent → Plan → Tool → Summary 节点状态。当前为占位抽屉。
        </Typography.Paragraph>
      </Drawer>
    </div>
  );
}
