# vendor 依赖来源记录

`server/vendor` 为 x86_64 的 Pillow 预编译扩展，由官方 manylinux wheel 裁剪而来，随本目录源码入库。

| 项 | 内容 |
| --- | --- |
| Pillow 版本 | 13.0.0 |
| 目标架构 | x86_64（manylinux_2_27 / manylinux_2_28） |
| cp311 wheel | `pillow-13.0.0-cp311-cp311-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl` |
| cp312 wheel | `pillow-13.0.0-cp312-cp312-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl` |
| 目录内容 | 每个 `cpXXX/` 下含 `PIL/` 与 `pillow.libs/`，已剔除 `.pyc`、`tests` 等非运行必需内容 |
| 规模 | 258 个文件，约 29.0 MB（cp311 / cp312 各 129 个、约 14.5 MB） |
| 关键依赖 | `pillow.libs` 内已含 `libxcb-9065bb12.so.1.1.0`、`libXau-154567c4.so.6.0.0`（Pillow 13 的 `_imaging.so` 硬依赖，1.1.0 曾因缺失导致证件照不可用） |

说明：

- 该目录随源码入库，克隆仓库后可直接 `python build/build_fpk.py` 打包，无需本地准备依赖。
- 打包前由 `build/check_elf_deps.py` 做 ELF `DT_NEEDED` 自检，缺库中止。
- 本文件位于 `src/` 根，不参与 FPK 打包，不进入 `app.tgz`，因此不改变发布包哈希。
- 升级或校验时的重新生成方式见 `README.md` 的「重新生成 vendor」小节。
