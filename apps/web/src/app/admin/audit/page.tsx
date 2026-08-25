"use client";

import PlaceholderPage from "@/components/common/PlaceholderPage";

export default function AuditPage() {
  return (
    <PlaceholderPage
      title="审计检索"
      route="/admin/audit"
      phase="P1 基础 / P4 Replay"
      purpose="按用户、时间、TraceID、资源检索审计记录；后续支持 Replay。"
      notDoing="禁止展示 Secret 原文。"
    />
  );
}
