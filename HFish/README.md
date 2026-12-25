# HFish 蜜罐（`HFish`）

把微步在线 HFish 威胁情报蜜罐集群管理系统（3.3.6 官方发行版）打包为飞牛 fnOS 应用，用于自有网络或已获书面授权场景的防护与安全测试。

## 应用信息

| 项目 | 值 |
| --- | --- |
| 应用标识 `appname` | `HFish` |
| 当前版本 | 1.0.0 |
| 架构 | `all`（包内同时含 x86_64 与 ARM64 原生程序，安装时按设备架构自动选择） |
| 服务端口 | 4433（Web 管理台，HTTPS）、4434（节点通信） |
| 运行身份 | `root`（蜜罐需监听 1024 以下端口） |
| 数据目录 | `/var/apps/HFish/var/hfish`，软链接到 `/usr/share/hfish` |
| 最低系统版本 | `0.0.1` |
| 桌面入口 | HTTPS 直连 `https://<NAS 地址>:4433/web/`（不接入飞牛统一网关） |

## 安装后

1. 从飞牛桌面打开「HFish 蜜罐」，或在浏览器访问 `https://<NAS 地址>:4433/web/`。
2. 默认账号 `admin`，默认密码 `HFish2021`，首次登录后请立即修改。
3. 节点通信使用 4434 端口，接入节点时在 HFish 管理台填写 NAS 的局域网地址。
4. HFish 会主动监听 22、80、443、445、3306、6379、9200 等蜜罐端口。若这些端口已被 NAS 自身或其他应用占用，对应蜜罐会启动失败（不影响管理台），可在 HFish 服务管理页停用或调整对应蜜罐。

## 版本历史

### 1.0.0（2026-12-25）

首个版本。

- 双架构合一包：`x86_64` 与 `ARM64` 均为 HFish 3.3.6 官方原版程序，安装时按 `uname -m` 自动部署对应架构。
- Web 管理台走 HTTPS 4433，节点通信 4434，桌面入口为 HTTPS 直连。
- 不接入飞牛统一网关：包内不含 `gateway.py` / `gateway_watchdog.sh`，`cmd/main` 内无网关启停逻辑，`ui/config` 不含 `gatewayPrefix` / `gatewaySocket`，`manifest` 不含 `install_dep_apps`，`os_min_version` 为 `0.0.1`（不要求 fnOS 1.1.3100）。
- 以 `root` 运行，运行数据保存在 `/var/apps/HFish/var/hfish` 并软链接到 `/usr/share/hfish`；卸载仅移除软链接，不删除 NAS 其他数据。

## 安装包

| 文件 | 大小 | SHA256 |
| --- | --- | --- |
| `HFish_1.0.0.fpk` | 246,799,410 字节 | `175edc7ab1ddc6a3ab4fb0adf2764508907fc2b31d4e3f4c220f8c80c109c223` |

双架构原生程序使包体达到约 235 MB，超过 GitHub 单文件 100 MB 限制，因此安装包以 GitHub Release 资产形式发布，`fnpack.json` 中 `download_url` 使用 Release 资产绝对地址：

`https://github.com/w5456448820/FnDepot/releases/download/v1.0.0/HFish_1.0.0.fpk`

## 校验

- 使用上传证书 `developer.crt`（`CN=fnOS Development: dev_aecd7fd6fb (2135577404), OU=P1, O=fnOS`）签名，`META-INF/signature.json` 算法 `RSA-SHA256`。
- `manifest` 的 `checksum` 与包内 `app.tgz` 的 MD5 一致。
- 包内 `app.tgz` 顶层为 `arm`、`config`、`ui`、`x86`，不含统一网关文件。

下载后可核对（Linux / macOS）：

```bash
echo "175edc7ab1ddc6a3ab4fb0adf2764508907fc2b31d4e3f4c220f8c80c109c223  HFish_1.0.0.fpk" | sha256sum -c -
```

## 构建

打包工程不在本仓库公开，使用 `fnpack 1.3.4` 构建：

```text
fnpack build -d ./hfish-all --cert developer.crt --key developer.key
```

## 免责与授权

HFish 为微步在线（ThreatBook）出品的蜜罐产品，本包是在飞牛 fnOS 上的独立打包版本，与微步在线无隶属或背书关系。请仅用于自有网络或已获书面授权的防护与安全测试，严禁用于任何非法用途；分发与使用前请自行确认符合 HFish 官方许可条款与当地法律法规。
