"use client";

import Link from "next/link";
import { Button, Card, Result, Space, Tag, Typography } from "antd";

type Props = {
  title: string;
  route: string;
  phase: string;
  purpose: string;
  notDoing?: string;
};

export default function PlaceholderPage({ title, route, phase, purpose, notDoing }: Props) {
  return (
    <div style={{ padding: 24, maxWidth: 800, margin: "0 auto" }}>
      <Result
        status="info"
        title={title}
        subTitle={
          <Space direction="vertical" size="small">
            <span>
              路由 <Tag>{route}</Tag> · 计划阶段 <Tag color="processing">{phase}</Tag>
            </span>
            <Typography.Paragraph style={{ marginBottom: 0, textAlign: "left" }}>
              <strong>本页职责：</strong>
              {purpose}
            </Typography.Paragraph>
            {notDoing ? (
              <Typography.Paragraph type="secondary" style={{ marginBottom: 0, textAlign: "left" }}>
                <strong>不做什么：</strong>
                {notDoing}
              </Typography.Paragraph>
            ) : null}
          </Space>
        }
        extra={
          <Space>
            <Link href="/chat">
              <Button type="primary">回对话中心</Button>
            </Link>
            <Link href="/">
              <Button>回首页</Button>
            </Link>
          </Space>
        }
      />
      <Card size="small" title="占位说明" style={{ marginTop: 8 }}>
        功能尚未实装。页面已按 produce.md §14 挂好路由，后续 Phase 在此填充，不改动页面主责。
      </Card>
    </div>
  );
}
