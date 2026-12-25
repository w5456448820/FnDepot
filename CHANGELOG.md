# 变更记录

格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)，版本号遵循 SemVer。

本仓库含多个应用，版本条目标题形如 `[<应用标识> <版本>]`；`[1.2.6]` 及更早的条目均属应用 `zjhsql`。

## [HFish 1.0.0] - 2026-12-25

### 新增

- 应用 `HFish`（HFish 蜜罐）首次发布：把微步在线 HFish 威胁情报蜜罐集群管理系统 3.3.6 打包为飞牛 fnOS 应用，双架构合一包——`x86_64` 与 `ARM64` 均为 HFish 3.3.6 官方原版程序，安装时按 `uname -m` 自动部署对应架构。
- Web 管理台走 HTTPS 4433，节点通信使用 4434；桌面入口与浏览器访问均为 HTTPS 4433 直连。
- 以 `root` 运行以满足蜜罐监听 1024 以下端口的需要；运行数据保存在 `/var/apps/HFish/var/hfish` 并软链接到 `/usr/share/hfish`，卸载仅移除软链接，不删除 NAS 其他数据。
- `fnpack.json` 新增 `apps.HFish` 条目（`platform` 为 `all`、`categories` 为 `系统工具`、`run_as` 为 `root`、`service_port` 为 `4433`），版本 `1.0.0` 登记 `packages.all`，`download_url` 指向 GitHub Release 资产 `https://github.com/w5456448820/FnDepot/releases/download/v1.0.0/HFish_1.0.0.fpk`；仓库新增 `HFish/README.md` 与 `HFish/icon.png`。
- README 应用总表新增 HFish 一行；「安装包存放位置」补充大体积例外——单个 FPK 超过 GitHub 100 MB 单文件限制时以 Release 资产发布、`download_url` 用绝对地址、仓库内只留元数据与图标。

### 不接入飞牛统一网关

- 包内不含 `gateway.py`、`gateway_watchdog.sh`；`cmd/main` 移除 `GATEWAY_*` 变量、`find_python` / `start_gateway` / `stop_gateway` / `start_watchdog` / `stop_watchdog` 与 `gateway-ensure` 分支；`cmd/uninstall_callback` 移除网关进程清理与 `app.sock` 处理；`app/ui/config` 移除 `gatewayPrefix` / `gatewaySocket`，恢复 `protocol=https`、`url=/web/`、`port=4433`；`manifest` 移除 `install_dep_apps=python312`，`os_min_version` 由 `1.1.3100` 改为 `0.0.1`；`wizard/install` 移除统一网关与 python312 依赖说明。

### 验证

- 包体：`HFish_1.0.0.fpk` 大小 `246799410` 字节，SHA256 `175edc7ab1ddc6a3ab4fb0adf2764508907fc2b31d4e3f4c220f8c80c109c223`，MD5 `206824384816819ACF3C42EF2B345A96`。
- 结构：顶层 19 个文件（共 23 个 tar 条目），含 `app.tgz`、`cmd/*`（9 个回调脚本）、`config/{privilege, resource}`、`ICON.PNG`、`ICON_256.PNG`、`manifest`、`wizard/install`、`META-INF/{checksums.json, developer.crt, signature.json}`；`manifest.checksum` 为 `8da767944d83547e7b261041610f4cc7`，与包内 `app.tgz`（`247688933` 字节）的 MD5 一致；签名算法 `RSA-SHA256`，`META-INF/developer.crt` 与上传证书字节一致（SHA256 `7634a2937b7b460162d9cc03919f8e5cb357e1b4b4c391ee6c70df3aa4e4a70e`）。
- 内容：`app.tgz` 顶层为 `arm`、`config`、`ui`、`x86`，无 `gateway.py` / `gateway_watchdog.sh`；`ui/config` 为 `https` / `4433` / `/web/` / `allUsers=true`；`manifest` 无 `install_dep_apps`，`os_min_version=0.0.1`。
- 脚本：`cmd/main`、`cmd/uninstall_callback`、`cmd/install_callback`、`cmd/upgrade_callback` 均通过 `bash -n` 语法检查，`cmd/main` 内无 gateway / socket / python 残留引用。
- 未完成：尚未在 fnOS 实机执行安装验证，实机端口占用（22 / 80 / 443 等）与升级、卸载路径以实机结果为准。

## [1.2.6] - 2026-12-23

### 安全加固

- 只读生成接口限流（`POST /api/generate`、`POST /api/photo`）：两者均为纯 CPU 计算接口，此前 TCP 直连端口在局域网内可被脚本连续请求占用算力（实测 30 次请求 0.2 秒完成）。现按调用方做令牌桶限流——请求带可信网关身份时按 `uid` 计数、直连按来源 IP 计数，默认 60 次/分钟、突发额度与速率相同，超限返回 `429` 并带 `Retry-After` 响应头与「请求过于频繁（每分钟最多 N 次），请稍后再试」提示，同时写 `audit: throttle ...` 审计日志；该限流与写操作的 `WRITE_MIN_INTERVAL = 2.0` 秒间隔相互独立、互不影响。阈值可用环境变量 `ZJH_READ_RATE_PER_MIN`、`ZJH_READ_BURST` 覆盖；桶表最多保留 2048 个键，闲置 600 秒自动清理。
- 调试探针页不再随包发布：`src/www/_probe.html` 移至开发目录 `zjhsql/devtools/_probe.html`（不参与打包），`_static()` 增加隐藏资源拦截——请求资源文件名以 `_` 或 `.` 开头时直接 `404`，防止日后再次误将调试文件放入静态目录；`GET /_probe.html` 由 1.2.5 的 `200` 变为 `404`。

### 变更

- `manifest` 的 `version` 递增为 `1.2.6`，`server/idgen.py` 的 `_PKG_VERSION_FALLBACK` 同步为 `1.2.6`；算法内核 `APP_VERSION` 仍为 `3.2.5`，`os_min_version` 保持 `1.1.3100`，生成算法、校验位规则、内置数据、界面与包内 `vendor` Pillow 均无变更，1.2.5 可直接覆盖升级。
- `manifest` 的 `desc` 补充「生成接口（号码生成 / 证件照）只读且按来源限流（默认每分钟 60 次），防止被脚本连续请求占用算力」。
- `previews/` 9 张预览图按 1.2.6 界面重拍（750 × 1624 PNG，63 KB – 117 KB，页头版本 `V1.2.6`），界面本身无变化。

### 验证

- 加固专项 29 项全通过（`temp/test_hardening_126.py`）：默认 60 次额度用尽后下一次 `429` 且响应带 `Retry-After`、按速率回补后恢复 `200`、突发额度可配置（`ZJH_READ_RATE_PER_MIN=3` 时第 4 次即 `429`）、限流期间 `GET /api/health` 不受影响、限流键按调用方隔离、桶表超限清理与审计日志写入均正常；`GET /_probe.html` 直连与带网关前缀访问均 `404`，`src/www` 不含探针页且 `devtools/_probe.html` 保留，打包脚本排除项仍在，静态服务对 `_` / `.` 开头文件返回 `404`。
- 回归：鉴权专项 41 项、网关专项 35 项、界面冒烟 44 项（桌面 1440×900 与移动 390×844 各两组）全通过，1.2.5 的安全基线未被削弱。
- 全面安全测试 127 项 0 失败（`temp/sec_full_126.py`：只读与伪造身份、本机口令登录与会话、网关身份链、前缀与目录穿越、加密与配置审计、审计与口令泄露、响应头与信息暴露、输入健壮性与资源限制、前端与发布包一致性、协议层与写入面）。剩余 6 条提示均为已知设计取舍，不构成发布阻塞：`Server` 头暴露版本指纹、无 `CSP`、无 `X-Frame-Options`（桌面 iframe 嵌入取舍）、未登录可读运行状态接口、首次生成的管理员口令明文写入应用日志、会话 Cookie 未设 `Secure`（HTTPS 由网关终止，建议网关侧补齐）。
- 包体复核：`zjhsql-1.2.6-all.fpk` 大小 `21132208` 字节，SHA256 `0e963d4bc8fddacf293a2114bcdedebfbee699c73ae59269b21d8a1d858b5a87`，`manifest.checksum` 与 `app.tgz` MD5 一致，`META-INF` 16 项 `RSA-SHA256` 签名完整，包内 `www` 仅 `index.html` 与图标、无 `_probe.html`、无 `__pycache__`，`server/server.py`、`server/idgen.py` 与源码逐字节一致。
- 实机验证：通过。用户在 fnOS 实机完成 1.2.6 覆盖安装验证，系统签名校验正常，应用中心页面正常打开，身份权限条显示正确，号码生成、证件照、数据更新与检查更新功能无异常（1.2.5、1.2.4 此前已通过）。

## [1.2.5] - 2026-12-23

### 安全修复

