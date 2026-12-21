# -*- coding: utf-8 -*-
"""zjhsql FPK 打包脚本（按 FnDepot / fnOS FPK 规范，可复现线上发布包）。

用法：
    python build/build_fpk.py                 # 版本取 src/manifest 的 version
    python build/build_fpk.py --version 1.1.6 # 临时指定版本
    python build/build_fpk.py -o ../dist      # 指定输出目录

输入：本脚本上级目录（src/）的 config、server、ui、www、cmd、wizard、manifest、ICON*.PNG
输出：<out>/zjhsql-<version>-all.fpk

打包前会做 vendor 共享库 DT_NEEDED 自检（cp311 / cp312 必须依赖闭合），
缺库直接中止，避免产出装得上但证件照不可用的包。

注意事项：
  · server/vendor 已随源码入库（Pillow 13.0.0，cp311 / cp312，x86_64 + aarch64 双架构），
    克隆即可打包；升级或补齐时按 README / VENDOR.md 从官方 manylinux wheel 重新生成。
  · 时间戳固定（FIXED_MTIME），同一输入可复现同一包哈希；修改打包逻辑或源码
    内容都会改变哈希，已发布版本不可原地覆写，必须递增版本。
"""
import argparse
import gzip
import hashlib
import io
import os
import re
import sys
import tarfile

BUILD_DIR = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.dirname(BUILD_DIR)
FIXED_MTIME = 1795159370
EXCLUDE_DIRS = {"__pycache__", ".git"}
EXCLUDE_FILES = {".gitignore", ".DS_Store", "app.tgz", "_probe.html"}  # _probe.html：早期调试探测页，不随包发布


def read_src_version():
    p = os.path.join(SRC, "manifest")
    with open(p, encoding="utf-8") as f:
        for line in f:
            if "=" in line and line.split("=")[0].strip() == "version":
                return line.split("=", 1)[1].strip()
    raise SystemExit("src/manifest 中未找到 version 字段")


def collect(root, prefix):
    """返回 (目录列表, [(arcname, abspath)])，不含根目录自身。"""
    dirs, files = [], []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in EXCLUDE_DIRS)
        rel = os.path.relpath(dirpath, root).replace(os.sep, "/")
        arc_dir = prefix if rel == "." else prefix + "/" + rel
        if arc_dir != prefix:
            dirs.append(arc_dir)
        for fn in sorted(filenames):
            if fn in EXCLUDE_FILES:
                continue
            files.append((arc_dir + "/" + fn, os.path.join(dirpath, fn)))
    return dirs, files


def tarinfo(arc, mode, isdir=False, size=0):
    ti = tarfile.TarInfo(arc)
    ti.mode, ti.uid, ti.gid = mode, 0, 0
    ti.uname, ti.gname = "", ""
    ti.mtime = FIXED_MTIME
    if isdir:
        ti.type, ti.size = tarfile.DIRTYPE, 0
    else:
        ti.type, ti.size = tarfile.REGTYPE, size
    return ti


def gz(raw):
    out = io.BytesIO()
    with gzip.GzipFile(fileobj=out, mode="wb", compresslevel=6, mtime=0) as f:
        f.write(raw)
    return out.getvalue()


def file_mode(path):
    # .so / 脚本给可执行位，其余 0644
    if path.endswith(".so") or "/cmd/" in path.replace(os.sep, "/"):
        return 0o777
    return 0o755


