# -*- coding: utf-8 -*-
"""证件照 Web 接口封装

职责：把前端的 JSON 表单（含 base64 头像）转换为证件照 PNG。
不落盘、不留存用户上传的任何数据，全部在内存中完成。
"""

import base64
import hashlib
import io
import re
import threading
import time

from photo import (Card, font_check, generate_card_image, load_avatar,
                   prepare_avatar)

# 头像抠图结果缓存：同一张头像 + 同一容差重复生成时直接命中，省掉抠图耗时
_MATTE_CACHE = {}
_MATTE_CACHE_MAX = 4
_MATTE_LOCK = threading.Lock()

MAX_AVATAR_BYTES = 8 * 1024 * 1024      # 单张头像上限 8MB
MAX_AVATAR_PIXELS = 40 * 1000 * 1000    # 解码后像素上限，防解压炸弹
DATE_RE = re.compile(r"(\d{4})\D*(\d{1,2})\D*(\d{1,2})")


def _split_date(text):
    """把 1990-01-01 / 1990.1.1 / 19900101 归一为 (年, 月, 日) 三段字符串"""
    s = str(text or "").strip()
    if not s:
        return "", "", ""
    m = DATE_RE.search(s.replace("年", "-").replace("月", "-").replace("日", ""))
    if m:
        y, mo, d = m.group(1), m.group(2).zfill(2), m.group(3).zfill(2)
        return y, mo, d
    if len(s) == 8 and s.isdigit():
        return s[:4], s[4:6], s[6:8]
    return "", "", ""


def _decode_avatar(data_url):
    """解码前端传来的 base64 头像；无内容返回 None"""
    raw = str(data_url or "").strip()
    if not raw:
        return None
    if raw.startswith("data:"):
        raw = raw.split(",", 1)[-1]
    raw = re.sub(r"\s+", "", raw)
    try:
        blob = base64.b64decode(raw, validate=False)
    except Exception:
        raise ValueError("头像数据不是合法的 base64")
    if len(blob) > MAX_AVATAR_BYTES:
        raise ValueError("头像文件过大（上限 8MB），请压缩后重试")
    try:
        from PIL import Image
        probe = Image.open(io.BytesIO(blob))
        w, h = probe.size
        if w * h > MAX_AVATAR_PIXELS:
            raise ValueError("头像分辨率过大（上限 4000 万像素）")
        probe.load()
    except ValueError:
        raise
    except Exception:
        raise ValueError("头像不是可识别的图片格式（支持 JPG / PNG / WebP）")
    return blob


