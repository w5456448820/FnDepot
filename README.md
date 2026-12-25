# 飞牛 fnOS 第三方应用源（FnDepot V2）

个人维护的飞牛 fnOS 外部应用源，格式遵循 [FnDepot V2 规范](https://github.com/EWEDLCM/FnDepot)，仅收录自建打包并在发布前完成结构与签名校验的应用。

本仓库根目录只承载源规范与仓库内的应用列表；每个应用的**详细说明、版本历史、构建方法与安装包校验记录**，见该应用目录内的 `README.md`。

仓库按应用分目录：根目录下每个应用一个目录（目录名即 `appname`），该应用的**当前版本**安装包、图标与预览图集中在内；**历史版本**安装包归档在同目录的 `history/` 子目录，并由 `fnpack.json` 的 `releases` 逐版本登记。

## 添加源

在 FnDepot 客户端（需 v0.0.7 或更高版本）中添加以下任一地址：

- GitHub 仓库根地址：`https://github.com/w5456448820/FnDepot`
- JSON 直链：`https://raw.githubusercontent.com/w5456448820/FnDepot/main/fnpack.json`

## 应用列表

| 应用 | 应用标识 | 最新版本 | 架构 | 服务端口 | 源码 | 测试状态 | 详情 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 证件号生成器 | `zjhsql` | 1.2.6 | all（x86_64 / aarch64 全功能） | 23180 | [id-number-generator](https://github.com/w5456448820/id-number-generator) | 当前版本 1.2.6 全部通过：包结构与签名（开发者证书签名、`checksums.json` 逐文件校验，`META-INF` 16 项 `RSA-SHA256`，`manifest.checksum` 与 `app.tgz` MD5 一致，包内 `server` / `www` 与源码一致，不含调试页与 `__pycache__`）；只读生成接口限流（号码生成与证件照按调用方令牌桶限流，默认 60 次/分钟，超限 `429` 并带 `Retry-After`，加固专项 29 项通过）；调试探针页剥离（`_probe.html` 已移出 `src/www`，静态服务拒绝 `_` / `.` 开头的隐藏资源，`/_probe.html` 返回 `404`）；写权限鉴权（鉴权专项 41 项：无可信飞牛登录身份写操作 401、普通账号 403、TCP 直连伪造 `X-Trim-*` 无效、直连端口默认只读、显式启用本机口令后可写且 2 秒内二次写 429）；网关接入（网关专项 35 项：`/app/zjhsql` 前缀下 API 与静态资源正常、缺尾斜杠 301、相似前缀 404、目录穿越 404、`window.ZJS_BASE` 注入正确）；界面校验（冒烟 44 项：桌面 1440×900 与移动 390×844 各两组，身份权限条显示正确、未登录写操作被前端拦截且服务端无请求、`overflow=0`、无 JS 报错）；全面安全测试（127 项 0 失败，剩余 6 条提示为已知设计取舍）；功能（六类号码生成、证件照彩色 / 黑白、省市县三级联动、四类数据联网更新与恢复内置、检查更新、问题反馈）；最低系统版本 `manifest.os_min_version=1.1.3100`（统一网关要求）。1.2.6 已在 fnOS 实机完成覆盖安装验证（1.2.6、1.2.5、1.2.4 均实机验证通过，签名校验正常，应用中心页面正常打开）。历史版本的测试记录随对应版本记录于「版本历史」（见`zjhsql/README.md`） |
| HFish 蜜罐 | `HFish` | 1.0.0 | all（x86_64 / aarch64，包内双架构原生程序） | 4433 | 未公开（微步在线 HFish 3.3.6 官方二进制打包，工程未公开） | 当前版本 1.0.0 结构校验通过：开发者证书签名（`META-INF` 含 `checksums.json`、`developer.crt`、`signature.json`，算法 `RSA-SHA256`，证书与上传证书字节一致）；`manifest.checksum` 与包内 `app.tgz` MD5 一致；`app.tgz` 顶层为 `arm` / `config` / `ui` / `x86`，不含统一网关文件；`cmd/main`、`cmd/uninstall_callback`、`cmd/install_callback`、`cmd/upgrade_callback` 通过 `bash -n` 语法检查；`ui/config` 为 HTTPS 4433 直连（无 `gatewayPrefix` / `gatewaySocket`）；`manifest` 无 `install_dep_apps`、`os_min_version=0.0.1`。尚未在 fnOS 实机完成安装验证 |

- 应用源仓库（飞牛版本）：<https://github.com/w5456448820/FnDepot>。
- 应用标识即 `appname`，需与安装包 `manifest` 中的 `appname` 完全一致（区分大小写）。
- 应用详情（功能说明、版本历史、构建方法与校验值）见对应应用目录内的 `README.md`。

## 版本管理约定

- 版本号遵循 SemVer。每发布一个新版本：在 `fnpack.json` 的 `apps.<appname>.releases` 下新增一个版本键，登记该版本 `changelog`、`updated_at` 与 `packages.<arch>`（`download_url` / `sha256` / `size`）。
- **已发布版本的安装包不可变**：一旦登记，对应 fpk 不再覆盖改写；功能或图标有任何改动一律递增版本号重新发布，避免客户端 hash 校验冲突。
- 安装包存放位置：最新版本放在应用目录根下（`<appname>/<appname>-<版本>-all.fpk`），历史版本统一归档到 `<appname>/history/`。
- 例外：单个 FPK 超过 GitHub 单文件 100 MB 限制时，安装包以 GitHub Release 资产发布（tag 名 `v<版本>`），`download_url` 使用 Release 资产绝对地址，仓库内仅保存该目录的 `README.md`、`icon.png` 与预览图。
- 历史版本默认保留，客户端可回装旧版；单应用 `releases` 条目上限 100 个，超出需清理最旧归档。
- 各应用版本以 SemVer 独立演进；应用目录内的 `README.md` 只描述该应用当前形态与自身版本历史。

## 目录结构

```
.
├── fnpack.json                       # V2 源索引（客户端唯一入口，含各版本登记）
├── CHANGELOG.md                      # 变更记录
├── README.md                         # 源规范与应用列表（本文件）
├── zjhsql/                           # 应用目录：证件号生成器
    ├── README.md                     # 应用详情：说明 / 版本历史 / 构建 / 校验
    ├── zjhsql-1.2.6-all.fpk          # 当前版本（开发者证书签名包）
    ├── icon.png
    ├── previews/                     # 预览图：750 × 1624 px（手机竖屏），PNG，单张 < 5 MB
    │   ├── preview_1_page.png            # 首页生成选项（750×1624）
    │   ├── preview_2_dropdown.png        # 自定义下拉候选面板（750×1624）
    │   ├── preview_3_generate.png        # 生成结果输出（750×1624）
    │   ├── preview_4_biz.png             # 企业类三号（统一社会信用代码 / 注册号 / 组织机构代码）（750×1624）
    │   ├── preview_5_phone_bank.png      # 手机号码与银行卡号（750×1624）
    │   ├── preview_6_photo.png           # 居民身份证件照生成（750×1624）
    │   ├── preview_7_update.png          # 数据来源与联网更新（750×1624）
    │   ├── preview_8_about.png           # 关于弹窗（750×1624）
    │   └── preview_9_checkupdate.png     # 检查更新弹窗（750×1624）
    ├── history/                      # 历史版本归档
    │   ├── zjhsql-1.2.5-all.fpk
    │   ├── zjhsql-1.2.3-all.fpk
    │   ├── zjhsql-1.2.2-all.fpk
    │   ├── zjhsql-1.2.0-all.fpk
    │   ├── zjhsql-1.1.9-all.fpk
    │   ├── zjhsql-1.1.8-all.fpk
    │   ├── zjhsql-1.1.7-all.fpk
    │   ├── zjhsql-1.1.6-all.fpk
    │   ├── zjhsql-1.1.5-all.fpk
    │   ├── zjhsql-1.1.4-all.fpk
    │   ├── zjhsql-1.1.3-all.fpk
    │   ├── zjhsql-1.1.2-all.fpk
    │   ├── zjhsql-1.1.1-all.fpk
    │   ├── zjhsql-1.1.0-all.fpk
    │   ├── zjhsql-1.0.2-all.fpk
    │   ├── zjhsql-1.0.1-all.fpk
    │   ├── zjhsql-1.0.0-all.fpk
    │   ├── zjhsql-1.0.0-x86.fpk      # 合并前 x86 单包（仅存档，未在 releases 登记）
    │   └── zjhsql-1.0.0-arm.fpk      # 合并前 arm 单包（仅存档，未在 releases 登记）
    └── src/                          # 打包源码（飞牛 FPK 工程，见 src/README.md）
        ├── manifest
        ├── cmd/  config/  wizard/  ui/  www/
        ├── server/                   # 服务端实现（含 vendor 依赖，已入库）
        └── build/                    # build_fpk.py 打包脚本、check_elf_deps.py 依赖自检
└── HFish/                            # 应用目录：HFish 蜜罐（安装包为 Release v1.0.0 资产）
    ├── README.md                  # 应用说明、版本历史、校验与构建方式
    └── icon.png                   # 应用图标（256 × 256 PNG）
```

新增应用时按同一布局落位：`<appname>/{<appname>-<版本>-all.fpk, icon.png, previews/, history/, README.md}`，并在 `fnpack.json` 中补齐相对 URL。
大体积安装包（> 100 MB）走 Release 资产布局：`<appname>/README.md` + `<appname>/icon.png`，FPK 作为 GitHub Release `v<版本>` 的资产上传。

## 说明

- 外部源由用户自行添加，源作者不对使用后果作担保，请自行评估风险。
