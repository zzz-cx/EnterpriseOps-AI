"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Button, Dropdown, Input, Modal, Typography, message } from "antd";
import {
  createLocalSession,
  deleteSession,
  groupSessionsByDay,
  listSessions,
  renameSession,
} from "@/lib/session-store";
import type { ChatSession } from "@/types/chat";

type Props = {
  activeId?: string;
  refreshKey: number;
  onChanged: () => void;
};

export default function SessionSidebar({ activeId, refreshKey, onChanged }: Props) {
  const router = useRouter();
  const [renameId, setRenameId] = useState<string | null>(null);
  const [renameValue, setRenameValue] = useState("");

  const sessions = useMemo(() => listSessions(), [refreshKey]);
  const groups = useMemo(() => groupSessionsByDay(sessions), [sessions]);

  function handleNew() {
    const s = createLocalSession();
    onChanged();
    router.push(`/chat/${s.id}`);
  }

  function confirmDelete(s: ChatSession) {
    Modal.confirm({
      title: "删除会话？",
      content: `将删除「${s.title}」及其全部消息，不可恢复。`,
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

  function openRename(s: ChatSession) {
    setRenameId(s.id);
    setRenameValue(s.title);
  }

  function submitRename() {
    if (!renameId) return;
    renameSession(renameId, renameValue);
    setRenameId(null);
    onChanged();
  }

  return (
    <aside
      style={{
        width: 260,
        borderRight: "1px solid rgba(255,255,255,0.08)",
        background: "rgba(10,14,20,0.85)",
        display: "flex",
        flexDirection: "column",
        height: "calc(100vh - 56px)",
      }}
    >
      <div style={{ padding: 12 }}>
        <Button type="primary" block onClick={handleNew}>
          新建对话
        </Button>
      </div>
      <div style={{ flex: 1, overflow: "auto", padding: "0 8px 16px" }}>
        {groups.length === 0 ? (
          <Typography.Text type="secondary" style={{ padding: 8, display: "block" }}>
            还没有会话，点击上方新建。
          </Typography.Text>
        ) : (
          groups.map((g) => (
            <div key={g.label} style={{ marginBottom: 12 }}>
              <Typography.Text
                type="secondary"
                style={{ fontSize: 12, padding: "4px 8px", display: "block" }}
              >
                {g.label}
              </Typography.Text>
              {g.sessions.map((s) => {
                const active = s.id === activeId;
                return (
                  <div
                    key={s.id}
                    style={{
                      display: "flex",
                      alignItems: "center",
                      borderRadius: 8,
                      marginBottom: 2,
                      background: active ? "rgba(61,139,253,0.18)" : "transparent",
                    }}
                  >
                    <Link
                      href={`/chat/${s.id}`}
                      style={{
                        flex: 1,
                        padding: "8px 10px",
                        color: "#e7ecf1",
                        textDecoration: "none",
                        overflow: "hidden",
                        textOverflow: "ellipsis",
                        whiteSpace: "nowrap",
                        fontSize: 13,
                      }}
                    >
                      {s.title}
                    </Link>
                    <Dropdown
                      menu={{
                        items: [
                          { key: "rename", label: "重命名", onClick: () => openRename(s) },
                          { key: "delete", label: "删除", danger: true, onClick: () => confirmDelete(s) },
                        ],
                      }}
                      trigger={["click"]}
                    >
                      <Button type="text" size="small" style={{ color: "rgba(231,236,241,0.55)" }}>
                        ···
                      </Button>
                    </Dropdown>
                  </div>
                );
              })}
            </div>
          ))
        )}
      </div>

      <Modal
        title="重命名会话"
        open={!!renameId}
        onOk={submitRename}
        onCancel={() => setRenameId(null)}
        okText="保存"
      >
        <Input
          value={renameValue}
          onChange={(e) => setRenameValue(e.target.value)}
          onPressEnter={submitRename}
          maxLength={60}
        />
      </Modal>
    </aside>
  );
}