- 数据更新与数据恢复绑定真实登录身份：写操作不再仅凭「来源 + 会话令牌 + 频率」判定，`_guard_write()` 先取当前请求的真实身份 `_trim_identity()`，无可信登录身份时立即 `401` 拒绝（提示「数据更新与恢复仅限飞牛管理员账号，请以飞牛管理员账号登录后从桌面打开本应用」），随后才依次校验来源、同源（CSRF）、会话有效性、`X-ZJS-Token` 双提交、身份角色与写频率；身份为飞牛普通账号时返回 `403`（权限不足）。所有放行与拒绝均写 `audit: allow/deny write ...` 审计日志，日志内含身份、uid 与判定原因。
- 唯一可信身份来源为飞牛统一登录态：仅当连接来自飞牛统一网关的 Unix 域套接字（`socket.AF_UNIX`）时采信 `X-Trim-Userid` / `X-Trim-Username` / `X-Trim-Isadmin`，权限由飞牛账号角色决定；TCP 直连即使伪造上述请求头也视为未登录（`401`），无 `AF_UNIX` 的平台自动按直连处理。
- 未登录访问不再获得会话与写令牌：`/api/session` 仅对已通过飞牛登录态校验（或显式启用的本机管理员登录）的请求建立或续期会话、下发 HttpOnly `zjs_sid` Cookie 与写令牌；匿名访问返回 `token=""`、`ttl=0`、`auth.signed_in=false`、`auth.write_allowed=false`、`auth.mode="anonymous"`，且不写 `Set-Cookie`。网关登录态消失、切换用户或身份与当前会话 uid 不一致时，旧会话立即作废，不再续用。
- 直连端口默认只读：本机管理员口令登录改为默认关闭，仅当显式设置环境变量 `ZJH_ALLOW_LOCAL_ADMIN=1` 时启用（未启用时 `POST /api/auth/login` 返回 `403` 并提示从飞牛桌面打开应用）；`GET /api/health` 与 `GET /api/auth/status` 返回 `local_admin_enabled` 供界面区分部署形态。启用后仍要求口令登录成功且为管理员身份，`hmac.compare_digest` 比对、连续失败 5 次锁定 60 秒。
- 前端身份权限条与前置拦截：数据来源弹层新增 `#srcAuth`，按 `gateway` / `signed_in` / `local_admin_enabled` 展示「管理员 / 普通用户」、当前身份与身份来源（「飞牛账号登录（统一网关）」「本机管理员口令登录」「未登录」「直连端口 · 默认只读」）；直连且未启用本机口令登录时提示「请登录飞牛后从飞牛桌面打开本应用，由飞牛账号身份授权」且不显示口令框；`syncData()` / `resetData()` 在发请求前校验 `write_allowed`，权限不足直接提示「权限不足：数据更新与恢复仅限飞牛管理员账号」而不发出请求，服务端仍独立校验。

### 修复

- 补齐 `GET /api/auth/status` 的 GET 路由（`do_GET` 中缺失，联调时身份条首次刷新返回 404，身份条误显示为未登录），已接入 `_api_auth_status()`，实测返回 200。

### 变更

- 移动端身份条排布：`@media (max-width:819px)` 下 `#srcAuth`（`.dsrc-auth`）改为紧凑流式，标签与身份占一行、说明文字单独成行，消除窄屏文字挤压与遮挡。
- `manifest` 的 `desc` 改为说明「数据更新与还原仅限飞牛管理员账号、身份来自飞牛统一登录态、未登录不建立会话、直连端口默认只读」；`version` 递增为 `1.2.5`，`server/idgen.py` 的 `_PKG_VERSION_FALLBACK` 同步为 `1.2.5`；生成算法、校验位规则、内置数据、接口只读字段与包内 `vendor` Pillow 均无变更，1.2.3 可直接覆盖升级。
- `previews/` 9 张预览图按 1.2.5 界面全部重拍（750 × 1624 PNG，63 KB – 117 KB）：`preview_7_update.png` 含新增的身份权限条（未登录 · 直连端口默认只读 · 恢复按钮置灰），`preview_9_checkupdate.png` 为检查更新结果弹窗；`fnpack.json` 的 `preview_urls` 路径不变。
- 接入飞牛统一网关（微应用）：`src/ui/config` 在 `.url.zjhsql.url` 内新增 `gatewayPrefix = "/app/zjhsql"`、`gatewaySocket = "app.sock"`、`url = "/app/zjhsql"`、`allUsers = true`（字段位于 `.url` 条目内，fnpack 1.3.4 校验通过；顶层放裸字段会导致 `cannot unmarshal string into map[string]trimpack.UiApp` 打包失败）。`src/cmd/main` 导出 `GATEWAY_PREFIX="${TRIM_GATEWAY_PREFIX:-/app/zjhsql}"`、`SOCKET_PATH="${TRIM_APPDEST}/app.sock"`，启动后 `cd` 到 `${TRIM_APPDEST}` 并监听 `app.sock`（权限 0666），TCP 端口 23180 继续保留供局域网直连。
- 网关前缀路径处理：`server/server.py` 新增 `_raw_path()` / `_raw_query()` / `_ensure_trailing_slash()`，访问 `/app/zjhsql`（缺尾斜杠）时 `301` 跳转到 `/app/zjhsql/` 并保留查询串，避免页面内相对资源路径错位；`_strip_prefix()` 收紧为仅 `path == PREFIX` 或以 `PREFIX + "/"` 开头才剥离，`/app/zjhsqlxxx` 之类的相似路径不再被误剥（返回 404），百分号编码路径（如 `/%61pi/health`）仍可正确剥离。
- 前端 API 基路径：`server/server.py` 新增 `_inject_base()`，返回 HTML 时向 `<head>` 注入 `window.ZJS_BASE`（网关为 `/app/zjhsql/`，直连为 `/`）；`www/index.html` 的 `apiPath()` 优先使用该注入值，无注入时回退 `location.pathname` 目录，修复经网关入口（页面地址 `/app/zjhsql`）时请求错发到 `/app/api/...` 的问题。
- 网关来源的 CSRF 判定：网关会把外部域名改写为内部 `Host`，`Origin` 主机名常与 `Host` 不一致，同源严格比对会误拦管理员写操作。现改为——请求带可信网关身份时不再硬性比对 `Origin` 主机（身份由网关注入且不可伪造，跨站伪造改由 `X-ZJS-Token` 自定义头 + CORS 预检兜底：本服务不返回 `Access-Control-Allow-*`，跨站携带自定义头会在预检阶段被浏览器拦下），并写 `audit: gateway origin ... 与 Host 不一致，改用令牌校验` 审计；直连模式（含本机管理员口令登录）仍保留严格同源校验，跨站写操作继续 `403`。
- `src/manifest` 的 `desc` 补充「桌面入口经飞牛统一网关（最低要求 fnOS 1.1.3100），端口 23180 仅供局域网直连且默认只读」。

### 验证

- 后端鉴权专项 41 项全通过（`temp/test_auth_125.py`，默认部署与本机口令兼容模式两组真实 HTTP 服务 + 网关注入身份逻辑单测）：默认部署下 `/api/session` 返回空令牌、无 `Set-Cookie`、`signed_in=false`、`write_allowed=false`、`mode=anonymous`；未登录调用 `/api/update/sync`、`/api/data/reset` 均 `401`；TCP 直连伪造 `X-Trim-*` 头仍 `401`；未启用本机口令登录时 `/api/auth/login` 返回 `403`；`/api/health` 返回 `local_admin_enabled=false`、`pkg_version=1.2.5`；只读生成接口与界面不受影响；显式启用 `ZJH_ALLOW_LOCAL_ADMIN=1` 后，未登录仍不可写，错误口令 `403`、正确口令登录后可写且下发 `zjs_sid`，2 秒内二次写 `429`，退出后 `401`；网关身份侧验证管理员 `write_allowed=true`、普通用户 `false`、普通用户无会话 `401`、普通用户持会话写 `403`、跨用户复用会话 `401`、网关身份消失后旧会话作废。
- 界面冒烟 44 项全通过（`temp/smoke_auth_ui125.py`，Playwright，桌面 1440×900 与移动 390×844 各跑默认只读、本机口令两组）：默认部署身份条显示「普通用户 / 未登录用户 / 直连端口 · 默认只读 / 请登录飞牛后从飞牛桌面打开本应用」，无口令框与登录按钮，点「立即联网更新」「恢复内置数据」均被前端拦截且服务端日志无写请求；本机口令模式下未登录仍不可写、错误口令提示「管理员口令不正确」、登录后变管理员并隐藏口令框、可执行数据恢复（服务端 200）、退出后恢复普通用户；两组均 `overflow=0`、无 JS 报错。
- 网关接入专项 35 项全通过（`temp/test_gateway_125.py`）：带前缀服务（`GATEWAY_PREFIX=/app/zjhsql`）下 `/api/health`、`/api/districts`、`/api/session`、静态资源与 `/api/health` 直连兼容均 200；页面注入 `window.ZJS_BASE="/app/zjhsql/";` 且结构完整；`/app/zjhsql` 返回 `301 → /app/zjhsql/`、带查询串时保留 `?x=1`；相似前缀 `/app/zjhsqlx/api/health` 为 404；编码路径 `/%61pi/health` 为 200；静态目录穿越 `/../server/server.py` 为 404；前缀下未登录写操作 `401`。直连服务下 `window.ZJS_BASE="/"`、根路径无 `301`。配置项校验：`ui/config` 四个网关字段齐全、顶层无裸字符串（fnpack 1.3.4 兼容）、`manifest` 版本 1.2.5 且说明含网关入口、前端无写死绝对 API 路径。网关身份 + `Origin` 主机名不一致时管理员可写（靠令牌）、普通用户 `403`、直连伪造网关身份 `401`、直连管理员跨站写 `403`。

