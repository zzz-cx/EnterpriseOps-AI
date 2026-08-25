# Runbook：支付服务 CrashLoop

## 触发条件

`payment` Deployment 重启次数短时间上升，或告警 PodCrashLooping。

## 步骤

1. 确认命名空间与集群上下文
2. describe Pod + previous logs
3. 检查最近发布版本与配置
4. 若为探针误杀 → 临时放宽并修应用
5. 若为配置缺失 → 修复 ConfigMap 引用后滚动
6. 记录 Trace/结论入库

## 升级

无法定位或影响扩大时通知值班 SRE，禁止未经审批的生产删除 Namespace。
