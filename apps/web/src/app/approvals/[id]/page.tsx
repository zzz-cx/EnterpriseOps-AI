"use client";

import { use } from "react";
import PlaceholderPage from "@/components/common/PlaceholderPage";
import AppShell from "@/components/layout/AppShell";

export default function ApprovalDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = use(params);
  return (
    <AppShell>
      <PlaceholderPage
        title={`审批详情 ${id}`}
        route={`/approvals/${id}`}
        phase="P4"
        purpose="查看意图、计划步骤、Tool 参数哈希、DryRun 结果；批准或驳回。"
        notDoing="不绕过哈希校验改参后执行。"
      />
    </AppShell>
  );
}
