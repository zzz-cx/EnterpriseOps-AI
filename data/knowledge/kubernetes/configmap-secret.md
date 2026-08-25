# ConfigMap 与 Secret 使用注意

## ConfigMap

常用于非敏感配置。更新后是否热加载取决于应用；许多场景需滚动重启 Deployment。

## Secret

- 仅 base64，不是加密存储
- **禁止**把 Secret value 送入 LLM Prompt 或写入审计全文
- 排查时只确认 key 是否存在、引用是否正确、更新时间

## 常见故障

- 引用了不存在的 key → 容器起不来
- optional=false 时 Secret 缺失阻塞启动
- 权限：挂载的文件权限与运行用户不匹配
