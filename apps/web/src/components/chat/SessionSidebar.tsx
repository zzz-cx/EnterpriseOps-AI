"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { App, Button, Dropdown, Input, Modal, Tooltip, Typography } from "antd";
import {
  createLocalSession,
  deleteSession,
  groupSessionsByDay,
  listSessions,
  renameSession,
} from "@/lib/session-store";
import { OPS_TOOLS, TOOL_GROUPS } from "@/lib/ops-tools";
import type { ChatSession } from "@/types/chat";
import type { OpsTool } from "@/lib/ops-tools";
import {
  IconChat,
  IconPanelToggle,
  IconPlus,
  IconWrench,
  ToolIcon,
} from "@/components/common/Icons";

type Props = {
  activeId?: string;
  refreshKey: number;
  collapsed?: boolean;
  onToggleCollapse?: () => void;
  onChanged: () => void;
  onPickTool: (tool: OpsTool) => void;
};

export default function SessionSidebar({
  activeId,
  refreshKey,
  collapsed = false,
  onToggleCollapse,
  onChanged,
  onPickTool,
}: Props) {
  const router = useRouter();
  const { message, modal } = App.useApp();
  const [tab, setTab] = useState<"sessions" | "tools">("sessions");
  const [renameId, setRenameId] = useState<string | null>(null);
  const [renameValue, setRenameValue] = useState("");

  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const groups = useMemo(() => groupSessionsByDay(sessions), [sessions]);

  useEffect(() => {
    setSessions(listSessions());
  }, [refreshKey]);

  function handleNew() {
    const s = createLocalSession();
    onChanged();
    router.push(`/chat/${s.id}`);
  }

  function handleToolClick(tool: OpsTool) {
    if (!activeId) {
      const s = createLocalSession();
      if (typeof window !== "undefined") {
        window.sessionStorage.setItem("eo_pending_prompt", tool.prompt);
      }
      onChanged();
      router.push(`/chat/${s.id}`);
    } else {
      onPickTool(tool);
    }
    message.success(`已填入：${tool.label}`);
  }

  function confirmDelete(s: ChatSession) {
    modal.confirm({
      title: "删除会话？",
      content: `将删除「${s.title}」及其全部消息。`,
      okText: "删除",
      okButtonProps: { danger: true },
      onOk: () => {
        deleteSession(s.id);
        onChanged();
        message.success("已删除");
        if (activeId === s.id) router.push("/chat");
      },
    });
  }

  return (
    <aside className="eo-left" data-collapsed={collapsed ? "true" : "false"}>
      <div className="eo-left-topbar">
        <Tooltip title="会话" placement="right">
          <button
            type="button"
            className="eo-chip eo-icon-chip"
            data-active={tab === "sessions"}
            aria-label="会话"
            onClick={() => setTab("sessions")}
            style={
              tab === "sessions"
                ? { borderColor: "rgba(232,165,75,0.5)", color: "var(--eo-fg)", background: "rgba(232,165,75,0.1)" }
                : undefined
            }
          >
            <IconChat size={14} />
            <span className="eo-left-wide-only">会话</span>
          </button>
        </Tooltip>

        <Tooltip title="运维工具" placement="right">
          <button
            type="button"
            className="eo-chip eo-icon-chip"
            data-active={tab === "tools"}
            aria-label="运维工具"
            onClick={() => setTab("tools")}
            style={
              tab === "tools"
                ? { borderColor: "rgba(232,165,75,0.5)", color: "var(--eo-fg)", background: "rgba(232,165,75,0.1)" }
                : undefined
            }
          >
            <IconWrench size={14} />
            <span className="eo-left-wide-only">运维工具</span>
          </button>
        </Tooltip>

        {onToggleCollapse ? (
          <Tooltip title={collapsed ? "展开侧栏" : "收起为仅图标"} placement="right">
            <button
              type="button"
              className="eo-chip eo-icon-chip eo-collapse-btn"
              aria-label={collapsed ? "展开侧栏" : "收起侧栏"}
              onClick={onToggleCollapse}
              style={{ marginLeft: "auto" }}
            >
              <IconPanelToggle size={14} />
            </button>
          </Tooltip>
        ) : null}
      </div>

      {tab === "sessions" ? (
        <>
          <div className="eo-left-new-wrap">
            <Tooltip title="新建会话" placement="right">
              <Button
                type="primary"
                block
                onClick={handleNew}
                aria-label="新建会话"
                className="eo-new-btn"
                icon={<IconPlus size={15} />}
              >
                <span className="eo-left-wide-only">新建会话</span>
              </Button>
            </Tooltip>
          </div>
          <div style={{ flex: 1, overflow: "auto", paddingBottom: 16 }}>
            {groups.length === 0 ? (
              <Typography.Text
                className="eo-left-wide-only"
                style={{ color: "var(--eo-fg-dim)", padding: 14, display: "block", fontSize: 12 }}
              >
                还没有会话。从工具页点一个工具，或新建会话开始。
              </Typography.Text>
            ) : (
              groups.map((g) => (
                <div key={g.label} className="eo-fade-up">
                  <div className="eo-section-label eo-left-wide-only">{g.label}</div>
                  {g.sessions.map((s) => {
                    const active = s.id === activeId;
                    return (
                      <div key={s.id} style={{ display: "flex", alignItems: "center" }}>
                        <Tooltip title={s.title} placement="right">
                          <Link
                            href={`/chat/${s.id}`}
                            className="eo-item"
                            data-active={active ? "true" : "false"}
                            style={{ flex: 1, minWidth: 0 }}
                          >
                            <IconChat size={15} />
                            <span
                              className="eo-left-wide-only"
                              style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}
                            >
                              {s.title}
                            </span>
                          </Link>
                        </Tooltip>
                        <span className="eo-left-wide-only">
                          <Dropdown
                            menu={{
                              items: [
                                {
                                  key: "rename",
                                  label: "重命名",
                                  onClick: () => {
                                    setRenameId(s.id);
                                    setRenameValue(s.title);
                                  },
                                },
                                {
                                  key: "delete",
                                  label: "删除",
                                  danger: true,
                                  onClick: () => confirmDelete(s),
                                },
                              ],
                            }}
                            trigger={["click"]}
                          >
                            <Button type="text" size="small" style={{ color: "var(--eo-fg-dim)", marginRight: 6 }}>
                              ···
                            </Button>
                          </Dropdown>
                        </span>
                      </div>
                    );
                  })}
                </div>
              ))
            )}
          </div>
        </>
      ) : (
        <div className="eo-fade-up" style={{ flex: 1, overflow: "auto", paddingBottom: 16 }}>
          <Typography.Paragraph
            className="eo-left-wide-only"
            style={{ color: "var(--eo-fg-dim)", fontSize: 12, padding: "0 14px 8px", margin: 0 }}
          >
            点击工具会填入对话提示，由 Agent 经 tool-runner 执行（只读免审批，写操作走 HITL）。
          </Typography.Paragraph>
          {TOOL_GROUPS.map((g) => (
            <div key={g.id}>
              <div className="eo-section-label eo-left-wide-only">{g.title}</div>
              {OPS_TOOLS.filter((t) => t.group === g.id).map((t) => (
                <Tooltip key={t.name} title={`${t.label} — ${t.description}`} placement="right">
                  <button
                    type="button"
                    className="eo-item"
                    aria-label={t.label}
                    onClick={() => handleToolClick(t)}
                  >
                    <ToolIcon name={t.name} size={15} />
                    <span
                      className="eo-left-wide-only"
                      style={{ display: "flex", flexDirection: "column", gap: 2, minWidth: 0 }}
                    >
                      <span style={{ fontWeight: 500 }}>{t.label}</span>
                      <span style={{ fontSize: 11, color: "var(--eo-fg-dim)" }}>{t.name}</span>
                    </span>
                    <span className="eo-tool-risk eo-left-wide-only" data-risk={t.risk}>
                      {t.risk}
                    </span>
                  </button>
                </Tooltip>
              ))}
            </div>
          ))}
        </div>
      )}

      <Tooltip title="tool-runner · allowlist 已就绪" placement="right">
        <div className="eo-left-footer">
          <span className="eo-status-dot" data-state="ready" />
          <span className="eo-left-wide-only">tool-runner · allowlist</span>
        </div>
      </Tooltip>

      <Modal
        title="重命名会话"
        open={!!renameId}
        onOk={() => {
          if (!renameId) return;
          renameSession(renameId, renameValue);
          setRenameId(null);
          onChanged();
          message.success("已重命名");
        }}
        onCancel={() => setRenameId(null)}
        okText="保存"
        destroyOnHidden
      >
        <Input
          value={renameValue}
          onChange={(e) => setRenameValue(e.target.value)}
          maxLength={60}
        />
      </Modal>
    </aside>
  );
}
