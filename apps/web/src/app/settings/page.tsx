"use client";

import { useEffect } from "react";
import { App, Button, Card, Form, Input, Select } from "antd";
import AppShell from "@/components/layout/AppShell";
import { getSettings, saveSettings } from "@/lib/session-store";
import type { UserSettings } from "@/types/chat";

export default function SettingsPage() {
  const { message } = App.useApp();
  const [form] = Form.useForm<UserSettings>();

  useEffect(() => {
    form.setFieldsValue(getSettings());
  }, [form]);

  function onSave(values: UserSettings) {
    saveSettings(values);
    message.success("已保存到本机偏好");
  }

  return (
    <AppShell>
      <div className="eo-fade-up" style={{ padding: 24, maxWidth: 560, margin: "0 auto" }}>
        <Card title="个人设置">
          <Form form={form} layout="vertical" onFinish={onSave}>
            <Form.Item name="defaultCluster" label="默认集群" rules={[{ required: true }]}>
              <Input placeholder="vm-131" />
            </Form.Item>
            <Form.Item name="defaultNamespace" label="默认 Namespace" rules={[{ required: true }]}>
              <Input placeholder="default" />
            </Form.Item>
            <Form.Item name="language" label="界面语言">
              <Select
                options={[
                  { value: "zh-CN", label: "中文" },
                  { value: "en", label: "English" },
                ]}
              />
            </Form.Item>
            <Button type="primary" htmlType="submit">
              保存
            </Button>
          </Form>
        </Card>
      </div>
    </AppShell>
  );
}
