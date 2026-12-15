# -*- coding: utf-8 -*-
"""ELF DT_NEEDED 解析与 vendor 依赖自检 / 补库工具（zjhsql 1.1.x 用）"""
import struct, os, sys, zipfile

BASE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.dirname(BASE)
VENDOR = os.path.join(SRC, "server", "vendor")
# 可选：Pillow wheel 所在目录（用于打印 wheel 内 libxcb 依赖），可用环境变量覆盖
WHEELS = os.environ.get("ZJHSLQ_WHEELS") or os.path.join(SRC, "wheels")
# 系统自带、任一 glibc 发行版必然存在的库；含两架构的动态链接器（libXau 的 DT_NEEDED）
SYS_OK = {
    "libc.so.6", "libm.so.6", "libpthread.so.0", "libdl.so.2", "librt.so.1",
    "libz.so.1", "libgcc_s.so.1", "libstdc++.so.6",
    "ld-linux-x86-64.so.2", "ld-linux-aarch64.so.1",
}


def elf_needed(data):
    if data[:4] != b"\x7fELF":
        return None
    is64 = data[4] == 2
    e = "<" if data[5] == 1 else ">"
    if is64:
        phoff = struct.unpack_from(e + "Q", data, 0x20)[0]
        phes = struct.unpack_from(e + "H", data, 0x36)[0]
        phn = struct.unpack_from(e + "H", data, 0x38)[0]
    else:
        phoff = struct.unpack_from(e + "I", data, 0x1C)[0]
        phes = struct.unpack_from(e + "H", data, 0x2A)[0]
        phn = struct.unpack_from(e + "H", data, 0x2C)[0]
    loads, dyn = [], None
    for i in range(phn):
        o = phoff + i * phes
        if is64:
            t = struct.unpack_from(e + "I", data, o)[0]
            po = struct.unpack_from(e + "Q", data, o + 8)[0]
            pv = struct.unpack_from(e + "Q", data, o + 16)[0]
            pf = struct.unpack_from(e + "Q", data, o + 32)[0]
        else:
            t = struct.unpack_from(e + "I", data, o)[0]
            po = struct.unpack_from(e + "I", data, o + 4)[0]
            pv = struct.unpack_from(e + "I", data, o + 8)[0]
            pf = struct.unpack_from(e + "I", data, o + 16)[0]
        if t == 1:
            loads.append((po, pv, pf))
        elif t == 2:
            dyn = (po, pf)
    if not dyn:
        return []
    esz = 16 if is64 else 8
    fmt = e + ("qQ" if is64 else "iI")
    entries, dstr = [], None
    for o in range(dyn[0], dyn[0] + dyn[1], esz):
        tag, val = struct.unpack_from(fmt, data, o)
        if tag == 0:
            break
        entries.append((tag, val))
        if tag == 5:
            dstr = val
    if dstr is None:
        return []
    stro = None
    for po, pv, pf in loads:
        if pv <= dstr < pv + pf:
            stro = po + (dstr - pv)
    out = []
    for tag, val in entries:
        if tag == 1:
            o = stro + val
            out.append(data[o:data.index(b"\x00", o)].decode("utf-8", "replace"))
    return out


def wheel_path(cp):
    for fn in os.listdir(WHEELS):
        if fn.startswith("pillow-") and ("-%s-%s-" % (cp, cp)) in fn:
            return os.path.join(WHEELS, fn)
    raise FileNotFoundError(cp)


def elf_rpaths(data):
    """返回 (rpath, runpath) 字符串"""
    if data[:4] != b"\x7fELF":
        return "", ""
    is64 = data[4] == 2
    e = "<" if data[5] == 1 else ">"
    if is64:
        phoff = struct.unpack_from(e + "Q", data, 0x20)[0]
        phes = struct.unpack_from(e + "H", data, 0x36)[0]
        phn = struct.unpack_from(e + "H", data, 0x38)[0]
    else:
        phoff = struct.unpack_from(e + "I", data, 0x1C)[0]
        phes = struct.unpack_from(e + "H", data, 0x2A)[0]
        phn = struct.unpack_from(e + "H", data, 0x2C)[0]
    loads, dyn = [], None
    for i in range(phn):
        o = phoff + i * phes
        if is64:
            t = struct.unpack_from(e + "I", data, o)[0]
            po = struct.unpack_from(e + "Q", data, o + 8)[0]
            pv = struct.unpack_from(e + "Q", data, o + 16)[0]
            pf = struct.unpack_from(e + "Q", data, o + 32)[0]
        else:
            t = struct.unpack_from(e + "I", data, o)[0]
            po = struct.unpack_from(e + "I", data, o + 4)[0]
            pv = struct.unpack_from(e + "I", data, o + 8)[0]
            pf = struct.unpack_from(e + "I", data, o + 16)[0]
        if t == 1:
            loads.append((po, pv, pf))
        elif t == 2:
            dyn = (po, pf)
    if not dyn:
        return "", ""
    esz = 16 if is64 else 8
    fmt = e + ("qQ" if is64 else "iI")
    entries, dstr = [], None
    for o in range(dyn[0], dyn[0] + dyn[1], esz):
        tag, val = struct.unpack_from(fmt, data, o)
        if tag == 0:
            break
        entries.append((tag, val))
        if tag == 5:
            dstr = val
    stro = None
    for po, pv, pf in loads:
        if pv <= dstr < pv + pf:
            stro = po + (dstr - pv)
    rp = rn = ""
    for tag, val in entries:
        if tag in (15, 29):
            o = stro + val
            s = data[o:data.index(b"\x00", o)].decode("utf-8", "replace")
            if tag == 15:
                rp = s
            else:
                rn = s
    return rp, rn


def check(cp):
    vd = os.path.join(VENDOR, cp)
    have = set()
    for dp, dn, fn in os.walk(vd):
        for f in fn:
            have.add(f)
    problems = []
    for dp, dn, fn in os.walk(vd):
        for f in sorted(fn):
            p = os.path.join(dp, f)
            need = elf_needed(open(p, "rb").read())
            if need is None:
                continue
            for n in need:
                if n in have or n in SYS_OK:
                    continue
                problems.append((os.path.relpath(p, vd), n))
    return problems


if __name__ == "__main__":
    for cp in ("cp311", "cp312"):
        print("=== %s ===" % cp)
        # 若存在 Pillow wheel 目录，顺带打印 wheel 内 libxcb / libXau 依赖
        try:
            z = zipfile.ZipFile(wheel_path(cp))
        except Exception as e:                              # noqa: BLE001
            print("  (跳过 wheel 检查：%s)" % e)
        else:
            for n in z.namelist():
                if "libxcb" in n or "libXau" in n:
                    print(" ", n, "->", elf_needed(z.read(n)))
        probs = check(cp)
        print("  缺失依赖:", len(probs))
        for a, b in probs:
            print("   ", a, "缺少", b)
        # 抽样看 rpath
        pil = os.path.join(VENDOR, cp, "PIL")
        if os.path.isdir(pil):
            cands = [f for f in os.listdir(pil) if f.startswith("_imaging.")]
            if cands:
                img = os.path.join(pil, cands[0])
                with open(img, "rb") as f:
                    print("  _imaging rpath/runpath:", elf_rpaths(f.read()))