- fnOS 实机安装验证：通过。1.2.4 与 1.2.5 签名包均已在 fnOS 实机完成覆盖安装验证，系统签名校验正常，应用中心页面正常打开，身份权限条显示与数据更新 / 恢复的权限判定符合预期，号码生成、证件照、数据更新与检查更新等功能无异常。（1.2.4 因 `os_min_version` 声明不合规未上架，由本版取代。）

### 审核整改

- 提高最低系统版本声明：`manifest.os_min_version` 由 `0.0.1` 提升为 `1.1.3100`（统一网关最低系统版本要求），`manifest.desc` 标注「桌面入口经飞牛统一网关（最低要求 fnOS 1.1.3100）」；功能与界面无变更。此前 `desc` 仅写「需 fnOS ≥ 1.2.0401」而 manifest 仍为 `0.0.1`，本次改为如实声明；`version` 递增为 `1.2.5`，`server/idgen.py` 的 `_PKG_VERSION_FALLBACK` 同步为 `1.2.5`。

## [1.2.3] - 2026-12-21

### 新增

- 网页界面支持手机 / 窄屏访问：`www/index.html` 新增 `MOBILE_MAX = 819` 断点与 `isMobileView()`，视口宽度 ≤ 819px 时切换为单列流式布局（`@media (max-width:819px)`，560px 以下再次收窄内边距与字号），取消舞台 `transform` 缩放、按文档流纵向排列卡片，页面不再需要横向拖动；≥ 820px 仍为原 1308×706 桌面舞台等比缩放，桌面端坐标零变化。
- 移动端字段重排与下拉定位：新增 `buildFieldRows()` / `groupUnitPairs()` 按当前视口重建字段行与单位配对，`placePopMobile()` 在流式布局下按输入框实际矩形定位候选面板，面板始终落在视口内、上下空间不足时自动翻向；断点跨越时由 `_lastMobile` 判断重建，避免残留桌面坐标。
- 触屏尺寸适配：输入框、输出框、按钮与下拉统一 42px 高，按钮最小宽 92px，滑块触摸区 32px。

### 修复

- 统一按钮冷却，修复移动端触摸连点重复请求：新增 `inCool()` / `cool()` 冷却表与 `photoBusy()` 证件照忙态，生成、证件照、数据更新、恢复内置数据、检查更新共用同一套守卫，实测真实 tap 与 DOM 连点 5 次均只发 1 次请求，结束后按钮文案与禁用态正常恢复。
- 修复联网更新运行中「恢复内置数据」的竞态：`server/server.py` 的 `/api/data/reset` 在 `datasync.status()` 显示更新进行中时直接返回「正在联网更新，请更新完成后再恢复内置数据」，不再并发删除数据文件。
- `build/build_fpk.py` 的 `EXCLUDE_FILES` 增加 `_probe.html`，早期调试探测页不再打进安装包。

### 变更

- `manifest` 的 `version` 递增为 `1.2.3`，`server/idgen.py` 的 `_PKG_VERSION_FALLBACK` 同步为 `1.2.3`；生成算法、校验位规则、内置数据、接口字段与包内 `vendor` Pillow 均无变更，1.2.2 可直接覆盖升级。
- 预览图重做为手机竖屏规格：`previews/` 下 9 张 PNG 由 1920×1080 改为 **750 × 1624 px**（JPG / PNG 允许，实际交付 PNG），单张 63 KB – 104 KB，均远小于 5 MB 上限；画面取自 1.2.3 包内服务的 750×1624 移动视口（`device_scale_factor=1`、`is_mobile`），`fnpack.json` 的 `preview_urls` 路径不变。

### 验证

- 编译校验：`python -m py_compile zjhsql/src/server/server.py` 通过；包由 fnpack 1.3.4 官方签名，`size` `21122999` Bytes、SHA256 `1a513099a9f0b652b512a13c146d8f7aae46f7f1baffd8f3be22d3c40017db8a`，`manifest` 内 `checksum` `f4b63a1367a9f6a66d19fba480461d2e` 与 `app.tgz` MD5 一致；`META-INF` 16 项 `checksums.json` 逐文件复核通过，`signature.json` 为 `RSA-SHA256`、证书指纹匹配。
- 桌面端回归（1440×900、1308×706、1280×800、1024×768）：页面异常 0、无 4xx/5xx 资源；六类号码生成格式校验错误 0；六个生成按钮各连点 5 次均只发 1 次请求；证件照彩色 / 黑白各 1 次请求、下载文件名正确；省 → 市 → 区县联动 31 省 / 342 市 / 2847 区县；下拉候选、数据来源、检查更新、关于、问题反馈、一键重置全部正常；1308×706 桌面绝对坐标无变化。
- 移动端回归（360×640、390×844、430×932、768×1024、320×568、844×390 横屏）：横向溢出 0、页面异常 0；六类生成与证件照均通过；真实触摸 tap 与 DOM 连点 5 次均只发 1 次请求；下拉面板落在视口内、证件照与数据来源弹窗可正常开合。
- 断点验证：819×1180 走移动流式（`transform: none`）、820×1180 与 1024×768 走桌面缩放（`scale(0.626911)` / `scale(0.783)`），溢出均为 0。
- 接口冒烟：`/api/health`、`/api/meta` 返回 `pkg_version=1.2.3`、`version=3.2.5`、`photo=true`、`net_update=true`；`/api/generate` 六类各 40 次格式错误 0；写接口无 Origin 403、同源无令牌 401、错误令牌 401、令牌 + Cookie 双提交 200、2 秒内二次写 429，审计日志齐全；四类数据联网更新失败 0；未设 `BIND_HOST` 时仍监听 `0.0.0.0`，内网 IP 直连 200。
- 实机安装验证：通过。用户在 fnOS 实机完成 1.2.3 覆盖安装验证，签名校验正常，应用中心页面正常打开，功能无异常。

## [1.2.2] - 2026-12-21

### 修复

- 修复 1.2.1 引入的访问中断：1.2.1 将 TCP 绑定收紧为回环地址 `127.0.0.1:PORT`，导致 fnOS 桌面 iframe（`ui/config` 声明 `port` 23180）与浏览器直连 `http://<NAS_IP>:23180` 均不可达，页面报「拒绝连接请求」。1.2.2 将 `server/server.py` 的 `HOST` 默认值恢复为 `0.0.0.0`（`BIND_HOST` 环境变量覆盖能力保留），TCP 模式下页面重新对局域网开放。
- 补足监听收紧带来的安全缺口：新增写接口内网来源白名单 `_is_internal_ip()`（标准库 `ipaddress`，无第三方依赖），允许 IPv4 回环 `127.0.0.0/8`、私有网段 `10.0.0.0/8` / `172.16.0.0/12` / `192.168.0.0/16`、IPv4 链路本地 `169.254.0.0/16`，以及 IPv6 回环 `::1/128`、唯一本地地址 `fc00::/7`、链路本地 `fe80::/10`；`::ffff:x.x.x.x` 形式的 IPv4-mapped IPv6 先归一化为 IPv4 再判断。`_guard_write()` 校验链最前面增加该检查，来源非内网时返回 403 并写 `audit: deny write ...` 审计日志；原有的同源校验、会话 Cookie 与 `X-ZJS-Token` 令牌双提交校验、写操作 2 秒最小间隔限制顺序不变、全部保留，安全能力相对 1.2.1 不回退。
- 启动提示同步调整：非回环监听时由 1.2.1 的「越界告警」改为正常启动提示，输出 `listening on HOST:PORT (tcp)，对局域网开放；写接口已启用内网来源限制与会话鉴权`。文件头与 `HOST` 附近注释同步更新。只读接口（`/api/health`、`/api/districts`、`/api/meta`、`/api/session`、`/api/generate` 等）行为不变。
- `manifest` 的 `version` 递增为 `1.2.2`，`server/idgen.py` 的 `_PKG_VERSION_FALLBACK` 同步为 `1.2.2`；生成算法、校验位规则、内置数据、界面与 `fnpack.json` 下载地址均无变更，1.2.1 可直接覆盖升级。