def render(payload):
    """渲染证件照，返回 (images, info)

    payload 字段：
      name/sex/nation/birth/addr/idn/org/life  证件字段
      avatar      base64 或 data URL 头像（可空）
      auto_cut    是否自动抠图（默认 true）
      tolerance   抠图容差 10~150（默认 60）
      color       cai / bw / both（默认 both）
    """
    payload = payload or {}
    card = Card()
    card.name = str(payload.get("name") or "").strip()
    card.sex = str(payload.get("sex") or "").strip()
    card.nation = str(payload.get("nation") or "汉").strip() or "汉"
    card.addr = str(payload.get("addr") or "").strip()
    card.idn = str(payload.get("idn") or "").strip().upper()
    card.org = str(payload.get("org") or "").strip()
    card.life = str(payload.get("life") or "").strip()

    year, mon, day = _split_date(payload.get("birth"))
    # 未填出生日期但填了身份证号时，按 7~14 位解析出生日期
    if not year and len(card.idn) == 18 and card.idn[6:14].isdigit():
        b = card.idn[6:14]
        year, mon, day = b[:4], b[4:6], b[6:8]
    if not card.sex and len(card.idn) == 18 and card.idn[16].isdigit():
        card.sex = "男" if int(card.idn[16]) % 2 else "女"
    card.year, card.mon, card.day = year, mon, day

    if not card.name:
        raise ValueError("请填写姓名")
    if not card.idn:
        raise ValueError("请填写公民身份号码")

    avatar_bytes = _decode_avatar(payload.get("avatar"))
    avatar = load_avatar(avatar_bytes) if avatar_bytes else None

    try:
        tolerance = int(payload.get("tolerance") or 60)
    except Exception:
        tolerance = 60
    tolerance = max(10, min(150, tolerance))
    auto_cut = payload.get("auto_cut")
    auto_cut = True if auto_cut is None else bool(auto_cut)

    # 头像准备（含抠图）提到循环外：两色共用同一份头像，并且带 LRU 缓存，
    # 同一张头像 + 同一容差重复生成时不再重复抠图。
    matte_info = {}
    if avatar is not None:
        key = None
        if avatar_bytes:
            key = (hashlib.md5(avatar_bytes).hexdigest(), tolerance, bool(auto_cut))
        cached = _MATTE_CACHE.get(key) if key else None
        if cached is not None:
            avatar, matte_info = cached[0], dict(cached[1])
            matte_info["cached"] = True
            auto_cut = False        # 已抠好，绘制时直接贴图
        else:
            avatar, matte_info = prepare_avatar(avatar, auto_cut, tolerance)
            auto_cut = False        # 抠图已完成，避免 cardgen 重复处理
            if key:
                with _MATTE_LOCK:
                    if len(_MATTE_CACHE) >= _MATTE_CACHE_MAX:
                        _MATTE_CACHE.clear()
                    _MATTE_CACHE[key] = (avatar, dict(matte_info))

    mode = str(payload.get("color") or "both").strip().lower()
    wanted = []
    if mode in ("cai", "color", "both"):
        wanted.append((True, "cai", "彩色"))
    if mode in ("bw", "both"):
        wanted.append((False, "bw", "黑白"))
    if not wanted:
        wanted = [(True, "cai", "彩色")]

    # 输出格式：默认 JPEG q95（2480x3508 下约 1.2~1.8MB，远小于 PNG 的 6MB+）
    fmt = str(payload.get("format") or "jpg").strip().lower()
    ext, mime = ("png", "image/png") if fmt in ("png", "lossless") else ("jpg", "image/jpeg")

    t_start = time.time()
    # 彩色 / 黑白两张图并行绘制（Pillow 在保存阶段释放 GIL，多线程可明显缩短总耗时）
    results = {}

    def _build(item):
        color, kind, label = item
        try:
            img, info_one = generate_card_image(card, avatar=avatar, color=color,
                                                auto_cut=auto_cut, tolerance=tolerance,
                                                return_info=True)
            results[kind] = (img, info_one)
        except Exception as e:      # 单色失败不影响另一色
            results[kind] = (None, {"note": "生成失败：%s" % e})

    threads = []
    for item in wanted:
        t = threading.Thread(target=_build, args=(item,))
        t.daemon = True
        t.start()
        threads.append(t)
    for t in threads:
        t.join()

    images, info = [], {}
    for color, kind, label in wanted:
        img, info_one = results.get(kind, (None, {}))
        if img is None:
            raise ValueError(info_one.get("note") or "证件照生成失败")
        info = info_one or {}
        buf = io.BytesIO()
        if ext == "png":
            # compress_level=3：肉眼无损，耗时约为 optimize=True 的 1/10
            img.save(buf, "PNG", compress_level=3)
        else:
            from PIL import Image as _Image
            canvas = _Image.new("RGB", img.size, (255, 255, 255))
            if img.mode in ("RGBA", "LA"):
                canvas.paste(img, mask=img.split()[-1])
            else:
                canvas.paste(img.convert("RGB"))
            # optimize=False：q95 下体积与 optimize=True 基本一致，保存速度约快一倍
            canvas.save(buf, "JPEG", quality=95, optimize=False, subsampling=0)
        images.append({
            "kind": kind,
            "label": label,
            "mime": mime,
            "ext": ext,
            "size": len(buf.getvalue()),
            "width": img.size[0],
            "height": img.size[1],
            "data": base64.b64encode(buf.getvalue()).decode("ascii"),
        })
    info = {}
    info.update(results.get("cai", (None, {}))[1] or {})
    info.update(matte_info or {})   # 抠图信息（含 note / 透明比例）优先
    info["elapsed_ms"] = int((time.time() - t_start) * 1000)
    return images, info


def status():
    """证件照能力自检：Pillow 与字体资源是否就绪"""
    return font_check()
