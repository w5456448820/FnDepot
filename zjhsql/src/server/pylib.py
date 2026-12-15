# -*- coding: utf-8 -*-
"""
Pillow 运行期探测。

优先使用系统 Python 环境里已安装的 Pillow；若缺失，则把包内
vendor/<cpXYZ>（多版本 manylinux 副本）加入 sys.path 后再导入。

vendor/<cpXYZ> 内同时含 x86_64 与 aarch64 两套扩展：CPython 按
importlib.machinery.EXT_SUFFIX 只匹配本机架构的 *.so，pillow.libs 两架构的
hashed 文件名互不相同且 RUNPATH 均为 $ORIGIN/../pillow.libs，故无需按架构分目录。

注意：Pillow 13 的 PIL/_imaging.so 在 DT_NEEDED 里硬链接了 xcb
（Linux 截屏支持），因此 vendor 必须同时携带 pillow.libs 下的
libxcb-*.so.1.1.0 与它依赖的 libXau-*.so.6.0.0，否则 import PIL 会直接失败：
  ImportError: libxcb-xxxx.so.1.1.0: cannot open shared object file
avif / tiff / openjpeg 等插件可裁剪，删 _avif.so 时 AvifImagePlugin 会静默降级。

这样在未安装 Pillow 的 fnOS 上也能离线生成证件照，且不影响号码生成主功能。
"""
import os
import sys

_BASE = os.path.dirname(os.path.abspath(__file__))
STATE = {"ok": False, "source": "none", "detail": ""}


def _try_import():
    import PIL                      # noqa: F401
    from PIL import Image, ImageDraw, ImageFont  # noqa: F401
    return getattr(PIL, "__version__", "")


def ensure_pillow():
    """确保 Pillow 可用；返回 {'ok': bool, 'source': str, 'detail': str}"""
    if STATE["ok"]:
        return STATE

    try:
        ver = _try_import()
        STATE.update(ok=True, source="system", detail=ver)
        return STATE
    except Exception as e:           # noqa: BLE001
        system_err = "%s: %s" % (type(e).__name__, e)

    tag = "cp%d%d" % (sys.version_info[0], sys.version_info[1])
    tried = []
    for cand in (tag, "cp311", "cp312", "cp310", "cp313"):
        d = os.path.join(_BASE, "vendor", cand)
        if not os.path.isdir(d):
            continue
        tried.append(cand)
        if d not in sys.path:
            sys.path.insert(0, d)
        try:
            ver = _try_import()
            STATE.update(ok=True, source="vendor:" + cand, detail=ver)
            return STATE
        except Exception as e:       # noqa: BLE001
            STATE.update(ok=False, source="vendor:" + cand,
                         detail="%s: %s" % (type(e).__name__, e))
            if d in sys.path:
                sys.path.remove(d)

    STATE.update(ok=False, source="none",
                 detail="系统 %s；包内可用副本 %s 均不可导入" % (system_err, tried or "无"))
    return STATE


def info():
    p = ensure_pillow()
    return {
        "ok": p["ok"],
        "source": p["source"],
        "version": p["detail"],
        "python": "%d.%d" % sys.version_info[:2],
    }