### 验证

- 编译校验：`python -m py_compile zjhsql/src/server/server.py` 通过；未签名构建产物 SHA256 `c00742bb…698bc`，经 fnpack 1.3.4 官方签名，签名包 size `21119637` Bytes、SHA256 `75de220c0dbd9aadf99aae02a248c54fdfdd5f892f40e10d5ef5983015f05dd8`。
- 签名包校验：`META-INF/signature.json` 为 `algorithm=RSA-SHA256`，`certificate_sha256` `d7c214f2e6e0b5ce3a2f1973534ed347388291f7ce2fdda01002dd424ec108d9` 与本机开发者证书一致；`META-INF/checksums.json` 逐文件 SHA256 复核 16 项全部匹配。
- 本地运行验证（局域网 IP 直连）：`/api/health`、`/api/meta` 均返回 `pkg_version=1.2.2`，页面经 `http://<NAS_IP>:23180` 可正常访问，1.2.1 的回环绑定导致的「拒绝连接」已消失；`/api/session` 返回 200；无 `Origin` 的写请求返回 403，同源但缺 `X-ZJS-Token` 的写请求返回 401/403，内网来源白名单与会话鉴权同时生效。
- 实机安装验证：通过。用户在 fnOS 实机上覆盖安装本版签名包（1.2.0 → 1.2.2），系统签名校验正常，应用中心页面正常打开，数据更新与恢复入口可用，功能无异常。

## [1.2.1] - 2026-12-21

### 安全修复

- 应用中心审核驳回项（数据管理接口未校验用户身份、端口对全部 IPv4 接口开放）已修复，均为后端行为变更，界面与功能路径不变。
- 新增会话身份机制：`GET /api/session` 下发 HttpOnly + SameSite=Lax 的 `zjs_sid` Cookie（30 分钟滑动过期），响应体返回与该会话绑定的写操作令牌；会话表由 `SESSIONS` / `SESSIONS_LOCK` 在进程内维护，`_sweep_sessions()` 定时清理过期条目。
- 数据管理写接口 `/api/update`、`/api/update/sync`、`/api/data/reset` 统一加 `_guard_write()` 权限检查，依次校验：来源同源（`Origin` / `Referer` 主机须与 `Host` / `X-Forwarded-Host` 一致）→ 会话有效 → `X-ZJS-Token` 与 Cookie 会话令牌双提交且 `hmac.compare_digest` 匹配 → 写操作最小间隔 2 秒（超频返回 429）。校验失败返回 401/403 并写 `audit: deny write ...` 审计日志，合法请求写 `audit: allow write ...`；只读接口与生成类接口不受影响。
- TCP 监听收紧：由 `0.0.0.0:PORT` 改为回环地址 `127.0.0.1:PORT`，端口不再对局域网 / 公网开放；如需外部访问可用环境变量 `BIND_HOST` 显式覆盖，启动时会打印越界告警。飞牛统一网关场景仍走 Unix socket，行为不变。
- 前端 `postJson()` 改为先取会话令牌再携带 `X-ZJS-Token` 提交，`fetch` 统一带 `credentials: "same-origin"`；收到 401/403 时自动重建会话并重试一次，页面刷新后无需手动干预。
- 请求体上限 `MAX_BODY` 统一为模块级常量，避免与鉴权常量重复定义。
- `manifest` 的 `version` 递增为 `1.2.1`，`server/idgen.py` 的 `_PKG_VERSION_FALLBACK` 同步为 `1.2.1`；生成算法、校验位规则、内置数据、`vendor` Pillow 副本与 `fnpack.json` 的下载地址均无变更，1.2.0 可直接覆盖升级。

## [1.2.0] - 2026-12-19

### 变更

- 撤销 1.1.9 的界面删减，恢复 1.1.8 的界面结构：页头「数据更新」按钮（`#btnData`）、页脚「检查更新」链接（`#lnkUpd`），以及 `renderSources` / `srcFootActions` / `syncData` / `resetData` / `reloadMeta` / `openSrcDlg` / `plainNotes` / `checkUpdate` 整段脚本与事件绑定，均从 1.1.8 提交 `a4752ab` 的 `zjhsql/src/www/index.html` 还原；`www/index.html` 由 49134 字节回到 58326 字节。1.1.9 的问题反馈地址修复（`FEEDBACK_URL = REPO_URL + "/issues/new"`、`/api/meta` 下发 `feedback_url`）保留不动。
- 检查更新改按应用源仓库发布包版本比对：`server/idgen.py` 增加 `RELEASE_PAGE = REPO_URL + "/releases/latest"`、`RELEASE_API = "https://api.github.com/repos/w5456448820/FnDepot/releases?per_page=30"` 与 `RELEASE_TAG_RE`（识别 `v1.1.9` / `1.1.9` / `zjhsql-v1.1.9` 形式，跳过其它应用 tag）；`server/datasync.py` 的 `check_release()` 遍历 FnDepot Releases、跳过 draft 与非本应用 tag，取版本号最大的 Release，返回 `tag` / `version` / `current` / `kernel` / `pkg_version` / `is_newer` / `page` / `repo`；前端弹窗显示「当前版本 V1.2.0（算法内核 3.2.5）」并注明升级走应用中心的 FPK 应用包，本页只比对包版本。
- 数据更新与检查更新按钮连点稳定性修复：新增 `srcDlgAlive()` 守卫（仅弹层 `#dlg` 含 `dlg-src` 且遮罩打开时才刷新来源正文）；`syncData()` / `resetData()` 入口增加 `if (btn.disabled) return;`，请求结束后恢复按钮可用与原文案；`checkUpdate()` 增加 `_updChecking` 标志，检查中重复点击只提示不重复发请求。
- `manifest` 的 `version` 递增为 `1.2.0`，`server/idgen.py` 的 `_PKG_VERSION_FALLBACK` 同步为 `1.2.0`；生成算法、校验位规则、接口字段、内置数据与 `vendor` Pillow 副本（304 个文件、x86_64 + aarch64 双架构）均无变更，1.1.9 可覆盖升级。
- 1.1.9 安装包归档至 `zjhsql/history/zjhsql-1.1.9-all.fpk`，`fnpack.json` 中 1.1.9 的 `download_url` 同步改指 history 路径。
- 预览图整体换新：`zjhsql/previews/` 内原 5 张旧图（`preview_1_page` / `preview_2_dropdown` / `preview_3_generate` / `preview_4_photo` / `preview_5_update`）全部删除，替换为 9 张 1920×1080 实拍图——`preview_1_page`（首页）、`preview_2_dropdown`（下拉候选面板）、`preview_3_generate`（生成结果）、`preview_4_biz`（企业类三号）、`preview_5_phone_bank`（手机号与银行卡号）、`preview_6_photo`（证件照）、`preview_7_update`（数据来源与联网更新）、`preview_8_about`（关于弹窗）、`preview_9_checkupdate`（检查更新弹窗）；`fnpack.json` 的 `preview_urls` 同步为九项，根 `README.md` 目录结构树同步更新。仅仓库展示素材变更，安装包、`releases` 登记与哈希均未变动。

### 验证

- 构建：干净构建目录按官方标准布局组装（`manifest`、`ICON.PNG`、`ICON_256.PNG` 与 `cmd` / `config` / `wizard` 在包根，`server` / `ui` / `www` 归入 `app/`，排除 `__pycache__` 与 `*.pyc`），官方 `fnpack` 1.3.4 执行 `fnpack build` 输出 `Packing successfully.`，并以本机开发者证书签名（CN `fnOS Development: dev_aecd7fd6fb`）。
- 签名包：size `21114150` Bytes、SHA256 `bc76be602d252c21f13339fd4c3ddcc79a066cbda0f1b88c30185c73879efabf`；外层 23 个条目，与 1.1.9 结构一致；`META-INF/checksums.json` 逐文件 SHA256 复核 16 项全部匹配；`manifest` 的 `checksum` `dfeaacb3988a3b7609c935335bd6fd5d` 与包内 `app.tgz` MD5 一致；`signature.json` 为 `version=1` / `algorithm=RSA-SHA256`，`certificate_sha256` `d7c214f2e6e0b5ce3a2f1973534ed347388291f7ce2fdda01002dd424ec108d9` 与包内 `developer.crt` 的 DER 指纹、本机开发者证书一致；私钥未入包。
- 包内文件：`app.tgz` size `21208993`、343 个条目（`vendor` 311 个），无 `.pyc` / `__pycache__`；`www/index.html` 58326 字节，含 `btnData` / `lnkUpd` / `renderSources` / `checkUpdate` / `srcDlgAlive` / `_updChecking`；`server/idgen.py` 含 `_PKG_VERSION_FALLBACK = "1.2.0"` 与 FnDepot `RELEASE_API`；`server/datasync.py` 含 `check_release`。
- 本地运行验证：启动 `server/server.py` 后 `/api/meta` 返回 `pkg_version=1.2.0`、`version_tag=V3.2.5`、`repo_url` 与 `feedback_url` 均指向 FnDepot；首页 58326 字节，`btnData` / `lnkUpd` 等入口齐全；`/api/app/latest` 实测返回 `tag=v1.1.9`、`version=1.1.9`、`current=1.2.0`、`kernel=3.2.5`、`pkg_version=1.2.0`、`is_newer=false`、`page=https://github.com/w5456448820/FnDepot/releases/tag/v1.1.9`；服务正常退出、端口 23180 已释放。
- 实机安装验证：通过。用户在 fnOS 实机上安装本版签名包并实际使用，系统签名校验与界面、功能均正常。

