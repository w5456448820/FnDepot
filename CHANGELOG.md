# 变更记录

格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)，版本号遵循 SemVer。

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
