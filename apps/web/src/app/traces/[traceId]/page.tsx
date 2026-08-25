"use client";

import { use } from "react";
import PlaceholderPage from "@/components/common/PlaceholderPage";
import AppShell from "@/components/layout/AppShell";

export default function TracePage({
  params,
}: {
  params: Promise<{ traceId: string }>;
}) {
  const { traceId } = use(params);
  return (
    <AppShell>
      <PlaceholderPage
        title={`Trace 回放 ${traceId}`}
        route={`/traces/${traceId}`}
        phase="P2"
        purpose="按时间线重放一次请求的 Agent 节点与工具调用，便于排障与审计。"
        notDoing="不替代企业 APM 全站监控。"
      />
    </AppShell>
  );
}