## [1.1.9] - 2026-12-18

### 变更

- 移除界面的联网数据更新入口（用户反馈要求）：删除页头「数据更新」按钮（`#btnData`）与页脚「检查更新」链接（`#lnkUpd`），以及配套的 `renderSources` / `srcFootActions` / `syncData` / `resetData` / `reloadMeta` / `openSrcDlg` / `plainNotes` / `checkUpdate` 整段脚本与两个按钮的事件绑定，`www/index.html` 由 54489 字节降至 49134 字节。界面不再提供数据联网更新与检查更新操作；后端 `/api/app/latest`、`/api/update/status` 路由与 `server/datasync.py` 未删除（接口仍可直连，属遗留待清理项）。
- 问题反馈改指应用源仓库：`server/idgen.py` 的 `FEEDBACK_URL` 由上游 `id-number-generator` 改为 `REPO_URL + "/issues/new"`（即 `https://github.com/w5456448820/FnDepot/issues/new`），`meta_payload()` 增加返回 `feedback_url`；前端 `FEEDBACK_URL` 默认值与 `boot()` 取值同步（优先取 `META.feedback_url`，缺失时由 `META.repo_url` 派生），页脚「问题反馈」复制内容与展示一致。
- `manifest` 的 `version` 递增为 `1.1.9`，`server/idgen.py` 的 `_PKG_VERSION_FALLBACK` 同步为 `1.1.9`；生成算法、校验位规则、接口字段、内置数据与 `vendor` Pillow 副本（304 个文件、x86_64 + aarch64 双架构）均无变更，1.1.8 可覆盖升级。
- 1.1.8 安装包归档至 `zjhsql/history/zjhsql-1.1.8-all.fpk`，`fnpack.json` 中 1.1.8 的 `download_url` 同步改指 history 路径。

### 验证

- 构建：干净构建目录按官方标准布局组装（`manifest`、`ICON.PNG`、`ICON_256.PNG` 与 `cmd` / `config` / `wizard` 在包根，`server` / `ui` / `www` 归入 `app/`，排除 `__pycache__` 与 `*.pyc`），官方 `fnpack` 1.3.4 执行 `fnpack build` 输出 `Packing successfully.`，并以本机开发者证书签名。
- 签名包：size `21111912` Bytes、SHA256 `51df1b0b6bc708d915909df4a5e03a42c3daaa0a9834d32d4736ab6fe4fc7dae`；外层 23 个条目，与 1.1.8 结构一致；`META-INF/checksums.json` 逐文件 SHA256 复核全部匹配；`manifest` 的 `checksum` `0db53fd9e2937128c1468ec087ec7288` 与包内 `app.tgz` MD5 一致；`signature.json` 为 `version=1` / `algorithm=RSA-SHA256`，`certificate_sha256` `d7c214f2e6e0b5ce3a2f1973534ed347388291f7ce2fdda01002dd424ec108d9` 与包内 `developer.crt` 的 DER 指纹、本机开发者证书一致；私钥未入包。
- 包内文件：`app.tgz` size `21206317`、343 个条目（`vendor` 311 个），无 `.pyc` / `__pycache__`；`www/index.html` 不含 `btnData` / `lnkUpd`，`FEEDBACK_URL` 为 `REPO_URL + "/issues/new"`；`server/idgen.py` 含 `_PKG_VERSION_FALLBACK = "1.1.9"`。
- 本地运行验证：启动 `server/server.py` 后 `/api/meta` 返回 `pkg_version=1.1.9`、`version_tag=V3.2.5`、`repo_url` 与 `feedback_url` 均指向 FnDepot，首页 49134 字节且无 `btnData` / `lnkUpd`；服务正常退出、端口 23180 已释放。
- 未做实机安装验证（本次仅本地构建与静态/运行校验），实机结果待补。

## [1.1.8] - 2026-12-18

### 变更

- 主界面版本号改为显示 FPK 包版本：页头（`#hdrVer`）与「关于」弹窗改用 `/api/meta` 的 `pkg_version`，显示 `V1.1.8`（静态占位由 `V3.2.5` 改为 `V-`）；检查更新弹窗的「当前版本」同步改为包版本，原算法版本改标为「算法内核」。
- 服务端 `server/idgen.py` 的 `PKG_VERSION` 改为运行时读取同包 `manifest` 的 `version`（依次尝试 `../manifest`、`../../manifest`、`../../../manifest`、`manifest`，要求 `appname=zjhsql`），读不到时回退 `_PKG_VERSION_FALLBACK`（本版 `1.1.8`），此后随包发布无需再改代码；`manifest` 的 `version` 同步递增为 `1.1.8`。
- 「关于」弹窗四个字段改为行式分散对齐（`www/index.html` 新增 `.abr` 行布局与 `.abr .k` 定宽两端对齐样式）：软件、算法内核、项目仓库、数据四行的标签宽度统一、冒号与取值列对齐，替代原 `<br>` 拼接。
- 应用内「项目仓库」链接由上游源码仓库改为应用源仓库 `https://github.com/w5456448820/FnDepot`：页脚文案、`var REPO_URL`、`showAbout()` 内链接与「复制仓库链接」按钮同步；`server/idgen.py` 新增 `UPSTREAM_REPO_URL`（`id-number-generator`），检查更新（`RELEASE_PAGE` / `RELEASE_API`）与问题反馈（`FEEDBACK_URL`）仍指向上游仓库，`REPO_URL` 与 `/api/meta` 的 `repo_url` 返回 FnDepot。
- 生成算法、校验位规则、接口字段、内置数据与 `vendor` Pillow 副本（304 个文件、x86_64 + aarch64 双架构）均无变更，1.1.7 可覆盖升级。
- 1.1.7 安装包归档至 `zjhsql/history/zjhsql-1.1.7-all.fpk`，`fnpack.json` 中 1.1.7 的 `download_url` 同步改指 history 路径。

### 验证

- 构建：源码按官方标准布局组装（`manifest`、`ICON.PNG`、`ICON_256.PNG`、`README.md`、`VENDOR.md` 与 `cmd` / `config` / `wizard` 在包根，`server` / `ui` / `www` 归入 `app/`，排除 `__pycache__` 与 `*.pyc`），`fnpack build` 输出 `Packing successfully.`。
- 签名包：size `21112852` Bytes、SHA256 `3b7d003d0afcd6fb7e8f2145e778cf26908f458ad912ac01986e01703ed88476`；外层 23 个条目与 1.1.7 结构一致；`META-INF/checksums.json` 列出 16 个文件，逐一 SHA256 复核全部匹配；`manifest` 的 `checksum` `47c0114ceb7ab594e4d8321f0af0473e` 与包内 `app.tgz` MD5 一致；`signature.json` 为 `version=1` / `algorithm=RSA-SHA256`，`certificate_sha256` `d7c214f2e6e0b5ce3a2f1973534ed347388291f7ce2fdda01002dd424ec108d9` 与包内 `developer.crt`、本机开发者证书 DER 指纹一致；私钥未入包。
- 包内文件：`app.tgz` size `21207524`、343 个条目（`vendor` 311 个），无 `.pyc` / `__pycache__`；`www/index.html` 含 `https://github.com/w5456448820/FnDepot`、`.abr` 样式与 `UPSTREAM_URL`，`server/idgen.py` 含 `_PKG_VERSION_FALLBACK = "1.1.8"`、`UPSTREAM_REPO_URL`。
- 本地运行验证：启动 `server/server.py` 后 `/api/meta` 返回 `pkg_version=1.1.8`、`version_tag=V3.2.5`、`repo_url=https://github.com/w5456448820/FnDepot`，服务正常退出、端口 23180 已释放。
- 未做实机安装验证（本次仅本地构建与静态/运行校验），实机结果待补。

## [1.1.7] - 2026-12-18

### 变更

