# zjhsql 飞牛 fnOS 应用源码（FPK）

本目录是「证件号生成器」（appname `zjhsql`）飞牛 fnOS 第三方应用 **FPK 安装包的构建源码**，
对应的发布包位于上级目录：当前版本 [`../zjhsql-1.2.0-all.fpk`](../zjhsql-1.2.0-all.fpk)，
历史版本在 [`../history/`](../history/)。

> 1.1.7 起正式发布包改用飞牛官方 `fnpack` 1.3.4 按标准源码布局组装并做开发者证书签名（包内多出 `META-INF/`）；
> `build/build_fpk.py` 产出的是未签名包，用于内容复现与内部校验。
>
> 1.1.8 在本目录源码上做了三处界面与版本改动：`www/index.html`（页头与「关于」改显示 FPK 包版本、关于字段行式分散对齐、项目仓库链接改 FnDepot）、
> `server/idgen.py`（`PKG_VERSION` 改为运行时读同包 `manifest`，新增 `UPSTREAM_REPO_URL`，`REPO_URL` 改指 FnDepot）、
> `manifest`（`version = 1.1.8`）。因此 1.1.8 的 `app.tgz` 与 1.1.7 不再相同。
>
> 1.1.9 在本目录源码上移除联网数据更新与检查更新入口并调整反馈地址：`www/index.html`（删除「数据更新」按钮、「检查更新」链接及 `renderSources` / `syncData` / `checkUpdate` 等整段脚本）、
> `server/idgen.py`（新增 `FEEDBACK_URL = REPO_URL + "/issues/new"` 并随 `/api/meta` 返回 `feedback_url`，`_PKG_VERSION_FALLBACK` 改为 `1.1.9`）、
> `manifest`（`version = 1.1.9`）。后端 `/api/app/latest`、`/api/update/status` 与 `server/datasync.py` 未删除。
>
> 1.2.0 撤销上述 1.1.9 的界面删减并调整检查更新口径：`www/index.html`（由 1.1.8 提交 `a4752ab` 还原「数据更新」按钮、「检查更新」链接及 `renderSources` / `syncData` / `checkUpdate` 等整段脚本，并新增 `srcDlgAlive()` 与 `_updChecking` 连点守卫，49134 → 58326 字节）、
> `server/idgen.py`（新增 `RELEASE_PAGE` / `RELEASE_API` / `RELEASE_TAG_RE`，检查更新改比对 FnDepot Releases 的 FPK 包版本；`_PKG_VERSION_FALLBACK` 改为 `1.2.0`）、
> `server/datasync.py`（`check_release()` 遍历 FnDepot Releases、按本应用 tag 过滤并取最大版本，返回 `tag` / `version` / `current` / `kernel` / `pkg_version` / `is_newer` / `page` / `repo`）、
> `manifest`（`version = 1.2.0`）。`FEEDBACK_URL` 等 1.1.9 的反馈地址修复保留。

