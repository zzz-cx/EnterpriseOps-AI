"use client";

import PlaceholderPage from "@/components/common/PlaceholderPage";

export default function KnowledgePage() {
  return (
    <PlaceholderPage
      title="知识库管理"
      route="/admin/knowledge"
      phase="P1–P2"
      purpose="上传/同步 Runbook 与文档、查看分块状态、处理无用 citation 反馈。"
      notDoing="不在此页进行运维对话或改集群。"
    />
  );
}