- 发布包改用飞牛官方 `fnpack` 1.3.4 组装并以开发者证书签名：包内新增 `META-INF/`（`developer.crt`、`signature.json`、`checksums.json`），`signature.json` 为 `version=1` / `algorithm=RSA-SHA256`，`certificate_sha256` 为 `d7c214f2e6e0b5ce3a2f1973534ed347388291f7ce2fdda01002dd424ec108d9`，与导入的开发者证书 SHA256 指纹一致；1.0.0 起的既往包均为未签名包，本版起由系统校验签名。
- 打包按官方标准源码布局组装：`manifest`、`ICON.PNG`、`ICON_256.PNG`、`cmd`、`config`、`wizard` 位于包根，运行文件归入 `app/`（`app.tgz` 内仍为 `config` / `server` / `ui` / `www`，与 1.1.6 相同）。仓库内 `zjhsql/src` 的源码目录结构未变动。
- 生成算法、校验位规则、接口、内置数据与 `vendor` Pillow 副本（304 个文件、x86_64 + aarch64 双架构）均无变更，1.1.6 可覆盖升级。
- 1.1.6 安装包归档至 `zjhsql/history/zjhsql-1.1.6-all.fpk`，`fnpack.json` 中 1.1.6 的 `download_url` 同步改指 history 路径。

### 验证

- 免签结构验证：`fnpack build --nosign` 成功，包内 `app.tgz` 顶层为 `config` / `server` / `ui` / `www`，343 个条目，`vendor` 条目 311 个，cp311 / cp312 完整，未误打入 `build/`、`README.md`、`VENDOR.md`、`.gitignore`、`.gitattributes`。
- 签名包：size `21111541` Bytes、SHA256 `15a9411b5d2723ce8341e8b75ffb43cd9a6c38a8a067619907c373efd3d3059e`；`META-INF/checksums.json` 列出 16 个文件，逐一 SHA256 复核全部匹配；`manifest` 的 `checksum` `116df52793329abf6b88cd35801db11f` 与包内 `app.tgz` MD5 一致；私钥未入包。
- `fnpack cert status` 显示 `Developer certificate is ready.`；证书有效期 2026-12-18 至 2027-12-18。
- 实机验证：1.1.7 签名包在 fnOS 实机（ARM、X86）安装并启动成功，系统签名校验与包完整性校验通过，Web 界面正常渲染；六类号码（scc / biz / org / id / phone / bank）生成、证件照彩色与黑白输出、四类数据状态与联网更新接口均正常，与 1.1.6 行为一致；1.1.6 可直接覆盖升级。
- 文档复核：根 `README.md`、`zjhsql/README.md`、`zjhsql/src/README.md` 与 `fnpack.json` 的版本号、包路径、签名口径、校验值、测试状态与目录结构统一为 1.1.7；修正根 README 目录结构中缺失的 1.1.6 归档条目与 `zjhsql/src/README.md` 中滞后的当前版本链接；移除 `zjhsql/README.md` 末尾遗留的 AI 生成提示行。
- 应用源地址统一为 `https://github.com/w5456448820/FnDepot`：根 `README.md` 应用列表下新增「应用源仓库（飞牛版本）」一行，`zjhsql/README.md` 头部新增「应用源仓库」行，`fnpack.json` 的 `source_info.homepage`、`apps.zjhsql.maintainer_url`、`distributor_url` 同步指向该仓库（上游应用源码地址仍在 README 与包内 `manifest` 保留）。

## [Unreleased] - 2026-12-15

### 新增

- 收录 `zjhsql` 的飞牛 FPK 构建源码：`zjhsql/src/` 含 `manifest`、`cmd`、`config`、`wizard`、`ui`、`www`、`server`（服务端与证件照实现、内置数据、字体素材）与 `build/`（`build_fpk.py` 打包脚本、`check_elf_deps.py` vendor 依赖自检）。
- 源码可复现发布包：用该源码 + 已入库 `vendor` 打包，产物哈希与 `fnpack.json` 登记值一致（1.1.5：11952646 Bytes / SHA256 `70a78c28…a500f8`；1.1.6：20504339 Bytes / SHA256 `88af07dc…cf0e5`）。
- `server/vendor`（Pillow 13.0.0 预编译扩展，cp311 / cp312，x86_64 + aarch64 双架构共 304 个文件、约 59.8 MB）随源码入库，克隆即可打包，无需本地生成；来源 wheel 与规模记录在 `zjhsql/src/VENDOR.md`，`zjhsql/src/README.md` 保留重新生成步骤。打包前仍强制做 ELF `DT_NEEDED` 自检，缺库中止。

## [1.1.6] - 2026-12-15

### 修复

- arm 设备证件照依赖缺失（1.1.0 起的已知限制：包内 Pillow 副本仅含 x86_64，arm 需系统自备 Pillow 才有证件照功能）。本版把 Pillow 13.0.0 的 aarch64 manylinux wheel 合入 `server/vendor/cp311`、`cp312`，每个目录同时含 x86_64 与 aarch64 两套扩展与 `pillow.libs`，共 304 个文件、约 59.8 MB；arm 设备开箱即用，无需系统 Pillow。
- 两架构同目录混放不自冲突：扩展文件名带平台标记（`*-x86_64-linux-gnu.so` / `*-aarch64-linux-gnu.so`），CPython 按 `EXT_SUFFIX` 只导入本机架构；两架构 `pillow.libs` 的 hashed 文件名不同，各 `.so` 的 `RUNPATH` 均为 `$ORIGIN/../pillow.libs`。aarch64 侧同样补齐 Pillow 13 硬依赖的 `libxcb`（`libxcb-cbbede0a.so.1.1.0`）与 `libXau`（`libXau-7926f62a.so.6.0.0`）。
- `build/check_elf_deps.py` 的 `SYS_OK` 补充两架构动态链接器（`ld-linux-x86-64.so.2` / `ld-linux-aarch64.so.1`），避免把 aarch64 的 `libXau` 依赖误判为缺库。

### 验证

- 打包前 ELF 自检：cp311 / cp312 缺失依赖均为空（x86_64 与 aarch64 混合后依赖闭合）。
- 解包核验 1.1.6 包内 `server/vendor`：304 个文件、59.78 MB，x86_64 与 aarch64 扩展各 12 个，每 cp 目录含两架构 `pillow.libs`。
- 可复现性：同源码连续两次独立打包产物一致（size 20504339、SHA256 `88af07dcb9b6f5020a4701088f114c460717ed69402686ad691f3925bafcf0e5`、`app.tgz` md5 `b9ffdcbffcc5072768c1f2d22f17206d`）。
- ARM 实机验证（fnOS ARM64）：1.1.6 在该环境安装并启动成功，Web 界面正常渲染；`/api/health` 返回 `pkg_version` 1.1.6、`photo: true`、`photo_source: vendor:cp311`，包内 vendor 的 Pillow 13.0.0 直接加载，无 `libxcb-*.so` 缺库；`/api/generate` 六类号码（scc / biz / org / id / phone / bank）均正常返回；`/api/photo` 彩色与黑白 JPEG 均生成（2480×3508）。此前 arm 侧结论仅来自 ELF 依赖闭合与 CPython 扩展选择机制推断，现由实机确认。

### 变更

- 版本号由 1.1.5 递增至 1.1.6（包内 `manifest.version` 与 `idgen.PKG_VERSION` 同步）。生成算法、校验位规则、接口与内置数据均无变更，1.1.5 可直接覆盖升级。
- 1.1.5 安装包归档至 `zjhsql/history/`，`download_url` 同步指向归档路径，包内容与哈希未变。
- `zjhsql/src/README.md`、`zjhsql/src/VENDOR.md`、`build/build_fpk.py` 与 `server/pylib.py` 的注释与说明改为双架构口径。

## [1.1.5] - 2026-12-15

### 修复

- 自定义下拉候选面板不再越出所属卡片覆盖其他模块（用户截图反馈：靠近底部的下拉，候选面板压到下方其他模块）。`showPop()` 原只以 `#stage` 为边界，面板可超出输入框所在 `.card`；本版改为先取输入框所在卡片的矩形作为可用区间：面板下方空间足够时向下展开，并按剩余空间压缩面板高度（保证完整露出全部候选行）；下方不足时贴输入框向上展开；两种情况下 `top` / `bottom` 均限制在卡片内。
- 顶部移除「保存位置」按钮及 `#btnSave` 点击事件，顶部按钮现为「数据更新 / 关于 / 重置」。
- 底部合规声明改为水平居中：`#tip` 加 `text-align:center`，`#tipRun` 由块级改为 `inline`，避免独占一行导致左对齐。
- 数据与更新面板按截图重做为「数据来源与联网更新」：两段说明文字 + 6 列表格（数据项 / 覆盖范围 / 数据量 / 版本或更新日期 / 来源性质 / 官方来源链接），列出行政区划、民族代码、手机号段、银行 BIN 四行，来源性质按官方 / 行业 / 开放数据分级配色，链接可点击复制；底部按钮改为「立即联网更新 / 恢复内置数据 / 关 闭」。后端 `/api/meta` 新增 `sources` 字段，由 `source_rows()` 实时统计（31 省 / 342 市 / 2847 区县、56 民族、53173 手机号段、260 家银行 / 1709 个 BIN）。
- `openDlg()` 清理上一个弹层残留的底部动作按钮并重置 `height` / `minHeight`，修复先开数据弹层再开「关于」时底部按钮错位残留。

