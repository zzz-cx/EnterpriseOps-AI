# ImagePullBackOff

## 含义

kubelet 无法拉取镜像。

## 原因

- 镜像名/tag 错误
- 私有仓库未配置 imagePullSecrets
- 网络策略或仓库限流
- 架构不匹配（arm/amd）

## 排查

describe Pod Events；核对镜像地址与拉取密钥；在节点侧测试拉取（受控环境）。
