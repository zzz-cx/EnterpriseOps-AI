# PVC / 存储故障

## 常见现象

Pod Pending：`pod has unbound immediate PersistentVolumeClaims`

## 原因

- StorageClass 不存在或供给失败
- accessModes 不匹配
- 区域/节点亲和导致 PV 不可用
- 配额限制

## 排查

`kubectl describe pvc`、检查 StorageClass provisioner 日志、确认可用区。
