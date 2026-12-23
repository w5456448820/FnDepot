# 证件号生成器（`zjhsql`）

飞牛 fnOS 第三方应用。生成统一社会信用代码、营业执照注册号、组织机构代码、居民身份证号码、手机号码与银行卡号，支持 GB/T 2260 三级行政区划联动与 GB 32100 / GB 11643 / ISO 7064 / Luhn 校验位计算；内置居民身份证件照生成（彩色 / 黑白、自动抠图、JPEG / PNG）与行政区划 / 银行 BIN / 手机号段 / 民族代码四类数据联网更新。

| 项目 | 内容 |
| --- | --- |
| 应用标识 | `zjhsql` |
| 最新版本 | 1.2.6 |
| 架构 | all（x86_64 / aarch64 全功能） |
| 服务端口 | 23180 |
| 应用源仓库 | FnDepot：[https://github.com/w5456448820/FnDepot](https://github.com/w5456448820/FnDepot) |
| 上游源码 | [id-number-generator](https://github.com/w5456448820/id-number-generator) |
| 当前安装包 | `zjhsql-1.2.6-all.fpk`（历史版本在 `history/`） |
| 包签名 | 开发者证书签名（`META-INF/`：`developer.crt` / `signature.json` / `checksums.json`），1.1.7 起生效 |

所有号码均为随机虚构，仅供软件开发测试、系统联调与数据脱敏演示使用。

## 测试状态

当前最新版本 1.2.6：

| 项目 | 状态 |
| --- | --- |
| 包结构与签名 | 包结构、开发者证书签名与 `checksums.json` 逐文件校验通过（`META-INF` 16 项，`RSA-SHA256`），`manifest` 内 `checksum` 与 `app.tgz` MD5 一致，包内 `server` / `www` 与源码逐字节一致，包内 `www` 仅 `index.html` 与图标（无调试页、无 `__pycache__`） |
| 架构 | all（x86_64 / aarch64）双架构 vendor 解包与 ELF 依赖闭合 |
| 只读接口限流 | 加固专项 29 项通过：`/api/generate`、`/api/photo` 按调用方令牌桶限流（默认 60 次/分钟），额度用尽后 `429` 且带 `Retry-After`，按速率回补后恢复 `200`；限流期间 `GET /api/health` 不受影响；阈值可由 `ZJH_READ_RATE_PER_MIN` / `ZJH_READ_BURST` 覆盖；与写操作 2 秒间隔策略相互独立 |
| 调试页剥离 | `_probe.html` 已移出 `src/www`（保留在 `devtools/`，不入包），`GET /_probe.html` 返回 `404`；静态服务对以 `_` / `.` 开头的隐藏资源统一返回 `404` |
| 写权限鉴权 | 鉴权专项 41 项通过：无可信登录身份写操作一律 `401`；TCP 直连伪造 `X-Trim-*` 头仍 `401`；网关普通账号 `403`；未启用 `ZJH_ALLOW_LOCAL_ADMIN` 时 `/api/auth/login` `403`；显式启用后口令登录可写、2 秒内二次写 `429`、退出后 `401` |
| 网关接入 | 网关专项 35 项通过：`GATEWAY_PREFIX=/app/zjhsql` 下 `/api/health`、`/api/session`、静态资源正常；`/app/zjhsql` `301` 补斜杠并保留查询串；相似前缀 404；编码路径可剥离；目录穿越 404；页面注入 `window.ZJS_BASE="/app/zjhsql/"` |
| 界面校验 | 界面冒烟 44 项通过（桌面 1440×900、移动 390×844 各跑默认只读与本机口令两组）：身份权限条与身份来源显示正确，未登录点「立即联网更新」「恢复内置数据」被前端拦截且服务端无写请求，管理员可恢复内置数据，`overflow=0`、无 JS 报错 |
| 功能 | 六类号码生成、证件照（彩色 / 黑白）、省市县三级联动、四类数据联网更新与恢复内置、检查更新、问题反馈正常 |
| 全面安全测试 | 全面安全测试 127 项 0 失败（覆盖只读与伪造身份、本机口令登录与会话、网关身份链、前缀与目录穿越、加密与配置审计、审计与口令泄露、响应头与信息暴露、输入健壮性与资源限制、前端与发布包一致性、协议层与写入面）；剩余 6 条提示为已知设计取舍（`Server` 头版本指纹、无 `CSP`、无 `X-Frame-Options`、未登录可读运行状态接口、首次口令明文入日志、Cookie 未设 `Secure`） |
| 实机验证 | 1.2.6 已在 fnOS 实机覆盖安装通过（1.2.6、1.2.5、1.2.4 签名包均在 fnOS 实机覆盖安装通过，签名校验正常，应用中心页面正常打开，号码生成 / 证件照 / 数据更新 / 检查更新功能无异常；1.2.3 亦通过） |

历史版本的测试记录不再逐版罗列，随对应版本记录于「版本历史」。

## 实现要点

- 源码含 `manifest`、`app/server`（生成算法与内置 http 服务）、`app/www`（单页前端）、`cmd` 生命周期脚本；`app/server` 另含证件照与数据更新模块，并在 `app/server/vendor` 内置预编译 Pillow 副本（x86_64 + aarch64 双架构）。
- 1.0.2 起，`app/server/idgen.py` 的算法、校验位规则与 `pca-code.json` / `banks.json` / `phonearea.json` / `nations.json` 数据均抽取自上游 id-number-generator V3.2.5 源码（同源同版本），并新增 Web 服务层与 `generate()` / `districts_payload()` / `meta_payload()` 接口封装。
- 1.1.0 起，上游桌面版的证件照生成与四类数据联网更新一并移植进网页版：证件照按 2480x3508 居民身份证扫描件模板渲染（彩色 / 黑白、自动抠图、容差可调、JPEG / PNG），数据更新支持检查、写副本、失败回滚与恢复内置。**上游的 Tkinter 桌面界面不再保留**，改由浏览器 Web 界面承载同等功能（安装后在 fnOS 桌面点击图标即打开该页面）。
- 证件照依赖 Pillow：包内已内置 cp311 / cp312 Wheel 解压副本（x86_64 与 aarch64 双架构混放于同一 `cpXYZ` 目录），系统无 Pillow 时自动加载；该副本须自带 `pillow.libs` 下的全部 `DT_NEEDED` 依赖（含 Pillow 13 硬依赖的 `libxcb` 及其 `libXau`，缺失会导致导入失败），打包流程已内置 ELF 依赖自检。两架构扩展文件名带平台标记，CPython 按 `EXT_SUFFIX` 只导入本机架构，互不干扰。
- 1.1.8 起界面区分两个版本号：页头与「关于」显示 FPK 包版本（`manifest.version`，由服务端运行时读取并随 `/api/meta` 返回），「算法内核」保留上游算法版本 V3.2.5；「项目仓库」链接指向应用源仓库 FnDepot。
- 1.2.0 起恢复 1.1.9 删除的联网数据更新与检查更新入口（页头 `#btnData`、页脚 `#lnkUpd` 及配套脚本自 1.1.8 提交 `a4752ab` 还原），检查更新改为比对应用源仓库的 FPK 包版本：`server/idgen.py` 的 `RELEASE_PAGE` / `RELEASE_API`（`https://api.github.com/repos/w5456448820/FnDepot/releases?per_page=30`）/ `RELEASE_TAG_RE`，`server/datasync.py` 的 `check_release()` 遍历 FnDepot Releases、跳过 draft 与非本应用 tag，取版本号最大的 Release，`/api/app/latest` 返回 `tag` / `version` / `current` / `kernel` / `pkg_version` / `is_newer` / `page` / `repo`；「检查更新」弹窗显示「当前版本 V1.2.0（算法内核 3.2.5）」并注明升级走应用中心 FPK 应用包，本页只比对包版本。按钮连点由 `srcDlgAlive()`、`btn.disabled` 守卫与 `_updChecking` 标志防重；「问题反馈」仍指 `https://github.com/w5456448820/FnDepot/issues/new`（1.1.9 的修复保留）。后端 `/api/update/status` 与数据更新接口沿用上游实现。
- 1.2.1 起数据管理写接口加身份与来源校验：`GET /api/session` 下发 HttpOnly + SameSite=Lax 的 `zjs_sid` Cookie（30 分钟滑动过期）与会话绑定写令牌，`/api/update`、`/api/update/sync`、`/api/data/reset` 统一走 `_guard_write()`（同源 → 会话有效 → `X-ZJS-Token` 与 Cookie 令牌双提交 `hmac.compare_digest` → 写操作 2 秒最小间隔），失败写 `audit: deny write` 审计日志；前端 `postJson()` 先取令牌再携带 `X-ZJS-Token` 提交，401/403 时自动重建会话重试一次。1.2.1 曾把 TCP 绑定收紧为 `127.0.0.1`，导致 fnOS 桌面 iframe 与浏览器直连 `http://<NAS_IP>:23180` 拒连，1.2.2 将 `HOST` 默认恢复 `0.0.0.0`（保留 `BIND_HOST` 覆盖），改用 `_is_internal_ip()` 内网来源白名单（IPv4 回环与私有网段、链路本地，IPv6 回环 / ULA / 链路本地，`::ffff:x.x.x.x` 先归一化）承担安全边界，非内网写操作 403。
- 1.2.3 起网页界面支持手机与窄屏：`www/index.html` 以 `MOBILE_MAX = 819` / `isMobileView()` 划分两种布局，视口 ≤ 819px 走单列流式（`@media (max-width:819px)`，560px 以下再收窄），取消 `#stage` 的 `transform` 缩放并按文档流排列；≥ 820px 仍为 1308×706 桌面舞台等比缩放，桌面坐标零变化。流式布局下 `buildFieldRows()` / `groupUnitPairs()` 重排字段行与单位配对，`placePopMobile()` 按输入框实际矩形定位候选面板（上下空间不足自动翻向），控件统一 42px 高、按钮最小宽 92px、滑块触摸区 32px。按钮连点改为统一冷却表 `inCool()` / `cool()` 加 `photoBusy()` 忙态，生成 / 证件照 / 数据更新 / 恢复 / 检查更新共用，触摸 tap 与 DOM 连点 5 次均只发 1 次请求。后端 `/api/data/reset` 在联网更新进行中直接拒绝，修复与后台更新的竞态；`build/build_fpk.py` 的 `EXCLUDE_FILES` 增加 `_probe.html`。
- 1.2.5 起数据更新与数据恢复绑定飞牛统一登录态并接入微应用网关：`server/server.py` 的 `_guard_write()` 先解析可信身份 `_trim_identity()`（仅采信经 `app.sock` 转发的 `X-Trim-Userid` / `X-Trim-Username` / `X-Trim-Isadmin`，TCP 直连伪造同名头无效），无可信身份立即 `401`、普通账号 `403`，再依次校验来源、同源、会话、`X-ZJS-Token` 双提交与 2 秒写频率，放行与拒绝均写 `audit: allow/deny write`；匿名访问不再获得会话与写令牌；直连端口 23180 默认只读，本机管理员口令登录改为显式 `ZJH_ALLOW_LOCAL_ADMIN=1` 才启用；界面新增身份权限条（`#srcAuth`）并在发请求前按 `write_allowed` 拦截。网关侧：`src/ui/config` 在 `.url.zjhsql.url` 内配置 `gatewayPrefix` / `gatewaySocket` / `url` / `allUsers`，`cmd/main` 监听 `${TRIM_APPDEST}/app.sock`（0666）并保留 TCP 端口；服务端新增前缀剥离收紧（相似前缀不误剥）、缺尾斜杠 `301`、HTML 注入 `window.ZJS_BASE` 供前端计算 API 基路径；网关来源不再硬性比对 `Origin` 主机，改由自定义令牌头 + CORS 预检兜底，直连模式保留严格同源校验。
- 1.2.6 起只读生成接口按来源限流并剥离调试探针页：`server/server.py` 新增 `take_read_token()` 令牌桶（`_READ_BUCKETS` + 锁，键为网关注入身份的 `uid:` 或直连来源 `ip:`，默认 `READ_RATE_PER_MIN = 60`、突发额度同速率，可由 `ZJH_READ_RATE_PER_MIN` / `ZJH_READ_BURST` 覆盖，桶表上限 2048 键、闲置 600 秒清理），`_guard_read_rate()` 超限返回 `429` + `Retry-After` 并写 `audit: throttle ...`，在 `_api_generate()` / `_api_photo()` 入口调用，与写操作 `WRITE_MIN_INTERVAL` 完全解耦；`_static()` 对文件名以 `_` 或 `.` 开头的资源直接 `404`，`_json()` 支持透传额外响应头（用于 `Retry-After`）；`src/www/_probe.html` 移至 `zjhsql/devtools/_probe.html`，打包脚本保留排除项。

## 版本历史

| 版本 | 发布日期 | 状态 | 变更摘要 |
| --- | --- | --- | --- |
| 1.2.6 | 2026-12-23 | 当前 | **安全加固：只读生成接口限流 + 调试探针页剥离**，1.2.5 可直接覆盖升级。① `POST /api/generate`、`POST /api/photo` 为纯 CPU 计算接口，新增按调用方令牌桶限流：带可信网关身份按 `uid` 计数、直连按来源 IP 计数，默认 60 次/分钟（突发同额度），超限 `429` 并带 `Retry-After` 与提示文案，同时写 `audit: throttle ...` 审计日志；与写操作 `WRITE_MIN_INTERVAL = 2.0` 秒间隔相互独立；阈值可由 `ZJH_READ_RATE_PER_MIN` / `ZJH_READ_BURST` 覆盖，桶表上限 2048 键、闲置 600 秒清理。② `src/www/_probe.html` 移至 `devtools/`（不参与打包），`_static()` 增加隐藏资源拦截：文件名以 `_` 或 `.` 开头直接 `404`，`GET /_probe.html` 由 `200` 变 `404`。③ `manifest.desc` 补充生成接口限流说明；`version` / `_PKG_VERSION_FALLBACK` 升至 `1.2.6`，算法内核 `APP_VERSION` 仍为 `3.2.5`，`os_min_version` 保持 `1.1.3100`，生成算法、校验位规则、内置数据与界面均无变更；预览图按 1.2.6 重拍。验证：加固专项 29 项、鉴权专项 41 项、网关专项 35 项、界面冒烟 44 项、全面安全测试 127 项 0 失败；包体 SHA256 `0e963d4bc8fddacf293a2114bcdedebfbee699c73ae59269b21d8a1d858b5a87`、大小 21132208 字节，`manifest.checksum` 与 `app.tgz` MD5 一致，`META-INF` 16 项 `RSA-SHA256` 签名完整，包内无 `_probe.html`。 |
| 1.2.5 | 2026-12-23 | 历史归档 | **数据更新与恢复绑定飞牛统一登录身份并接入微应用网关**（响应 1.2.3 审核驳回：数据管理读写操作未绑定真实用户登录身份），1.2.3 可直接覆盖升级。① `_guard_write()` 重写：无可信登录身份 `401`、普通账号 `403`，仅采信飞牛网关 `app.sock` 注入的 `X-Trim-*` 身份，TCP 直连伪造头无效；未登录不再下发会话与写令牌；直连端口默认只读，本机口令登录改为显式 `ZJH_ALLOW_LOCAL_ADMIN=1` 启用。② 界面新增身份权限条与前置权限拦截。③ 接入统一网关：`ui/config` 配置 `gatewayPrefix=/app/zjhsql`、`gatewaySocket=app.sock`，`cmd/main` 监听 `app.sock`，服务端支持前缀剥离、缺尾斜杠 `301`、`window.ZJS_BASE` 注入，网关来源改由令牌 + CORS 预检兜底。④ `manifest.os_min_version` 由 `0.0.1` 提升为 `1.1.3100`（飞牛统一网关最低系统版本要求），`desc` 同步标注最低要求 fnOS 1.1.3100。⑤ 鉴权 41 项、界面 44 项、网关 35 项共 120 项验证全部通过。 |
| [1.2.3](https://github.com/w5456448820/FnDepot/releases/tag/v1.2.3) | 2026-12-21 | 历史归档 | **网页界面新增手机 / 窄屏适配**，并修复移动端连点与更新竞态，1.2.2 可直接覆盖升级。① `www/index.html` 新增 `MOBILE_MAX = 819` 与 `isMobileView()`：≤ 819px 走单列流式布局（`@media (max-width:819px)`，560px 以下再收窄），取消 `#stage` 的 `transform` 缩放，页面按文档流纵向排列，不再横向溢出；≥ 820px 保持原 1308×706 桌面舞台等比缩放，桌面绝对坐标零变化。② 流式布局下由 `buildFieldRows()` / `groupUnitPairs()` 重排字段行与单位配对，`placePopMobile()` 按输入框实际矩形定位候选面板（上下不足自动翻向），断点跨越由 `_lastMobile` 触发重建；控件统一 42px 高、按钮最小宽 92px、滑块触摸区 32px。③ 按钮守卫统一为冷却表 `inCool()` / `cool()` 与 `photoBusy()` 忙态，覆盖生成、证件照、数据更新、恢复内置数据与检查更新，真实触摸 tap 与 DOM 连点 5 次均只发 1 次请求。④ `/api/data/reset` 在联网更新进行中直接拒绝，返回「正在联网更新，请更新完成后再恢复内置数据」，修复与后台更新的竞态。⑤ `build/build_fpk.py` 的 `EXCLUDE_FILES` 增加 `_probe.html`；`manifest.version` 与 `_PKG_VERSION_FALLBACK` 递增为 1.2.3，算法、校验位规则、接口字段、内置数据与 `vendor` Pillow 无变更。⑥ 预览图重做为手机竖屏规格：9 张由 1920×1080 改为 750 × 1624 px（PNG，单张 63 KB – 104 KB，远低于 5 MB），取自 1.2.3 包内服务的 750×1624 移动视口实拍，`preview_urls` 路径不变。本版签名包 size `21122999`、SHA256 `1a513099a9f0b652b512a13c146d8f7aae46f7f1baffd8f3be22d3c40017db8a`，包结构、签名、`checksums.json` 逐文件校验与桌面 / 移动端全量回归、接口冒烟全部通过，fnOS 实机覆盖安装验证通过；1.2.2 安装包已归档至 `history/` |
| [1.2.2](https://github.com/w5456448820/FnDepot/releases/tag/v1.2.2) | 2026-12-21 | 历史归档 | **修复 1.2.1 引入的访问中断并补足安全缺口**，1.2.0 可直接覆盖升级。① `server/server.py` 的 `HOST` 默认值恢复 `0.0.0.0`（`BIND_HOST` 覆盖能力保留），修复 fnOS 桌面 iframe 与浏览器直连 `http://<NAS_IP>:23180` 报「拒绝连接请求」；② 新增 `_INTERNAL_NETS_V4` / `_INTERNAL_NETS_V6` 与 `_is_internal_ip()`（标准库 `ipaddress`），允许 IPv4 回环与私网、链路本地，IPv6 回环 / ULA / 链路本地，`::ffff:x.x.x.x` 归一化后判断，`_guard_write()` 最前面加内网来源检查，非内网写操作 403 并写审计日志，1.2.1 的同源校验、会话 Cookie、令牌双提交与 2 秒频率限制全部保留；③ 启动提示改为 `listening on 0.0.0.0:23180 (tcp)，对局域网开放；写接口已启用内网来源限制与会话鉴权`；④ `manifest.version` 与 `_PKG_VERSION_FALLBACK` 递增为 1.2.2，算法、校验位规则、内置数据、界面与 `vendor` 无变更。本版签名包 size `21119637`、SHA256 `75de220c0dbd9aadf99aae02a248c54fdfdd5f892f40e10d5ef5983015f05dd8`，包结构、签名、`checksums.json` 逐文件校验与鉴权冒烟通过，已在 fnOS 实机 1.2.0 → 1.2.2 覆盖安装验证通过；1.2.0 安装包已归档至 `history/` |
| 1.2.1 | 2026-12-21 | 未发布 | 响应应用中心审核驳回（数据管理接口未校验用户身份、端口对全部 IPv4 接口开放）：新增会话身份、同源校验、`X-ZJS-Token` 与 Cookie 令牌双提交、写操作 2 秒频率限制与审计日志，前端 `postJson()` 自动携带令牌并 401/403 重试；TCP 绑定由 `0.0.0.0` 收紧为 `127.0.0.1`。回环绑定导致 fnOS 页面与浏览器直连拒连，本版未发布，由 1.2.2 替代 |
| 1.2.0 | 2026-12-19 | 历史归档 | 撤销 1.1.9 的界面删减，恢复 1.1.8 界面结构，并把「检查更新」改为比对应用源仓库的 FPK 包版本；算法、校验位规则、接口字段、内置数据与 `vendor` Pillow 304 个文件无变更，1.1.9 可覆盖升级。① 页头「数据更新」按钮（`#btnData`）、页脚「检查更新」链接（`#lnkUpd`）及 `renderSources` / `srcFootActions` / `syncData` / `resetData` / `reloadMeta` / `openSrcDlg` / `plainNotes` / `checkUpdate` 整段脚本与事件绑定，自 1.1.8 提交 `a4752ab` 还原，`www/index.html` 由 49134 字节回升至 58326 字节。② 检查更新改指 FnDepot Releases：`server/idgen.py` 新增 `RELEASE_PAGE`、`RELEASE_API`、`RELEASE_TAG_RE`（识别 `v1.1.9` / `1.1.9` / `zjhsql-v1.1.9`，跳过其它应用 tag），`server/datasync.py` 的 `check_release()` 遍历 Releases 取版本号最大者，`/api/app/latest` 返回 `tag` / `version` / `current` / `kernel` / `pkg_version` / `is_newer` / `page` / `repo`，弹窗按包版本展示并注明升级走应用中心。③ 按钮连点修复：新增 `srcDlgAlive()` 守卫，`syncData()` / `resetData()` 加 `btn.disabled` 入口守卫并在请求后恢复按钮与文案，`checkUpdate()` 加 `_updChecking` 标志，连点只提示不重复请求。④ `manifest.version` 与 `_PKG_VERSION_FALLBACK` 同步为 1.2.0。本版签名包 size `21114150`、SHA256 `bc76be602d252c21f13339fd4c3ddcc79a066cbda0f1b88c30185c73879efabf`，包结构、签名、`checksums.json` 与 `/api/meta`、`/api/app/latest` 运行校验通过，未做实机安装；1.1.9 安装包已归档至 `history/` |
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
| `zjhsql-1.2.6-all.fpk` | 1.2.6 | all | 21132208 | `0e963d4bc8fddacf293a2114bcdedebfbee699c73ae59269b21d8a1d858b5a87` |
| `history/zjhsql-1.2.5-all.fpk` | 1.2.5 | all | 21130693 | `b837b0f4f55d2bf796d3d372f7bd0bb83785b071e167ef15655373a6aad7e893` |
| `history/zjhsql-1.2.3-all.fpk` | 1.2.3 | all | 21122999 | `1a513099a9f0b652b512a13c146d8f7aae46f7f1baffd8f3be22d3c40017db8a` |
| `history/zjhsql-1.2.2-all.fpk` | 1.2.2 | all | 21119637 | `75de220c0dbd9aadf99aae02a248c54fdfdd5f892f40e10d5ef5983015f05dd8` |
| `history/zjhsql-1.2.0-all.fpk` | 1.2.0 | all | 21114150 | `bc76be602d252c21f13339fd4c3ddcc79a066cbda0f1b88c30185c73879efabf` |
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

1.2.5 起桌面入口经飞牛统一网关打开（微应用模式，最低要求 fnOS 1.1.3100），数据更新与恢复权限取自当前飞牛登录账号，普通账号只读；23180 端口仅供局域网直连，默认只读，仅当显式设置 `ZJH_ALLOW_LOCAL_ADMIN=1` 时可用本机管理员口令登录。

1.2.6 起号码生成与证件照这两个只读计算接口按调用方限流（默认 60 次/分钟，超限 `429`），调试探针页不再随包发布。
