"use client";

import Link from "next/link";
import { Card, Col, Row, Typography } from "antd";

const ENTRIES = [
  { href: "/admin/knowledge", title: "知识库", desc: "文档入库 / 同步 / citation 反馈", phase: "P1–P2" },
  { href: "/admin/clusters", title: "集群管理", desc: "接入集群与凭证引用", phase: "P4" },
  { href: "/admin/users", title: "用户与权限", desc: "角色与 Namespace 范围", phase: "P4" },
  { href: "/admin/tools", title: "Tool 管理", desc: "启用 / 禁用 / 熔断", phase: "P3–P5" },
  { href: "/admin/prompts", title: "Prompt 管理", desc: "版本 / 灰度 / Safety", phase: "P5" },
  { href: "/admin/audit", title: "审计检索", desc: "Trace / 用户 / 资源查询", phase: "P1/P4" },
];

export default function AdminHomePage() {
  return (
    <div style={{ padding: 24, maxWidth: 960, margin: "0 auto" }}>
      <Typography.Title level={3} style={{ color: "#e7ecf1" }}>
        管理台
      </Typography.Title>
      <Typography.Paragraph type="secondary">Admin 功能入口。卡片可点进占位页。</Typography.Paragraph>
      <Row gutter={[16, 16]}>
        {ENTRIES.map((e) => (
          <Col xs={24} sm={12} md={8} key={e.href}>
            <Link href={e.href} style={{ textDecoration: "none" }}>
              <Card hoverable title={e.title} extra={e.phase}>
                {e.desc}
              </Card>
            </Link>
          </Col>
        ))}
      </Row>
    </div>
  );
}