源码抽取自桌面版 [id-number-generator](https://github.com/w5456448820/id-number-generator) V3.2.5：
桌面 Tkinter 界面由单页 Web 界面（`www/index.html`）替代，服务端由 Python 标准库 HTTP 服务
（`server/server.py`）承载，证件照功能用包内 Pillow 实现，均为离线可用。

## 目录结构

```
src/
├── manifest              # FPK 元信息模板（version / checksum 打包时由脚本写入）
├── ICON.PNG              # 应用图标（128）
├── ICON_256.PNG          # 应用图标（256）
├── VENDOR.md             # vendor 依赖来源与规模记录（不参与打包）
├── cmd/                  # 生命周期脚本：install / upgrade / uninstall / config 的 init 与 callback
├── config/               # privilege、resource 资源声明
├── wizard/install        # 安装向导页
├── ui/config             # 飞牛桌面入口（type=iframe，在桌面窗口内打开）
├── www/                  # 前端页面（仅 index.html 与图标，调试探针页已移出到 ../devtools/）
├── server/
│   ├── server.py         # HTTP 服务与路由（默认端口 23180）
│   ├── idgen.py          # 号码生成与校验位算法（GB 32100 / GB 11643 / ISO 7064 / Luhn）
│   ├── datasync.py       # 行政区划、银行 BIN、手机号段、民族代码四类数据联网更新
│   ├── photosvc.py       # 证件照生成服务（彩色 / 黑白、抠图、JPEG / PNG）
│   ├── pylib.py          # 通用工具
│   ├── photo/            # 抠图与排版实现 + 字体、默认头像素材
│   ├── *.json            # 内置数据（行政区划、民族、手机号段、银行 BIN）
│   └── vendor/           # Pillow 预编译扩展 cp311 / cp312（已入库，见下）
└── build/
    ├── build_fpk.py      # 打包脚本（生成 zjhsql-<version>-all.fpk）
    └── check_elf_deps.py # vendor 共享库 DT_NEEDED 依赖自检
```

## vendor 依赖（已随源码入库）

`server/vendor` 提供 Pillow 13.0.0 预编译扩展（`cp311` / `cp312`，每目录同时含 x86_64 与
aarch64 两套扩展，共 304 个文件、约 59.8 MB），使证件照功能在 fnOS 上无需 pip 即可用。该目录
**已纳入 Git**，克隆仓库即可直接打包，无需额外准备依赖；来源 wheel 版本与文件规模记录在
`VENDOR.md`。

同一 `cpXXX/` 目录内混放两架构是可行的：Pillow 扩展文件名的平台标记（`cpython-311-x86_64-linux-gnu.so`
与 `cpython-311-aarch64-linux-gnu.so`）不同，CPython 导入时按 `importlib.machinery.EXT_SUFFIX` 只
匹配当前架构；`pillow.libs/` 内的 hashed 共享库两架构文件名互不相同，且各自 `.so` 的
`RUNPATH` 均为 `$ORIGIN/../pillow.libs`，因此不会串用。

打包前会强制做依赖自检，确认 cp311 / cp312 的 `.so` 依赖闭合（尤其 `_imaging.so` 对
`libxcb` / `libXau` 的硬依赖，1.1.0 曾因缺这两个库导致证件照不可用）。单独运行：

```bash
python build/check_elf_deps.py
```

> 用环境变量 `ZJHSLQ_WHEELS` 指向 wheel 目录时，脚本会额外打印 wheel 内 libxcb 依赖。

### 重新生成 vendor（仅升级 Pillow 或校验时需要）

1. 下载 Pillow 13.0.0 的 manylinux wheel（每个 Python 版本各 2 个架构）：
   - `pillow-13.0.0-cp311-cp311-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl`
   - `pillow-13.0.0-cp312-cp312-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl`
   - `pillow-13.0.0-cp311-cp311-manylinux_2_27_aarch64.manylinux_2_28_aarch64.whl`
   - `pillow-13.0.0-cp312-cp312-manylinux_2_27_aarch64.manylinux_2_28_aarch64.whl`
2. 解压 wheel，把其中的 `PIL/` 与 `pillow.libs/` 合并到同一个 `server/vendor/<cpXXX>/`
   （两架构共存），剔除 `.pyc`、`tests`、`.dist-info` 等非运行必需内容，并去掉
   `PIL/_avif*.so`、`PIL/_imagingtk*.so` 与对应的 `pillow.libs/libavif*`
   （裁剪后每个 cp 约 29.9 MB）。
3. 重新运行上面的依赖自检，并打包记录 `zjhsql-<version>-all.fpk` 的 SHA256。

## 打包

```bash
python build/build_fpk.py                       # 版本取 src/manifest 的 version
python build/build_fpk.py --version 1.1.6       # 指定版本
python build/build_fpk.py -o ../dist            # 指定输出目录（默认 <src 上级>/dist）
```

脚本按 FnDepot / fnOS FPK 规范组装：`app.tgz`（config、server、ui、www）+ 顶层 `cmd`、`config`、
`wizard`、`manifest`、`ICON*.PNG`；时间戳固定，同一输入可复现同一哈希。打包前会做 vendor
依赖自检，缺库直接中止。

> 该脚本产物为**未签名包**。需要签名发布时，把源码按官方标准布局组装（`manifest`、`ICON.PNG`、
> `ICON_256.PNG`、`cmd`、`config`、`wizard` 在包根，运行文件归入 `app/`），用官方 `fnpack` 1.3.4 执行
> `fnpack build`，签名私钥与证书保存在本机 `fnos-signing/`，不随仓库分发。

## 可复现性校验

用本目录源码（含已入库的 `server/vendor`）打包 1.1.6，产物与仓库内发布包
字节一致：

| 产物 | 大小（Bytes） | SHA256 |
| --- | --- | --- |
| `zjhsql-1.1.6-all.fpk` | 20504339 | `88af07dcb9b6f5020a4701088f114c460717ed69402686ad691f3925bafcf0e5` |

即 1.1.6 可完整追溯到本目录源码，构建过程无人工替换文件。

1.1.7 未改动本目录源码，仅改用官方 `fnpack` 组包并签名，故不可用 `build_fpk.py` 复现其签名包哈希；
其 `app.tgz` 内运行文件与 1.1.6 相同（`vendor` 304 个文件），发布包哈希见 `fnpack.json` 与 `zjhsql/README.md`。

1.1.8 改动了本目录的 `www/index.html`、`server/idgen.py` 与 `manifest`（版本号展示、关于字段对齐、仓库链接），
`app.tgz` 与 1.1.7 不同（343 个条目、`vendor` 仍 304 个文件、无 `__pycache__` / `*.pyc`）；同为官方 `fnpack` 签名包，
签名结构与 1.1.7 相同，发布包哈希见 `fnpack.json` 与 [`../README.md`](../README.md) 的安装包校验表。

1.1.9 改动了本目录的 `www/index.html`（移除数据更新 / 检查更新入口与相关脚本）、`server/idgen.py`（反馈地址随 `/api/meta` 下发、兜底版本号）与 `manifest`（`version = 1.1.9`），
其余文件与 1.1.8 一致；`app.tgz` 仍为 343 个条目、`vendor` 304 个文件、无 `__pycache__` / `*.pyc`，同为官方 `fnpack` 签名包，签名结构与 1.1.8 相同，
发布包哈希见 `fnpack.json` 与 [`../README.md`](../README.md) 的安装包校验表。

1.2.0 改动了本目录的 `www/index.html`（恢复数据更新 / 检查更新入口并加连点守卫）、`server/idgen.py`（FnDepot Releases 接口与包版本比对、兜底版本号）、
`server/datasync.py`（`check_release()` 遍历 FnDepot Releases 取最大版本）与 `manifest`（`version = 1.2.0`），
其余文件与 1.1.9 一致；`app.tgz` 仍为 343 个条目（`vendor` 311 个）、无 `__pycache__` / `*.pyc`，同为官方 `fnpack` 签名包，签名结构与 1.1.9 相同，
签名包 size `21114150`、SHA256 `bc76be602d252c21f13339fd4c3ddcc79a066cbda0f1b88c30185c73879efabf`，发布包哈希见 `fnpack.json` 与 [`../README.md`](../README.md) 的安装包校验表。

## 架构说明

- 包内 `platform=all` 单包分发。`server/vendor` 同时含 x86_64 与 aarch64 的 Pillow 扩展：
  两种架构都开箱即用，无需系统自备 Pillow。
- 已发布版本不可原地覆写：源码或包内容有任何变化，必须递增版本并登记 `fnpack.json`。

## 合规声明

所有证件号、信用代码、注册号、手机号、银行卡号均为**随机虚构**，仅供软件开发测试、
系统联调与数据脱敏演示使用，不具备真实法律效力。
