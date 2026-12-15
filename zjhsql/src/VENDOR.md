# vendor 依赖来源记录

`server/vendor` 为 Pillow 预编译扩展（x86_64 + aarch64 双架构），由官方 manylinux wheel 裁剪
而来，随本目录源码入库。

| 项 | 内容 |
| --- | --- |
| Pillow 版本 | 13.0.0 |
| 目标架构 | x86_64 与 aarch64（manylinux_2_27 / manylinux_2_28） |
| cp311 wheel | `pillow-13.0.0-cp311-cp311-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl`<br>`pillow-13.0.0-cp311-cp311-manylinux_2_27_aarch64.manylinux_2_28_aarch64.whl` |
| cp312 wheel | `pillow-13.0.0-cp312-cp312-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl`<br>`pillow-13.0.0-cp312-cp312-manylinux_2_27_aarch64.manylinux_2_28_aarch64.whl` |
| 目录内容 | 每个 `cpXXX/` 下含 `PIL/` 与 `pillow.libs/`，两架构共存；已剔除 `.pyc`、`tests`、`.dist-info`、`_avif*`、`_imagingtk*` 等非运行必需内容 |
| 规模 | 304 个文件，约 59.8 MB（cp311 / cp312 各 152 个、约 29.9 MB） |
| x86_64 关键依赖 | `pillow.libs/libxcb-9065bb12.so.1.1.0`、`libXau-154567c4.so.6.0.0` |
| aarch64 关键依赖 | `pillow.libs/libxcb-cbbede0a.so.1.1.0`、`libXau-7926f62a.so.6.0.0` |

（`_imaging.so` 对 `libxcb` / `libXau` 为硬依赖，1.1.0 曾因缺失这两个库导致证件照不可用。）

说明：

- 双架构共存不自冲突：扩展文件名带平台标记（`*-x86_64-linux-gnu.so` / `*-aarch64-linux-gnu.so`），
  CPython 按 `EXT_SUFFIX` 只导入本机架构；两架构的 `pillow.libs` hashed 文件名互不相同，
  各 `.so` 的 `RUNPATH` 均为 `$ORIGIN/../pillow.libs`。
- 该目录随源码入库，克隆仓库后可直接 `python build/build_fpk.py` 打包，无需本地准备依赖。
- 打包前由 `build/check_elf_deps.py` 做 ELF `DT_NEEDED` 自检，缺库中止；`SYS_OK` 含两架构
  的动态链接器（`ld-linux-x86-64.so.2` / `ld-linux-aarch64.so.1`），属系统自带，不随包分发。
- 本文件位于 `src/` 根，不参与 FPK 打包，不进入 `app.tgz`，因此不改变发布包哈希。
- 升级或校验时的重新生成方式见 `README.md` 的「重新生成 vendor」小节。
