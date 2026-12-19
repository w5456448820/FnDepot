# 证件号生成器（`zjhsql`）

飞牛 fnOS 第三方应用。生成统一社会信用代码、营业执照注册号、组织机构代码、居民身份证号码、手机号码与银行卡号，支持 GB/T 2260 三级行政区划联动与 GB 32100 / GB 11643 / ISO 7064 / Luhn 校验位计算；内置居民身份证件照生成（彩色 / 黑白、自动抠图、JPEG / PNG）与行政区划 / 银行 BIN / 手机号段 / 民族代码四类数据联网更新。

| 项目 | 内容 |
| --- | --- |
| 应用标识 | `zjhsql` |
| 最新版本 | 1.2.0 |
| 架构 | all（x86_64 / aarch64 全功能） |
| 服务端口 | 23180 |
| 应用源仓库 | FnDepot：[https://github.com/w5456448820/FnDepot](https://github.com/w5456448820/FnDepot) |
| 上游源码 | [id-number-generator](https://github.com/w5456448820/id-number-generator) |
| 当前安装包 | `zjhsql-1.2.0-all.fpk`（历史版本在 `history/`） |
| 包签名 | 开发者证书签名（`META-INF/`：`developer.crt` / `signature.json` / `checksums.json`），1.1.7 起生效 |

所有号码均为随机虚构，仅供软件开发测试、系统联调与数据脱敏演示使用。

## 测试状态

- 包结构校验、开发者证书签名与 `checksums.json` 逐文件校验、算法与接口、浏览器端功能、证件照与数据更新、界面与省市县联动、双架构 vendor 解包与 ELF 依赖闭合：通过
- 1.1.7 签名包 ARM、X86 实机测试通过
- 1.1.8 仅界面与版本展示、仓库链接改动：本地构建、包结构与签名校验、`/api/meta` 运行校验通过，未做实机安装
- 1.1.9 移除数据更新与检查更新入口、问题反馈改指 FnDepot：本地构建、包结构、签名与 `/api/meta` 运行校验通过，未做实机安装
- 1.2.0 恢复 1.1.8 界面结构、检查更新改比对 FnDepot Releases 包版本、按钮连点修复：本地构建、包结构、签名、`checksums.json` 逐文件校验与 `/api/meta`、`/api/app/latest` 运行校验通过；用户 fnOS 实机安装验证通过

## 实现要点

- 源码含 `manifest`、`app/server`（生成算法与内置 http 服务）、`app/www`（单页前端）、`cmd` 生命周期脚本；`app/server` 另含证件照与数据更新模块，并在 `app/server/vendor` 内置预编译 Pillow 副本（x86_64 + aarch64 双架构）。
- 1.0.2 起，`app/server/idgen.py` 的算法、校验位规则与 `pca-code.json` / `banks.json` / `phonearea.json` / `nations.json` 数据均抽取自上游 id-number-generator V3.2.5 源码（同源同版本），并新增 Web 服务层与 `generate()` / `districts_payload()` / `meta_payload()` 接口封装。
- 1.1.0 起，上游桌面版的证件照生成与四类数据联网更新一并移植进网页版：证件照按 2480x3508 居民身份证扫描件模板渲染（彩色 / 黑白、自动抠图、容差可调、JPEG / PNG），数据更新支持检查、写副本、失败回滚与恢复内置。**上游的 Tkinter 桌面界面不再保留**，改由浏览器 Web 界面承载同等功能（安装后在 fnOS 桌面点击图标即打开该页面）。
- 证件照依赖 Pillow：包内已内置 cp311 / cp312 Wheel 解压副本（x86_64 与 aarch64 双架构混放于同一 `cpXYZ` 目录），系统无 Pillow 时自动加载；该副本须自带 `pillow.libs` 下的全部 `DT_NEEDED` 依赖（含 Pillow 13 硬依赖的 `libxcb` 及其 `libXau`，缺失会导致导入失败），打包流程已内置 ELF 依赖自检。两架构扩展文件名带平台标记，CPython 按 `EXT_SUFFIX` 只导入本机架构，互不干扰。
- 1.1.8 起界面区分两个版本号：页头与「关于」显示 FPK 包版本（`manifest.version`，由服务端运行时读取并随 `/api/meta` 返回），「算法内核」保留上游算法版本 V3.2.5；「项目仓库」链接指向应用源仓库 FnDepot。
- 1.2.0 起恢复 1.1.9 删除的联网数据更新与检查更新入口（页头 `#btnData`、页脚 `#lnkUpd` 及配套脚本自 1.1.8 提交 `a4752ab` 还原），检查更新改为比对应用源仓库的 FPK 包版本：`server/idgen.py` 的 `RELEASE_PAGE` / `RELEASE_API`（`https://api.github.com/repos/w5456448820/FnDepot/releases?per_page=30`）/ `RELEASE_TAG_RE`，`server/datasync.py` 的 `check_release()` 遍历 FnDepot Releases、跳过 draft 与非本应用 tag，取版本号最大的 Release，`/api/app/latest` 返回 `tag` / `version` / `current` / `kernel` / `pkg_version` / `is_newer` / `page` / `repo`；「检查更新」弹窗显示「当前版本 V1.2.0（算法内核 3.2.5）」并注明升级走应用中心 FPK 应用包，本页只比对包版本。按钮连点由 `srcDlgAlive()`、`btn.disabled` 守卫与 `_updChecking` 标志防重；「问题反馈」仍指 `https://github.com/w5456448820/FnDepot/issues/new`（1.1.9 的修复保留）。后端 `/api/update/status` 与数据更新接口沿用上游实现。

## 版本历史

| 版本 | 发布日期 | 状态 | 变更摘要 |
| --- | --- | --- | --- |
| 1.2.0 | 2026-12-19 | 当前 | 撤销 1.1.9 的界面删减，恢复 1.1.8 界面结构，并把「检查更新」改为比对应用源仓库的 FPK 包版本；算法、校验位规则、接口字段、内置数据与 `vendor` Pillow 304 个文件无变更，1.1.9 可覆盖升级。① 页头「数据更新」按钮（`#btnData`）、页脚「检查更新」链接（`#lnkUpd`）及 `renderSources` / `srcFootActions` / `syncData` / `resetData` / `reloadMeta` / `openSrcDlg` / `plainNotes` / `checkUpdate` 整段脚本与事件绑定，自 1.1.8 提交 `a4752ab` 还原，`www/index.html` 由 49134 字节回升至 58326 字节。② 检查更新改指 FnDepot Releases：`server/idgen.py` 新增 `RELEASE_PAGE`、`RELEASE_API`、`RELEASE_TAG_RE`（识别 `v1.1.9` / `1.1.9` / `zjhsql-v1.1.9`，跳过其它应用 tag），`server/datasync.py` 的 `check_release()` 遍历 Releases 取版本号最大者，`/api/app/latest` 返回 `tag` / `version` / `current` / `kernel` / `pkg_version` / `is_newer` / `page` / `repo`，弹窗按包版本展示并注明升级走应用中心。③ 按钮连点修复：新增 `srcDlgAlive()` 守卫，`syncData()` / `resetData()` 加 `btn.disabled` 入口守卫并在请求后恢复按钮与文案，`checkUpdate()` 加 `_updChecking` 标志，连点只提示不重复请求。④ `manifest.version` 与 `_PKG_VERSION_FALLBACK` 同步为 1.2.0。本版签名包 size `21114150`、SHA256 `bc76be602d252c21f13339fd4c3ddcc79a066cbda0f1b88c30185c73879efabf`，包结构、签名、`checksums.json` 与 `/api/meta`、`/api/app/latest` 运行校验通过，未做实机安装；1.1.9 安装包已归档至 `history/` |
| [1.1.9](https://github.com/w5456448820/FnDepot/releases/tag/v1.1.9) | 2026-12-18 | 历史归档 | 界面移除联网数据更新与检查更新入口（用户截图反馈要求），问题反馈改指应用源仓库；算法、校验位规则、接口字段、内置数据与 `vendor` Pillow 304 个文件无变更，1.1.8 可覆盖升级。① 删除页头「数据更新」按钮（`#btnData`）与页脚「检查更新」链接（`#lnkUpd`），连同 `renderSources` / `srcFootActions` / `syncData` / `resetData` / `reloadMeta` / `openSrcDlg` / `plainNotes` / `checkUpdate` 整段脚本与两个事件绑定，`www/index.html` 由 54489 字节降至 49134 字节；后端 `/api/app/latest`、`/api/update/status` 与 `server/datasync.py` 未删除（接口仍可直连，遗留待清理）。② 问题反馈改指 `https://github.com/w5456448820/FnDepot/issues/new`：`server/idgen.py` 新增 `FEEDBACK_URL = REPO_URL + "/issues/new"` 并由 `meta_payload()` 随 `/api/meta` 返回，前端 `FEEDBACK_URL` 默认值与 `boot()` 同步（优先 `META.feedback_url`，缺失时由 `META.repo_url` 派生），修复此前复制到的是上游仓库 issues 的问题。③ `manifest.version` 与兜底 `_PKG_VERSION_FALLBACK` 同步递增为 1.1.9。本版包结构、签名与 `checksums.json` 逐文件校验、`/api/meta` 运行校验通过，未做实机安装；1.1.8 安装包已归档至 `history/` |
| [1.1.8](https://github.com/w5456448820/FnDepot/releases/tag/v1.1.8) | 2026-12-18 | 历史归档 | 界面三处调整，算法、校验位规则、接口与内置数据无变更，1.1.7 可覆盖升级；包内 `vendor` Pillow 304 个文件不变，签名结构与 1.1.7 相同。① 主界面版本号改为显示 FPK 包版本：页头与「关于」显示 `manifest.version`（V1.1.8），不再用算法版本充当软件版本，算法版本改标为「算法内核 V3.2.5」；服务端 `PKG_VERSION` 改为运行时读取同包 `manifest`（读不到回退内置 1.1.8），此后随包发布无需改代码。② 「关于」弹窗四行字段改为行式分散对齐（新增 `.abr` 行布局，标签定宽两端对齐、冒号与取值列对齐），替代原 `<br>` 拼接。③ 应用内「项目仓库」链接由上游源码仓库改为应用源仓库 FnDepot（页脚、关于弹窗、「复制仓库链接」按钮同步），检查更新与问题反馈仍指向上游 `id-number-generator`（新增 `UPSTREAM_REPO_URL`）。本版包结构、签名与 `checksums.json` 逐文件校验、`/api/meta` 运行校验通过，未做实机安装；1.1.7 安装包已归档至 `history/` |
| [1.1.7](https://github.com/w5456448820/FnDepot/releases/tag/v1.1.7) | 2026-12-18 | 历史归档 | 改用飞牛官方 `fnpack` 1.3.4 重新组包并以开发者证书签名：包内新增 `META-INF/`（`developer.crt`、`signature.json`（`version=1`、`RSA-SHA256`、`certificate_sha256` 与证书指纹一致）、`checksums.json` 逐文件 SHA256），安装时由系统校验签名与包完整性，1.0.0 起的既往包均为未签名包；打包按官方标准布局组装（`manifest`、`ICON.PNG`、`ICON_256.PNG`、`cmd`、`config`、`wizard` 在包根，运行文件归入 `app/`），`app.tgz` 内仍为 `config` / `server` / `ui` / `www`；`vendor` Pillow 副本、生成算法、校验位规则、接口与内置数据均无变更，1.1.6 可覆盖升级；签名包 ARM、X86 实机安装与功能验证通过（fnOS 实机，系统签名校验通过，Web 界面、六类号码生成、证件照彩色 / 黑白、四类数据接口均正常） |
| [1.1.6](https://github.com/w5456448820/FnDepot/releases/tag/v1.1.6) | 2026-12-15 | 历史归档 | 补齐 arm 架构依赖：包内 Pillow 13.0.0 副本由仅 x86_64 扩为 x86_64 + aarch64 双架构（cp311 / cp312 各含两套扩展与 `pillow.libs`，304 个文件约 59.8 MB），arm 设备无需系统自带 Pillow 即可使用证件照功能，1.1.0 起的该限制消除；两架构扩展文件名带平台标记、CPython 按 `EXT_SUFFIX` 只导入本机架构，`pillow.libs` hashed 库名不同且 RUNPATH 均为 `$ORIGIN/../pillow.libs`，同目录混放不冲突；ELF 自检补充 aarch64 动态链接器白名单，cp311 / cp312 依赖闭合。算法与接口无变更，可覆盖升级；ARM 实机安装与功能验证通过（fnOS ARM64 实测） |
| 1.1.5 | 2026-12-15 | 历史归档 | 界面四项调整与下拉越界修复（用户截图反馈）：自定义下拉候选面板改为按输入框所在卡片矩形计算可用空间，下方足够向下展开并压缩高度、不足时贴输入框向上展开，面板不再越出卡片覆盖其他模块；顶部移除「保存位置」按钮（现为数据更新 / 关于 / 重置）；底部合规声明改为水平居中；数据与更新面板重做为「数据来源与联网更新」（两段说明、6 列表格、四类数据来源行与官方来源链接，底部为立即联网更新 / 恢复内置数据 / 关 闭），`/api/meta` 新增 `sources` 实时统计字段。1308×706 验证 13 个下拉均在卡片内、在舞台内；算法与接口（仅新增字段）无变更，可覆盖升级；X86 实机安装与功能验证通过（用户实测） |
| 1.1.4 | 2026-12-14 | 历史归档 | 修复自定义下拉候选面板位置错乱：面板用输入框 `offsetLeft/offsetTop` 定位，而输入框 `offsetParent` 是所在卡片，卡片偏移被当成 0，面板整体平移（实测偏左约 176px、偏上约 281px）。改为按输入框与 `#stage` 的 `getBoundingClientRect` 差值定位并按当前缩放比还原舞台坐标，宽度按缩放后实际宽度计算，越界贴边、下方不足时向上弹出（阈值改用舞台真实高度）。五种视口验证常规下拉偏差 0 / +1px。算法与接口无变更，可覆盖升级 |
| 1.1.3 | 2026-12-14 | 历史归档 | 修复五项界面与功能问题：结果输出框取消只读并支持手输（身份证号自动清洗为规范 18 位，手输可直接生成证件照）；下拉候选改为自绘中文面板，修复地区 / 性别 / 民族 / 银行 / 日期只显示「随机」或 `[object Object]`，省市县按行政区划码三级联动；证件照生成提速（抠图缓存、彩黑并行、保存参数优化，界面显示耗时）；修复页面底部多余滚动条并固定 1308×706 等比缩放。算法与接口无变更，可覆盖升级 |
| 1.1.2 | 2026-12-14 | 历史归档 | 首页按上游 V3.2.5 桌面版重做双栏卡片布局（配色、卡片尺寸与控件位置对齐桌面源码），检查更新与数据更新收进页头模态、页脚外链改为复制链接；修复身份证省市县下拉只有「随机」的联动缺失；默认值改为「随机」并补齐示例预填；fnOS 入口 `type` 改为 `iframe`，窗口内打开。算法与接口无变更，可覆盖升级 |
| 1.1.1 | 2026-12-14 | 历史归档 | 修复 1.1.0 在 fnOS 实机上证件照不可用（包内 Pillow 缺 `libxcb` / `libXau`，报 `cannot open shared object file`），补齐两库并新增打包前 ELF 依赖自检；功能与接口无变更，可覆盖升级 |
| 1.1.0 | 2026-12-14 | 历史归档 | 移植上游桌面版的证件照生成（2480x3508、彩色/黑白、自动抠图、JPEG/PNG）与四类数据联网更新（状态查看、失败回滚、恢复内置）；包内内置 x86_64 Pillow，无需系统依赖；Tkinter 界面由 Web 界面替代。可覆盖升级 |
| 1.0.2 | 2026-12-14 | 历史归档 | 内核跟随上游 id-number-generator V3.2.5 重写，新增手机号码与银行卡号，共六类号码；新增 `/api/meta` 元数据接口与完整生成参数（三级区划、生日性别、机构代码带/不带横线、手机号运营商、银行与卡类型）；前端改为六标签单页界面 |
| 1.0.1 | 2026-11-20 | 历史归档 | 修复重装后图标显示异常（包内图标恢复为应用原始 256x256 图标），功能无变更，可覆盖升级 |
| 1.0.0 | 2026-11-20 | 历史归档 | 首个版本；x86 / arm 双包合并为 platform=all 单包。已知问题：包内图标取自 arm 包，重装后图标异常 |

完整变更记录见 [../CHANGELOG.md](../CHANGELOG.md)。

## 构建

`src/` 为该应用 FPK 安装包的完整构建源码，发布包可由源码复现（同输入字节一致）：

- 打包（未签名）：`python build/build_fpk.py`（版本取 `manifest`，可用 `--version` 覆盖），产物由脚本自行组装
- 打包（签名，1.1.7 起正式发布用）：源码按飞牛官方标准布局组装后，用官方 `fnpack` 1.3.4 执行 `fnpack build` 并用本机开发者证书签名，产物含 `META-INF/`
- 依赖：`src/server/vendor` 为 Pillow 13.0.0 预编译扩展（cp311 / cp312，x86_64 + aarch64 双架构，304 个文件约 59.8 MB），已随源码入库，克隆即可打包
- 校验：用源码（含已入库双架构 vendor）打包 1.1.6 得到的大小与 SHA256，与 `history/zjhsql-1.1.6-all.fpk` 完全一致；1.1.7 仅改用官方 `fnpack` 组包并签名，`app.tgz` 内运行文件与 1.1.6 一致，未改动源码；1.1.8 改动了 `www/index.html`、`server/idgen.py` 与 `manifest`（版本号展示与仓库链接），`app.tgz` 与 1.1.7 不同，签名包哈希以「安装包校验」表登记值为准

构建细节与依赖说明见 [src/README.md](src/README.md)。

## 安装包校验

| 文件 | 版本 | 架构 | 大小（Bytes） | SHA256 |
| --- | --- | --- | --- | --- |
| `zjhsql-1.2.0-all.fpk` | 1.2.0 | all | 21114150 | `bc76be602d252c21f13339fd4c3ddcc79a066cbda0f1b88c30185c73879efabf` |
| `history/zjhsql-1.1.9-all.fpk` | 1.1.9 | all | 21111912 | `51df1b0b6bc708d915909df4a5e03a42c3daaa0a9834d32d4736ab6fe4fc7dae` |
| `history/zjhsql-1.1.8-all.fpk` | 1.1.8 | all | 21112852 | `3b7d003d0afcd6fb7e8f2145e778cf26908f458ad912ac01986e01703ed88476` |
| `history/zjhsql-1.1.7-all.fpk` | 1.1.7 | all | 21111541 | `15a9411b5d2723ce8341e8b75ffb43cd9a6c38a8a067619907c373efd3d3059e` |
| `history/zjhsql-1.1.6-all.fpk` | 1.1.6 | all | 20504339 | `88af07dcb9b6f5020a4701088f114c460717ed69402686ad691f3925bafcf0e5` |
| `history/zjhsql-1.1.5-all.fpk` | 1.1.5 | all | 11952646 | `70a78c288da39aeae1cf88d2bc452ca8f9933b1b91816a5763206d5cc4a500f8` |
| `history/zjhsql-1.1.4-all.fpk` | 1.1.4 | all | 11951828 | `8d4eb4295aa6bbf892d93f0dcdcbb2bfd15c424ad9d737ba4309b89c9ffddf64` |
| `history/zjhsql-1.1.3-all.fpk` | 1.1.3 | all | 11951401 | `b5a493695849838eb44cfdef49676be3fc2508ff9cd914ae291a000ded333709` |
| `history/zjhsql-1.1.2-all.fpk` | 1.1.2 | all | 11946101 | `bad0c42aa1e219f018e683cd47cb693ecea43ed068d288a650e82dbc4acf6d76` |
| `history/zjhsql-1.1.1-all.fpk` | 1.1.1 | all | 11943358 | `602449e5f33b01af2412bc098ee24bbaa17837f48af6e854e1197c5211a299fb` |
| `history/zjhsql-1.1.0-all.fpk` | 1.1.0 | all | 11829645 | `db904100ae9c4c02e8f54ffec964bc7a2ecfa3abc902d1a0471b0ce550e2e55d` |
| `history/zjhsql-1.0.2-all.fpk` | 1.0.2 | all | 241632 | `5eb9fd9b0ea56cd385c150b6a9223c872811958d87cf72f8e6a4f049f98eb5d2` |
| `history/zjhsql-1.0.1-all.fpk` | 1.0.1 | all | 90552 | `0658741b7358290b6d1dec2564cfadecbca3f0114892338ccfcd14005be5b21c` |
| `history/zjhsql-1.0.0-all.fpk` | 1.0.0 | all | 57466 | `b5211dce5c5f8d7e473b5680252495db4910fb8441cdd615c180356a54731430` |
| `history/zjhsql-1.0.0-x86.fpk` | 1.0.0 | x86 | 90588 | `6ac02f19dd93cf977bf22c7f9751cb8a146658043aebac381de75103975d0b89` |
| `history/zjhsql-1.0.0-arm.fpk` | 1.0.0 | arm | 58162 | `6a945e6af85ddf81ff0d013713d54bc483e2469aa43df5691b681103db7a2b82` |

1.0.x 各版本包内仅含 shell 生命周期脚本、Python 标准库服务端与静态前端资源，不含架构相关二进制，x86 与 arm 设备通用。1.1.1 起包内该 Pillow 副本补齐 `libxcb` / `libXau`（Pillow 13 的 `_imaging.so` 硬依赖，1.1.0 缺失导致证件照不可用）。1.1.0 起为实现证件照功能，包内新增 `app/server/vendor` 下的预编译 Pillow 扩展（cp311 / cp312）：1.1.0–1.1.5 仅含 x86_64，arm 设备需系统自带 Pillow 才有证件照功能；1.1.6 起扩为 x86_64 + aarch64 双架构，两架构开箱即用。仍按 `platform=all` 单包分发。x86 / arm 两个单包为 1.0.0 合并前形态，仅作历史存档。

## 安装注意

1.1.7 起安装包由开发者证书签名，安装时由系统校验签名与包完整性；1.1.6 及更早版本为未签名包，安装时 fnOS 会提示「未经验证应用的安全提示」，需手动确认。
