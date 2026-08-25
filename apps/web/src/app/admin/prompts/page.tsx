"use client";

import PlaceholderPage from "@/components/common/PlaceholderPage";

export default function PromptsPage() {
  return (
    <PlaceholderPage
      title="Prompt 管理"
      route="/admin/prompts"
      phase="P5"
      purpose="分类编辑 System/Role/Tool/Safety 等 Prompt；版本、回滚、灰度。Safety 不可关闭。"
    />
  );
}
