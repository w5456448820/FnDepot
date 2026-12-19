# 飞牛 fnOS 第三方应用源（FnDepot V2）

个人维护的飞牛 fnOS 外部应用源，格式遵循 [FnDepot V2 规范](https://github.com/EWEDLCM/FnDepot)，仅收录自研且已在真机实测通过的应用。

本仓库根目录只承载源规范与仓库内的应用列表；每个应用的**详细说明、版本历史、构建方法与安装包校验记录**，见该应用目录内的 `README.md`。

仓库按应用分目录：根目录下每个应用一个目录（目录名即 `appname`），该应用的**当前版本**安装包、图标与预览图集中在内；**历史版本**安装包归档在同目录的 `history/` 子目录，并由 `fnpack.json` 的 `releases` 逐版本登记。

## 添加源

在 FnDepot 客户端（需 v0.0.7 或更高版本）中添加以下任一地址：

- GitHub 仓库根地址：`https://github.com/w5456448820/FnDepot`
- JSON 直链：`https://raw.githubusercontent.com/w5456448820/FnDepot/main/fnpack.json`

## 应用列表

| 应用 | 应用标识 | 最新版本 | 架构 | 服务端口 | 源码 | 测试状态 | 详情 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 证件号生成器 | `zjhsql` | 1.2.0 | all（x86_64 / aarch64 全功能） | 23180 | [id-number-generator](https://github.com/w5456448820/id-number-generator) | 包结构校验、开发者证书签名与 `checksums.json` 逐文件校验、算法与接口、浏览器端功能、证件照与数据更新、界面与省市县联动、双架构 vendor 解包与 ELF 依赖闭合 —— 均通过<br>1.1.7 签名包 ARM、X86 实机测试通过<br>1.1.9 移除数据更新与检查更新入口、问题反馈改指应用源仓库，未实机安装；1.2.0 恢复 1.1.8 界面结构、检查更新改比对应用源 Releases 包版本、按钮连点修复 —— 本地构建、包结构、签名与运行校验通过，用户 fnOS 实机安装验证通过 | [应用说明、版本历史与校验](zjhsql/README.md) |

- 应用源仓库（飞牛版本）：<https://github.com/w5456448820/FnDepot>。
- 应用标识即 `appname`，需与安装包 `manifest` 中的 `appname` 完全一致（区分大小写）。
- 应用详情（功能说明、版本历史、构建方法与校验值）见对应应用目录内的 `README.md`。

## 版本管理约定

- 版本号遵循 SemVer。每发布一个新版本：在 `fnpack.json` 的 `apps.<appname>.releases` 下新增一个版本键，登记该版本 `changelog`、`updated_at` 与 `packages.<arch>`（`download_url` / `sha256` / `size`）。
- **已发布版本的安装包不可变**：一旦登记，对应 fpk 不再覆盖改写；功能或图标有任何改动一律递增版本号重新发布，避免客户端 hash 校验冲突。
- 安装包存放位置：最新版本放在应用目录根下（`<appname>/<appname>-<版本>-all.fpk`），历史版本统一归档到 `<appname>/history/`。
- 历史版本默认保留，客户端可回装旧版；单应用 `releases` 条目上限 100 个，超出需清理最旧归档。
- 各应用版本以 SemVer 独立演进；应用目录内的 `README.md` 只描述该应用当前形态与自身版本历史。

## 目录结构

```
.
├── fnpack.json                       # V2 源索引（客户端唯一入口，含各版本登记）
├── CHANGELOG.md                      # 变更记录
├── README.md                         # 源规范与应用列表（本文件）
└── zjhsql/                           # 应用目录：证件号生成器
    ├── README.md                     # 应用详情：说明 / 版本历史 / 构建 / 校验
    ├── zjhsql-1.2.0-all.fpk          # 当前版本（开发者证书签名包）
    ├── icon.png
    ├── previews/
    │   ├── preview_1_page.png            # 首页双栏卡片界面
    │   ├── preview_2_dropdown.png        # 自定义下拉候选面板
    │   ├── preview_3_generate.png        # 生成结果输出
    │   ├── preview_4_biz.png             # 企业类三号（统一社会信用代码 / 注册号 / 组织机构代码）
    │   ├── preview_5_phone_bank.png      # 手机号码与银行卡号
    │   ├── preview_6_photo.png           # 居民身份证件照生成
    │   ├── preview_7_update.png          # 数据来源与联网更新
    │   ├── preview_8_about.png           # 关于弹窗
    │   └── preview_9_checkupdate.png     # 检查更新弹窗
    ├── history/                      # 历史版本归档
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
```

新增应用时按同一布局落位：`<appname>/{<appname>-<版本>-all.fpk, icon.png, previews/, history/, README.md}`，并在 `fnpack.json` 中补齐相对 URL。

## 说明

- 外部源由用户自行添加，源作者不对使用后果作担保，请自行评估风险。