### 验证

- 真实 Chrome（CDP）1308×706 舞台验证 13 个关键下拉（身份证省市县、企业省市县、手机号省市与运营商、银行、卡类型、性别、民族）：面板 `on=True`、相对输入框 `dy=2`、均在所属卡片内（`inCard=True`）、均在舞台内（`inStage=True`）。
- 964×520、1180×650 视口下 `bizProv / bizDist / phProv / phIsp / bkBank / bkType / idNation` 同样满足在卡片内、在舞台内。
- 数据弹窗：标题「数据来源与联网更新」，宽 1000、高 439，表格宽 960 无横向溢出（`bodyScrollW=960`），底部按钮为「立即联网更新 / 恢复内置数据 / 关 闭」；「关于」弹层不再残留数据弹层底部按钮。
- 底部声明像素核验：红字 x 范围 204–1096，中点 650，页面宽 1308，视觉居中。
- fnOS X86 实机安装与功能验证：通过（用户实测）。

### 变更

- 版本号由 1.1.4 递增至 1.1.5（包内 `manifest.version` 与 `idgen.PKG_VERSION` 同步）。生成算法、校验位规则、接口（仅新增 `sources` 字段）与内置数据均无变更，1.1.3 / 1.1.4 可直接覆盖升级。
- 1.1.4 安装包归档至 `zjhsql/history/`，`download_url` 同步指向归档路径，包内容与哈希未变。
- 预览图按 1.1.5 界面重拍，共五张：首页、下拉候选面板、生成结果、证件照、数据来源与联网更新；`fnpack.json` 的 `preview_urls` 保持五项。

### 已知限制

- 沿用 1.1.0：包内 Pillow 副本仅含 x86_64，arm 设备仍需系统自带 Pillow 才有证件照功能。
- 1.1.5 已完成 X86 实机安装与功能验证（用户实测通过）；arm 实机仍未做验证。

## [1.1.4] - 2026-12-14

### 修复

- 修复自定义下拉候选面板位置错乱（用户截图反馈：点击下拉框后，候选值展示位置不正确）。`showPop()` 原用输入框的 `offsetLeft` / `offsetTop` 定位面板，而面板挂在 `#stage` 下、输入框的 `offsetParent` 是其所在卡片 `.card`，卡片自身偏移被当成 0，面板整体平移了卡片偏移量：1400×900 视口下省份下拉实测偏左 176px、偏上 281px，卡片位置越靠下偏差越大；旧代码还有写死的 `700` 高度阈值，与实际舞台高度（706）不符。
- 定位改为按 `getBoundingClientRect` 差值计算：面板左边 = (输入框左 − 舞台左) / 缩放比，顶边 = (输入框底 − 舞台顶) / 缩放比 + 1；宽度按缩放后的实际宽度取值（不小于 96）；左右越界时贴边收拢；下方空间不足时改为在输入框上方弹出，阈值改用舞台真实高度。

### 验证

- 真实 Chrome（CDP）五种视口实测：1600×1000、1400×900、1100×620、1024×600、900×520。
- 常规下拉：水平偏差 0、垂直偏差 +1px，面板宽度与输入框一致，始终在舞台内。
- 贴近底部的下拉（银行卡行名、卡类型）：自动向上弹出（900×520 下 dy = −275），不越出舞台。
- 覆盖身份证省市县、企业省市县、手机号省市与运营商、出生年 / 月 / 日、性别、银行、卡类型等 10 个下拉。
- 各视口 `scrollWidth == clientWidth`、`scrollHeight == clientHeight`，无多余滚动条。

### 变更

- 版本号由 1.1.3 递增至 1.1.4（包内 `manifest.version` 与 `idgen.PKG_VERSION` 同步）。生成算法、校验位规则、接口与内置数据均无变更，1.1.3 可直接覆盖升级。
- 1.1.3 安装包归档至 `zjhsql/history/`，`download_url` 同步指向归档路径，包内容与哈希未变。
- 预览图按 1.1.4 界面重拍，共五张：首页、下拉候选面板（新增，展示面板紧贴输入框）、生成结果、证件照、数据与更新；`fnpack.json` 的 `preview_urls` 同步为五项。

### 已知限制

- 沿用 1.1.0：包内 Pillow 副本仅含 x86_64，arm 设备仍需系统自带 Pillow 才有证件照功能。
- 1.1.4 仅完成包结构与浏览器端多视口验证，未做 fnOS 实机安装复测。

## [1.1.3] - 2026-12-14

### 修复

- 修复结果输出框只能读、无法手动输入的问题：身份证号、统一社会信用代码、注册号、组织机构代码、手机号、银行卡号、银行名称结果框全部取消 `readonly`，可直接在框内手动输入或修改；双击仍为复制，单击不再触发复制以免打断输入。身份证号在失焦或生成前自动清洗为规范 18 位（去空格与 `-`、末位 `x` 转大写），手输号码可直接用于证件照生成（例：`110101 1990-01-01 123x` → `11010119900101123X`）。
- 修复地区、性别、民族、银行、卡类型、出生年月日等下拉候选不正确（只显示「随机」或出现 `[object Object]`）：移除 16 个原生 `<datalist>`，改为自绘中文候选面板。候选默认展示全量列表，仅在输入时过滤；「随机」输入不过滤。省 → 市 → 区县按真实行政区划码逐级联动，下级候选首项为「随机」；出生日期候选年 1900 至当前年 +10、月 `01~12`、日 `01~31`，年 / 月 / 日均含「随机」；身份证省、企业省、手机号省候选均补充「随机」，手机号未选省时城市仅「随机」。
- 修复页面底部出现多余横向 / 纵向滚动条：`html, body` 改为固定定位并 `overflow: hidden`，`#wrap` 固定铺满视口、`#stage` 禁止溢出，按 1308×706 等比缩放居中。1600×1000、1280×800、1100×620、900×520 四种视口验证 `scrollWidth == clientWidth`、`scrollHeight == clientHeight`。

### 变更

- 证件照生成提速（`server/photosvc.py`）：头像抠图结果按「头像内容 MD5 + 容差 + 自动抠图开关」缓存复用（LRU 上限 4，线程安全），头像准备移出彩色 / 黑白循环；彩色与黑白改用线程并行渲染（单色失败仅写备注，不影响另一色）；JPEG 保存改 `quality=95, subsampling=0`，PNG 改 `compress_level=3`；`/api/photo` 回传 `info.elapsed_ms`，前端预览区显示「耗时 x.xx s · 共 N 张」。本机实测：纯色头像约 0.2~0.5 s，真实照片首次约 1.4 s、复用约 0.5 s。
- 页面说明改为「可直接在输出框内手动输入或修改；双击输出框复制」。
- 版本号由 1.1.2 递增至 1.1.3（包内 `manifest.version` 与 `idgen.PKG_VERSION` 同步）。生成算法、校验位规则、接口与内置数据均无变更，1.1.2 可直接覆盖升级。
- 1.1.2 安装包归档至 `zjhsql/history/`，`download_url` 同步指向归档路径，包内容与哈希未变。
- 四张预览图（首页、生成结果、证件照、数据更新）按 1.1.3 界面重拍。

### 已知限制

- 沿用 1.1.0：包内 Pillow 副本仅含 x86_64，arm 设备仍需系统自带 Pillow 才有证件照功能。
- 1.1.3 仅完成包结构与浏览器端验证，未做 fnOS 实机安装复测。

## [1.1.2] - 2026-12-14

### 变更