def main():
    ap = argparse.ArgumentParser(description="打包 zjhsql FPK")
    ap.add_argument("--version", default=None, help="版本号，默认读 src/manifest")
    ap.add_argument("-o", "--out", default=os.path.join(os.path.dirname(SRC), "dist"),
                    help="输出目录，默认 <src 上级>/dist")
    args = ap.parse_args()

    ver = args.version or read_src_version()
    if not re.fullmatch(r"\d+\.\d+\.\d+", ver):
        raise SystemExit("版本号格式应为 x.y.z：%r" % ver)
    out_dir = os.path.abspath(args.out)
    os.makedirs(out_dir, exist_ok=True)

    # ---------- 0. vendor 存在性与共享库依赖自检 ----------
    vendor = os.path.join(SRC, "server", "vendor")
    if not os.path.isdir(vendor):
        raise SystemExit("缺少 server/vendor（见 README「vendor 依赖准备」），已中止打包")
    sys.path.insert(0, BUILD_DIR)
    try:
        import check_elf_deps as _elf
    except Exception as e:                                   # noqa: BLE001
        raise SystemExit("依赖自检模块导入失败: %s" % e)
    bad = []
    for cp in ("cp311", "cp312"):
        if not os.path.isdir(os.path.join(vendor, cp)):
            bad.append("%s 目录缺失" % cp)
            continue
        for so, need in _elf.check(cp):
            bad.append("%s %s 缺少 %s" % (cp, so, need))
    if bad:
        raise SystemExit("vendor 共享库依赖不完整，已中止打包：\n  " + "\n  ".join(bad))
    print("vendor 依赖自检通过：cp311 / cp312 共享库依赖闭合")

    # ---------- 1. app.tgz ----------
    app_entries = []
    for name in ("config", "server", "ui", "www"):
        sub = os.path.join(SRC, name)
        if not os.path.isdir(sub):
            continue
        dirs, files = collect(sub, name)
        app_entries.append((name, None, 0o755))
        app_entries.extend((d, None, 0o755) for d in dirs)
        app_entries.extend((arc, p, file_mode(arc)) for arc, p in files)

    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w", format=tarfile.PAX_FORMAT) as tf:
        for arc, path, mode in app_entries:
            if path is None:
                tf.addfile(tarinfo(arc, mode, isdir=True))
            else:
                with open(path, "rb") as f:
                    data = f.read()
                tf.addfile(tarinfo(arc, mode, size=len(data)), io.BytesIO(data))
    app_tgz = gz(raw.getvalue())
    app_md5 = hashlib.md5(app_tgz).hexdigest()

    # ---------- 2. manifest ----------
    with open(os.path.join(SRC, "manifest"), encoding="utf-8") as f:
        src_manifest = f.read()
    lines, seen = [], set()
    for line in src_manifest.splitlines():
        if not line.strip() or "=" not in line:
            continue
        key = line.split("=")[0].strip()
        seen.add(key)
        if key == "version":
            line = "%-27s= %s" % (key, ver)
        elif key == "checksum":
            line = "%-27s= %s" % (key, app_md5)
        lines.append(line)
    for key, val in (("checksum", app_md5), ("ctl_stop", "true"), ("micro_app", "true")):
        if key not in seen:
            lines.append("%-27s= %s" % (key, val))
    manifest = ("\n".join(lines) + "\n").encode("utf-8")

    # ---------- 3. 顶层 fpk ----------
    entries = [("app.tgz", None, 0o666)]
    for name in ("cmd", "config"):
        sub = os.path.join(SRC, name)
        if not os.path.isdir(sub):
            continue
        dirs, files = collect(sub, name)
        entries.append((name, None, 0o777))
        entries.extend((d, None, 0o777) for d in dirs)
        entries.extend((arc, p, 0o777) for arc, p in files)
    for icon in ("ICON.PNG", "ICON_256.PNG"):
        p = os.path.join(SRC, icon)
        if os.path.exists(p):
            entries.append((icon, p, 0o666))
    entries.append(("manifest", None, 0o666))
    wiz = os.path.join(SRC, "wizard")
    if os.path.isdir(wiz):
        dirs, files = collect(wiz, "wizard")
        entries.append(("wizard", None, 0o777))
        entries.extend((d, None, 0o777) for d in dirs)
        entries.extend((arc, p, 0o666) for arc, p in files)

    blobs = {"app.tgz": app_tgz, "manifest": manifest}
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w", format=tarfile.PAX_FORMAT) as tf:
        for arc, path, mode in entries:
            if arc in blobs:
                data = blobs[arc]
                tf.addfile(tarinfo(arc, mode, size=len(data)), io.BytesIO(data))
            elif path is None:
                tf.addfile(tarinfo(arc, mode, isdir=True))
            else:
                with open(path, "rb") as f:
                    data = f.read()
                tf.addfile(tarinfo(arc, mode, size=len(data)), io.BytesIO(data))
    fpk = gz(raw.getvalue())

    dst = os.path.join(out_dir, "zjhsql-%s-all.fpk" % ver)
    with open(dst, "wb") as f:
        f.write(fpk)

    print("app.tgz: %d B, md5=%s" % (len(app_tgz), app_md5))
    print("fpk:", dst)
    print("size =", len(fpk))
    print("sha256 =", hashlib.sha256(fpk).hexdigest())
    print("=== manifest ===")
    print(manifest.decode("utf-8"))
    with tarfile.open(dst, "r:gz") as chk:
        inner = chk.extractfile("app.tgz").read()
    print("app.tgz md5 一致:", hashlib.md5(inner).hexdigest() == app_md5)


if __name__ == "__main__":
    main()
