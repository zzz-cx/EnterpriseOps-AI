"use client";

import PlaceholderPage from "@/components/common/PlaceholderPage";
import AppShell from "@/components/layout/AppShell";

export default function ApprovalsPage() {
  return (
    <AppShell>
      <PlaceholderPage
        title="审批列表"
        route="/approvals"
        phase="P4"
        purpose="审批人处理高风险变更队列：待我审 / 我发起 / 已通过 / 已驳回 / 已过期。"
        notDoing="不在列表页直接改集群；不聊天。"
      />
    </AppShell>
  );
}