- 首页按上游 [id-number-generator](https://github.com/w5456448820/id-number-generator) V3.2.5 桌面版重做：改为双栏卡片布局，左侧身份证卡，右上企业类三号同卡（统一社会信用代码 / 组织机构代码 / 注册号），右中手机号卡，右下银行卡卡；卡片坐标、宽高与配色（背景、卡片描边、主色、页头按钮、正文与次要文字色）对齐桌面版源码，标题、页头按钮与底部声明位置一致。
- 「检查更新」与「数据更新」由独立标签收进顶部页头按钮与模态面板，「关于 / 重置 / 保存位置」入口保留在页头；页脚改为项目仓库、问题反馈与合规声明，仓库与反馈点击改为复制链接，不再新开浏览器标签页。
- 默认值改为「随机」：身份证省 / 市 / 区、出生年 / 月 / 日、性别、企业省市县、手机号省 / 市 / 运营商、银行卡行名 / 卡类型均默认随机；姓名、民族、签发机关、有效期限、住址预填示例值，有效期限支持回车与失焦后统一规范为 `YYYY.MM.DD-YYYY.MM.DD`。

### 修复

- 修复身份证标签省 / 市 / 县下拉只有「随机」一项：改为先取 `GET /api/districts` 与 `GET /api/meta` 再渲染控件，区县选项按省 → 市逐级联动填充。

### 变更（包结构）

- `ui/config` 中入口 `type` 由 `url` 改为 `iframe`：点击 fnOS 桌面图标在飞牛窗口内打开应用页面，不再新开浏览器标签页。
- 版本号由 1.1.1 递增至 1.1.2（包内 `manifest.version` 与 `idgen.PKG_VERSION` 同步）。生成算法、接口与内置数据无变更，1.1.1 可直接覆盖升级。
- 1.1.1 安装包归档至 `zjhsql/history/`，`download_url` 同步指向归档路径，包内容与哈希未变。
- 预览图 `preview_1_page.png` 更新为 1.1.2 首页实拍。

### 已知限制

- 沿用 1.1.0：包内 Pillow 副本仅含 x86_64，arm 设备仍需系统自带 Pillow 才有证件照功能。
- 1.1.2 仅完成包结构与浏览器端验证，未做 fnOS 实机安装复测。

## [1.1.1] - 2026-12-14

### 修复

- 修复 fnOS 实机安装后证件照页报「证件照模块不可用：libxcb-9065bb12.so.1.1.0: cannot open shared object file: No such file or directory」。根因：Pillow 13 的 `PIL/_imaging.cpython-31x-x86_64-linux-gnu.so` 在 ELF `DT_NEEDED` 中硬依赖 `libxcb`（Linux 截屏支持），而 1.1.0 的包内 Pillow 副本按「xcb 证件照用不到」的错误假设把 `libxcb` 裁剪掉了，导致整份包内 Pillow 导入失败，证件照功能在 x86_64 fnOS 上完全不可用（号码生成与数据更新不受影响，因其不依赖 Pillow）。
- 补回 `libxcb-9065bb12.so.1.1.0`（228569 B）与它依赖的 `libXau-154567c4.so.6.0.0`（2100545 B）至 `app/server/vendor/cp311/pillow.libs` 与 `app/server/vendor/cp312/pillow.libs`；`_imaging.so` 的 `RPATH` 为 `$ORIGIN/../pillow.libs`，`libxcb` 的 `RPATH` 为 `$ORIGIN`，运行期可直接定位，无需改 `LD_LIBRARY_PATH`。

### 变更

- 版本号由 1.1.0 递增至 1.1.1（包内 `manifest.version` 与 `idgen.PKG_VERSION` 同步）。属修复补丁，功能、接口、数据与前端均无变更。
- 打包脚本新增 ELF `DT_NEEDED` 依赖自检（`temp/check_elf_deps.py`）：逐架构解析 `vendor/<cpXYZ>` 下全部 `.so` 的动态库依赖，与同目录已带库比对（忽略 glibc / libz 等系统库），缺库即中止打包，防止同类问题复发。
- `server/pylib.py` 注释更正：Pillow 13 的 xcb 依赖不可裁剪，可裁剪的仅 avif / tiff / openjpeg 插件。
- 1.1.0 安装包归档至 `zjhsql/history/`，`download_url` 同步指向归档路径，包内容与哈希未变；1.1.0 用户可直接覆盖升级。

### 已知限制

- 沿用 1.1.0：包内 Pillow 副本仅含 x86_64，arm 设备仍需系统自带 Pillow 才有证件照功能。

## [1.1.0] - 2026-12-14

### 新增

- 移植上游 [id-number-generator](https://github.com/w5456448820/id-number-generator) V3.2.5 桌面版的**证件照生成**：新增「证件照」标签，填写姓名、性别、民族、出生日期、住址、公民身份号码、签发机关、有效期限并可上传头像，生成 2480x3508 居民身份证扫描件模板图，支持彩色 / 黑白 / 两者、自动抠图与容差调节（10~150）、JPEG / PNG 输出，预览区可单张下载。
- 移植上游桌面版的**四类数据联网更新**：新增「数据与更新」标签，行政区划（pca-code）、银行 BIN（banks）、手机号段（phonearea）、民族代码（nations）支持立即联网更新、刷新状态、恢复内置数据；更新写入应用数据目录，失败自动回滚，内置数据始终可用。
- 新增接口 `GET /api/photo/status`、`POST /api/photo`、`GET /api/data/status`、`POST /api/data/update`、`POST /api/data/reset`、`GET /api/update/check`；`GET /api/health` 增加 `photo_source` 字段反映 Pillow 来源。
- 包内新增 `app/server/vendor`（x86_64 预编译 Pillow cp311 / cp312 解压副本）与 `server/pylib.py`：优先使用系统 Pillow，缺失时按 Python ABI 自动加载包内副本并写入 `sys.path`，证件照功能无需 fnOS 侧安装任何依赖。

### 变更

- 版本号由 1.0.2 递增至 1.1.0（包内 `manifest.version` 与 `idgen.PKG_VERSION` 同步），`manifest.desc` 与源索引 `apps.zjhsql.desc` 更新为含证件照与数据更新的描述。
- 前端由六标签扩展为八标签单页（新增「证件照」「数据与更新」），既有六类号码生成功能与参数保持不变。
- 上游桌面版 Tkinter 界面不进入本包，改由浏览器 Web 界面承载同等功能；1.0.2 及更早版本中「剥离 Tkinter、证件照与联网更新」的表述自本版本起失效。
- 1.0.2 安装包归档至 `zjhsql/history/`，`download_url` 同步指向归档路径，包内容与哈希未变；可直接覆盖升级。
- 预览图更新为 1.1.0 八标签界面实拍，新增证件照页与数据更新页两张。

### 已知限制

- 包内 Pillow 副本仅提供 x86_64 版本，arm 设备需系统自带 Pillow 方可使用证件照功能；号码生成与数据更新功能在两类架构上均可用。
- 证件照页未填写签发机关与有效期限时，模板对应位置留空。

## [1.0.2] - 2026-12-14

### 新增

- 内核跟随上游 [id-number-generator](https://github.com/w5456448820/id-number-generator) V3.2.5 重写：`app/server/idgen.py` 的算法、校验位规则与区划 / 银行 BIN / 手机号段 / 民族数据均抽取自上游 V3.2.5 源码，仅剥离 Tkinter 界面、证件照与联网更新等桌面专属部分。
- 号码类型由 3 类扩展到 6 类：新增手机号码（按省 / 市 / 运营商号段生成）与银行卡号（银行 BIN + Luhn 校验位），营业执照注册号按 ISO 7064 MOD 11-2 计算第 15 位校验码，组织机构代码支持带横线 / 不带横线两种输出。
- 新增 `GET /api/meta` 元数据接口（版本号、区划、银行与卡类型、手机号省份、生成上限）；`GET /api/health` 返回版本号。
- 生成接口支持完整参数：省 / 市 / 区三级联动、出生日期与性别、机构代码输出格式、手机号省份 / 城市 / 运营商、银行与卡类型；单次生成上限 200 条，非法参数返回 400 与具体原因。
- 前端改为六个标签的单页界面，含省市区与城市 / 运营商 / 银行名称联动、复制单条 / 全部、计数与错误提示。

### 变更

- 版本号由 1.0.1 递增至 1.0.2（包内 `manifest.version` 同步），`manifest.desc` 与源索引 `apps.zjhsql.desc` 更新为六类号码描述。
- 1.0.1 安装包归档至 `zjhsql/history/`，其 `download_url` 同步指向归档路径，包内容与哈希未变；可直接覆盖升级。
- 预览图更新为 V3.2.5 六标签界面实拍。

## [1.0.1] - 2026-11-20

### 修复

- 修复在 fnOS 中重装后应用图标显示异常的问题：包内 `ICON.PNG`、`ICON_256.PNG`、`ui/images/icon_256.png`、`ui/images/icon_64.png` 恢复为应用原始 256x256 图标（此前误用了 arm 包中的另一张图形）。

### 变更

- 版本号由 1.0.0 递增至 1.0.1（包内 `manifest.version` 同步），功能、接口与数据结构与 1.0.0 完全一致，可直接覆盖升级。
- 仓库引入历史版本目录：`.fpk` 归档到 `<appname>/history/`，`fnpack.json` 的 `releases` 逐版本登记 `download_url` / `sha256` / `size`。

## [1.0.0] - 2026-11-20

### 新增

- 首个版本：网页版证件号生成器，23180 端口提供网页服务，支持统一社会信用代码、组织机构代码与居民身份证号码生成。
- 支持 GB/T 2260 三级行政区划联动，GB 11643 校验位计算，内置随机虚构数据生成。

### 变更

- 原 x86 / arm 双包合并为 `platform=all` 单包（包内仅含脚本与静态资源，无架构相关二进制），两类设备通用。
- 两者合并前的原始单包（`zjhsql-1.0.0-x86.fpk`、`zjhsql-1.0.0-arm.fpk`）归档至 `zjhsql/history/`，仅作存档，不在 `releases` 中登记。

### 已知问题

- 合并时包内图标取自 arm 包，重装后图标显示为另一图形，已在 1.0.1 修复。
