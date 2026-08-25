"use client";

import PlaceholderPage from "@/components/common/PlaceholderPage";

export default function ClustersPage() {
  return (
    <PlaceholderPage
      title="集群管理"
      route="/admin/clusters"
      phase="P4"
      purpose="登记被管集群、引用凭证（不展示明文）、启停接入。"
      notDoing="不在此页明文展示 kubeconfig / Token。"
    />
  );
}
