# 飞牛 fnOS 第三方应用源（FnDepot V2）

个人维护的飞牛 fnOS 外部应用源，格式遵循 [FnDepot V2 规范](https://github.com/EWEDLCM/FnDepot)，仅收录自研且已在真机实测通过的应用。

仓库按应用分目录：根目录下每个应用一个目录（目录名即 `appname`），该应用的**当前版本**安装包、图标与预览图集中在内；**历史版本**安装包归档在同目录的 `history/` 子目录，并由 `fnpack.json` 的 `releases` 逐版本登记。

## 添加源

在 FnDepot 客户端（需 v0.0.7 或更高版本）中添加以下任一地址：

- GitHub 仓库根地址：`https://github.com/w5456448820/FnDepot`
- JSON 直链：`https://raw.githubusercontent.com/w5456448820/FnDepot/main/fnpack.json`

## 应用列表

| 应用 | 应用标识 | 最新版本 | 架构 | 服务端口 | 源码 | 测试状态 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 证件号生成器 | `zjhsql` | 1.1.6 | all（x86_64 / aarch64 全功能） | 23180 | [id-number-generator](https://github.com/w5456448820/id-number-generator) | 包结构校验：通过<br>算法与接口验证：通过<br>浏览器端功能验证：通过<br>证件照与数据更新验证：通过<br>界面与省市县联动验证（1.1.2）：通过<br>界面交互 / 下拉候选 / 证件照耗时 / 视口无滚动条验证（1.1.3）：通过<br>下拉候选面板定位多视口验证（1.1.4，1600×1000 / 1400×900 / 1100×620 / 1024×600 / 900×520）：通过<br>下拉面板卡片内约束与数据来源弹层验证（1.1.5，1308×706 / 1180×650 / 964×520）：通过<br>双架构 vendor 解包核验与 ELF 依赖闭合（1.1.6）：通过<br>fnOS 实机安装：1.0.1 X86 通过；1.1.0 X86 安装通过，证件照因包内缺 libxcb 不可用（1.1.1 修复）；1.1.1 / 1.1.2 / 1.1.3 / 1.1.4 未做实机复测；1.1.5 X86 实机安装与功能验证：通过（用户实测）；1.1.6 ARM 实机安装与功能验证：通过（fnOS ARM64 实测：安装启动、Web 界面渲染、六类号码生成、证件照彩色 / 黑白、四类数据接口均正常，包内 vendor Pillow 13.0.0 直接加载无缺库） | 生成统一社会信用代码、营业执照注册号、组织机构代码、居民身份证号码、手机号码与银行卡号，支持 GB/T 2260 三级行政区划联动与 GB 32100 / GB 11643 / ISO 7064 / Luhn 校验位计算；内置居民身份证件照生成（彩色 / 黑白、自动抠图、JPEG / PNG）与行政区划 / 银行 BIN / 手机号段 / 民族代码四类数据联网更新 |

- 应用标识即 `appname`，需与安装包 `manifest` 中的 `appname` 完全一致（区分大小写）。
- 源码含 `manifest`、`app/server`（生成算法与内置 http 服务）、`app/www`（单页前端）、`cmd` 生命周期脚本；1.1.0 起 `app/server` 另含证件照与数据更新模块，并在 `app/server/vendor` 内置预编译 Pillow 副本（1.1.6 起为 x86_64 + aarch64 双架构）。
- 1.0.2 起，`app/server/idgen.py` 的算法、校验位规则与 `pca-code.json` / `banks.json` / `phonearea.json` / `nations.json` 数据均抽取自上游 [id-number-generator](https://github.com/w5456448820/id-number-generator) V3.2.5 源码（同源同版本），并新增 Web 服务层与 `generate()` / `districts_payload()` / `meta_payload()` 接口封装。
- 1.1.0 起，上游桌面版的**证件照生成**与**四类数据联网更新**已一并移植进网页版：证件照按 2480x3508 居民身份证扫描件模板渲染（彩色 / 黑白、自动抠图、容差可调、JPEG / PNG），数据更新支持检查、写副本、失败回滚与恢复内置。**上游的 Tkinter 桌面界面不再保留**，改由浏览器 Web 界面承载同等功能（安装后在 fnOS 桌面点击图标即打开该页面）。
- 证件照依赖 Pillow：包内已内置 cp311 / cp312 Wheel 解压副本（1.1.6 起 x86_64 与 aarch64 双架构混放于同一 `cpXYZ` 目录），系统无 Pillow 时自动加载；该副本须自带 `pillow.libs` 下的全部 `DT_NEEDED` 依赖（含 Pillow 13 硬依赖的 `libxcb` 及其 `libXau`，缺失会导致导入失败），打包流程已内置 ELF 依赖自检。两架构扩展文件名带平台标记，CPython 按 `EXT_SUFFIX` 只导入本机架构，互不干扰；arm 设备自 1.1.6 起同样开箱即用，无需系统 Pillow。

所有号码均为随机虚构，仅供软件开发测试、系统联调与数据脱敏演示使用。

## 版本管理约定

- 版本号遵循 SemVer。每发布一个新版本：在 `fnpack.json` 的 `apps.<appname>.releases` 下新增一个版本键，登记该版本 `changelog`、`updated_at` 与 `packages.<arch>`（`download_url` / `sha256` / `size`）。
- **已发布版本的安装包不可变**：一旦登记，对应 fpk 不再覆盖改写；功能或图标有任何改动一律递增版本号重新发布，避免客户端 hash 校验冲突。
- 安装包存放位置：最新版本放在应用目录根下（`<appname>/<appname>-<版本>-all.fpk`），历史版本统一归档到 `<appname>/history/`。
- 历史版本默认保留，客户端可回装旧版；单应用 `releases` 条目上限 100 个，超出需清理最旧归档。

### 版本历史（zjhsql）

| 版本 | 发布日期 | 状态 | 变更摘要 |
| --- | --- | --- | --- |
| 1.1.6 | 2026-12-15 | 当前 | 补齐 arm 架构依赖：包内 Pillow 13.0.0 副本由仅 x86_64 扩为 x86_64 + aarch64 双架构（cp311 / cp312 各含两套扩展与 `pillow.libs`，304 个文件约 59.8 MB），arm 设备无需系统自带 Pillow 即可使用证件照功能，1.1.0 起的该限制消除；两架构扩展文件名带平台标记、CPython 按 `EXT_SUFFIX` 只导入本机架构，`pillow.libs` hashed 库名不同且 RUNPATH 均为 `$ORIGIN/../pillow.libs`，同目录混放不冲突；ELF 自检补充 aarch64 动态链接器白名单，cp311 / cp312 依赖闭合。算法与接口无变更，可覆盖升级；ARM 实机安装与功能验证通过（fnOS ARM64 实测） |
| 1.1.5 | 2026-12-15 | 历史归档 | 界面四项调整与下拉越界修复（用户截图反馈）：自定义下拉候选面板改为按输入框所在卡片矩形计算可用空间，下方足够向下展开并压缩高度、不足时贴输入框向上展开，面板不再越出卡片覆盖其他模块；顶部移除「保存位置」按钮（现为数据更新 / 关于 / 重置）；底部合规声明改为水平居中；数据与更新面板重做为「数据来源与联网更新」（两段说明、6 列表格、四类数据来源行与官方来源链接，底部为立即联网更新 / 恢复内置数据 / 关 闭），`/api/meta` 新增 `sources` 实时统计字段。1308×706 验证 13 个下拉均在卡片内、在舞台内；算法与接口（仅新增字段）无变更，可覆盖升级；X86 实机安装与功能验证通过（用户实测） |
| 1.1.4 | 2026-12-14 | 历史归档 | 修复自定义下拉候选面板位置错乱：面板用输入框 `offsetLeft/offsetTop` 定位，而输入框 `offsetParent` 是所在卡片，卡片偏移被当成 0，面板整体平移（实测偏左约 176px、偏上约 281px）。改为按输入框与 `#stage` 的 `getBoundingClientRect` 差值定位并按当前缩放比还原舞台坐标，宽度按缩放后实际宽度计算，越界贴边、下方不足时向上弹出（阈值改用舞台真实高度）。五种视口验证常规下拉偏差 0 / +1px。算法与接口无变更，可覆盖升级 |
| 1.1.3 | 2026-12-14 | 历史归档 | 修复五项界面与功能问题：结果输出框取消只读并支持手输（身份证号自动清洗为规范 18 位，手输可直接生成证件照）；下拉候选改为自绘中文面板，修复地区 / 性别 / 民族 / 银行 / 日期只显示「随机」或 `[object Object]`，省市县按行政区划码三级联动；证件照生成提速（抠图缓存、彩黑并行、保存参数优化，界面显示耗时）；修复页面底部多余滚动条并固定 1308×706 等比缩放。算法与接口无变更，可覆盖升级 |
| 1.1.2 | 2026-12-14 | 历史归档 | 首页按上游 V3.2.5 桌面版重做双栏卡片布局（配色、卡片尺寸与控件位置对齐桌面源码），检查更新与数据更新收进页头模态、页脚外链改为复制链接；修复身份证省市县下拉只有「随机」的联动缺失；默认值改为「随机」并补齐示例预填；fnOS 入口 `type` 改为 `iframe`，窗口内打开。算法与接口无变更，可覆盖升级 |
| 1.1.1 | 2026-12-14 | 历史归档 | 修复 1.1.0 在 fnOS 实机上证件照不可用（包内 Pillow 缺 `libxcb` / `libXau`，报 `cannot open shared object file`），补齐两库并新增打包前 ELF 依赖自检；功能与接口无变更，可覆盖升级 |
| 1.1.0 | 2026-12-14 | 历史归档 | 移植上游桌面版的证件照生成（2480x3508、彩色/黑白、自动抠图、JPEG/PNG）与四类数据联网更新（状态查看、失败回滚、恢复内置）；包内内置 x86_64 Pillow，无需系统依赖；Tkinter 界面由 Web 界面替代。可覆盖升级 |
| 1.0.2 | 2026-12-14 | 历史归档 | 内核跟随上游 id-number-generator V3.2.5 重写，新增手机号码与银行卡号，共六类号码；新增 `/api/meta` 元数据接口与完整生成参数（三级区划、生日性别、机构代码带/不带横线、手机号运营商、银行与卡类型）；前端改为六标签单页界面 |
| 1.0.1 | 2026-11-20 | 历史归档 | 修复重装后图标显示异常（包内图标恢复为应用原始 256x256 图标），功能无变更，可覆盖升级 |
| 1.0.0 | 2026-11-20 | 历史归档 | 首个版本；x86 / arm 双包合并为 platform=all 单包。已知问题：包内图标取自 arm 包，重装后图标异常 |

完整变更记录见 [CHANGELOG.md](CHANGELOG.md)。

## 目录结构

```
.
├── fnpack.json                       # V2 源索引（客户端唯一入口，含各版本登记）
├── CHANGELOG.md                      # 变更记录
├── README.md
└── zjhsql/                           # 应用目录：证件号生成器
    ├── zjhsql-1.1.6-all.fpk          # 当前版本
    ├── icon.png
    ├── previews/
    │   ├── preview_1_page.png
    │   ├── preview_2_dropdown.png
    │   ├── preview_3_generate.png
    │   ├── preview_4_photo.png
    │   └── preview_5_update.png
    ├── history/                      # 历史版本归档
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

新增应用时按同一布局落位：`<appname>/{<appname>-<版本>-all.fpk, icon.png, previews/, history/}`，并在 `fnpack.json` 中补齐相对 URL。

## 应用源码

`zjhsql/src/` 为该应用 FPK 安装包的完整构建源码，发布包可由源码复现（同输入字节一致）：

- 打包：`python build/build_fpk.py`（版本取 `manifest`，可用 `--version` 覆盖）
- 依赖：`server/vendor` 为 Pillow 13.0.0 预编译扩展（cp311 / cp312，x86_64 + aarch64 双架构，304 个文件约 59.8 MB），已随源码入库，克隆即可打包
- 校验：用源码（含已入库双架构 vendor）打包 1.1.6 得到的大小与 SHA256 与仓库内 `zjhsql-1.1.6-all.fpk` 完全一致

## 安装包校验

| 文件 | 版本 | 架构 | 大小（Bytes） | SHA256 |
| --- | --- | --- | --- | --- |
| `zjhsql/zjhsql-1.1.6-all.fpk` | 1.1.6 | all | 20504339 | `88af07dcb9b6f5020a4701088f114c460717ed69402686ad691f3925bafcf0e5` |
| `zjhsql/history/zjhsql-1.1.5-all.fpk` | 1.1.5 | all | 11952646 | `70a78c288da39aeae1cf88d2bc452ca8f9933b1b91816a5763206d5cc4a500f8` |
| `zjhsql/history/zjhsql-1.1.4-all.fpk` | 1.1.4 | all | 11951828 | `8d4eb4295aa6bbf892d93f0dcdcbb2bfd15c424ad9d737ba4309b89c9ffddf64` |
| `zjhsql/history/zjhsql-1.1.3-all.fpk` | 1.1.3 | all | 11951401 | `b5a493695849838eb44cfdef49676be3fc2508ff9cd914ae291a000ded333709` |
| `zjhsql/history/zjhsql-1.1.2-all.fpk` | 1.1.2 | all | 11946101 | `bad0c42aa1e219f018e683cd47cb693ecea43ed068d288a650e82dbc4acf6d76` |
| `zjhsql/history/zjhsql-1.1.1-all.fpk` | 1.1.1 | all | 11943358 | `602449e5f33b01af2412bc098ee24bbaa17837f48af6e854e1197c5211a299fb` |
| `zjhsql/history/zjhsql-1.1.0-all.fpk` | 1.1.0 | all | 11829645 | `db904100ae9c4c02e8f54ffec964bc7a2ecfa3abc902d1a0471b0ce550e2e55d` |
| `zjhsql/history/zjhsql-1.0.2-all.fpk` | 1.0.2 | all | 241632 | `5eb9fd9b0ea56cd385c150b6a9223c872811958d87cf72f8e6a4f049f98eb5d2` |
| `zjhsql/history/zjhsql-1.0.1-all.fpk` | 1.0.1 | all | 90552 | `0658741b7358290b6d1dec2564cfadecbca3f0114892338ccfcd14005be5b21c` |
| `zjhsql/history/zjhsql-1.0.0-all.fpk` | 1.0.0 | all | 57466 | `b5211dce5c5f8d7e473b5680252495db4910fb8441cdd615c180356a54731430` |
| `zjhsql/history/zjhsql-1.0.0-x86.fpk` | 1.0.0 | x86 | 90588 | `6ac02f19dd93cf977bf22c7f9751cb8a146658043aebac381de75103975d0b89` |
| `zjhsql/history/zjhsql-1.0.0-arm.fpk` | 1.0.0 | arm | 58162 | `6a945e6af85ddf81ff0d013713d54bc483e2469aa43df5691b681103db7a2b82` |

1.0.x 各版本包内仅含 shell 生命周期脚本、Python 标准库服务端与静态前端资源，不含架构相关二进制，x86 与 arm 设备通用。1.1.1 起包内该 Pillow 副本补齐 `libxcb` / `libXau`（Pillow 13 的 `_imaging.so` 硬依赖，1.1.0 缺失导致证件照不可用）。1.1.0 起为实现证件照功能，包内新增 `app/server/vendor` 下的预编译 Pillow 扩展（cp311 / cp312）：1.1.0–1.1.5 仅含 x86_64，arm 设备需系统自带 Pillow 才有证件照功能；1.1.6 起扩为 x86_64 + aarch64 双架构，两架构开箱即用。仍按 `platform=all` 单包分发。x86 / arm 两个单包为 1.0.0 合并前形态，仅作历史存档。

## 说明

- 安装包未签名，安装时 fnOS 会提示「未经验证应用的安全提示」，需手动确认。
- 外部源由用户自行添加，源作者不对使用后果作担保，请自行评估风险。
