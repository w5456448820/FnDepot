# -*- coding: utf-8 -*-
"""身份证照片绘制核心 · fnOS Web 版

坐标、字号、字体与上游 id-number-generator 的 idphoto/generator.py 一致：
  模板 2480x3508；姓名 hei 72；其他项 hei 60；
  出生日期 fzhei 60；证件号码 ocrb10bt 72；头像 500x670 贴到 (1500, 690)。

与上游差异仅在资源形态与运行方式：
  · 模板与默认头像用 WebP（无损视觉，体积约 1/6）；
  · 字体为 GB2312 子集（覆盖住址用字），字体对象与模板做进程内缓存；
  · 头像由调用方传入已上传的图片字节，不再读本地文件；
  · 额外提供 font_check() 供健康检查判断 Pillow / 字体是否就绪。
"""

import io
import os
import threading

import PIL.Image as PImage
from PIL import ImageDraw, ImageFont

from .matte import _fit_cover, auto_matte

ASSET_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")

TEMPLATE_FILE = "empty.webp"
AVATAR_DEFAULT_FILE = "avatar-default.webp"
FONT_NAME_FILE = "hei.ttf"
FONT_FZHEI_FILE = "fzhei.ttf"
FONT_OCRB_FILE = "ocrb10bt.ttf"

AVATAR_SIZE = (500, 670)
AVATAR_POS = (1500, 690)

_lock = threading.Lock()
_template_cache = {}
_font_cache = {}


def asset_path(name):
    return os.path.join(ASSET_DIR, name)


def font_check():
    """检查 Pillow 与字体资源是否可用，返回 dict 供健康检查展示"""
    info = {"pillow": getattr(PImage, "__version__", ""), "assets": []}
    try:
        import PIL
        info["pillow"] = getattr(PIL, "__version__", "")
    except Exception:
        info["pillow"] = "unknown"
    for fn in (TEMPLATE_FILE, AVATAR_DEFAULT_FILE, FONT_NAME_FILE,
               FONT_FZHEI_FILE, FONT_OCRB_FILE):
        p = asset_path(fn)
        info["assets"].append({"file": fn, "exists": os.path.isfile(p),
                               "size": os.path.getsize(p) if os.path.isfile(p) else 0})
    missing = [a["file"] for a in info["assets"] if not a["exists"]]
    info["ok"] = not missing
    info["missing"] = missing
    return info


def _template():
    """读取模板（带进程内缓存），返回可安全修改的副本"""
    path = asset_path(TEMPLATE_FILE)
    with _lock:
        mtime = os.path.getmtime(path) if os.path.isfile(path) else 0
        key = (path, mtime)
        im = _template_cache.get(key)
        if im is None:
            _template_cache.clear()
            im = PImage.open(path).convert("RGBA")
            _template_cache[key] = im
        return im.copy()


def _fonts():
    """加载并缓存字体；缺字体时退化为默认字体，保证不崩溃。"""
    def load(name, size):
        key = (name, size)
        f = _font_cache.get(key)
        if f is None:
            with _lock:
                f = ImageFont.truetype(asset_path(name), size)
                _font_cache[key] = f
        return f

    try:
        name_font = load(FONT_NAME_FILE, 72)
        other_font = load(FONT_NAME_FILE, 60)
    except Exception:
        name_font = other_font = ImageFont.load_default()
    try:
        bdate_font = load(FONT_FZHEI_FILE, 60)
    except Exception:
        bdate_font = other_font
    try:
        id_font = load(FONT_OCRB_FILE, 72)
    except Exception:
        id_font = other_font
    return name_font, other_font, bdate_font, id_font


class Card(object):
    """证件字段容器，字段与上游 card.py 保持一致"""

    def __init__(self):
        self.name = ""
        self.sex = ""
        self.nation = "汉"
        self.year = ""
        self.mon = ""
        self.day = ""
        self.addr = ""
        self.idn = ""
        self.org = ""
        self.life = ""


def load_avatar(avatar_bytes=None):
    """载入头像：优先调用方上传的字节，缺省用内置默认头像"""
    if avatar_bytes:
        return PImage.open(io.BytesIO(avatar_bytes)).convert("RGBA")
    return PImage.open(asset_path(AVATAR_DEFAULT_FILE)).convert("RGBA")


def _plain_fit(avatar):
    """不抠图时的等比缩放 + 居中裁剪（避免拉伸变形）"""
    try:
        return _fit_cover(avatar.convert("RGBA"), AVATAR_SIZE)
    except Exception:
        return avatar.convert("RGBA").resize(AVATAR_SIZE)


def prepare_avatar(avatar, auto_cut=True, tolerance=60):
    """返回 (可直接贴入的 RGBA 头像, 抠图信息 dict)"""
    try:
        if auto_cut:
            cut, info = auto_matte(avatar, AVATAR_SIZE, tolerance)
            return cut, info
    except Exception as e:
        return _plain_fit(avatar), {"note": "自动抠图跳过（%s），已直接贴图" % e}
    return _plain_fit(avatar), {"note": "未启用自动抠图"}


def wrap_addr(text, width=11):
    """按每行 width 字切分住址；切口落在连续 ASCII 数字/字母中间时回退到串首"""
    s = text or ""
    lines, i = [], 0
    while i < len(s):
        end = min(i + width, len(s))
        if end < len(s):
            a, b = s[end - 1], s[end]
            if a.isascii() and b.isascii() and a.isalnum() and b.isalnum():
                j = end
                while j > i and s[j - 1].isascii() and s[j - 1].isalnum():
                    j -= 1
                if j > i:
                    end = j
        lines.append(s[i:end])
        i = end
    return lines or [""]


def generate_card_image(card, avatar=None, color=True, auto_cut=True,
                        tolerance=60, return_info=False):
    """按给定字段绘制身份证图片，返回 PIL.Image（RGBA）

    card        —— Card 实例
    avatar      —— PIL 图片（已解码的上传头像）或 None（用内置默认头像）
    color       —— True 彩色；False 黑白
    auto_cut    —— 是否自动抠图
    tolerance   —— 抠图容差 10~150
    return_info —— True 时返回 (image, info)
    """
    im = _template()
    if avatar is None:
        avatar = load_avatar()

    name_font, other_font, bdate_font, id_font = _fonts()
    draw = ImageDraw.Draw(im)

    draw.text((630, 690), card.name, fill=(0, 0, 0), font=name_font)
    draw.text((630, 840), card.sex, fill=(0, 0, 0), font=other_font)
    draw.text((1030, 840), card.nation, fill=(0, 0, 0), font=other_font)
    draw.text((630, 980), card.year, fill=(0, 0, 0), font=bdate_font)
    draw.text((950, 980), card.mon, fill=(0, 0, 0), font=bdate_font)
    draw.text((1150, 980), card.day, fill=(0, 0, 0), font=bdate_font)

    # 住址：每行最多 11 字，逐行下移 100px；避免把门牌号等连续数字从中间切开
    for line_no, line in enumerate(wrap_addr(card.addr, 11)):
        draw.text((630, 1120 + line_no * 100), line, fill=(0, 0, 0), font=other_font)

    draw.text((950, 1475), card.idn, fill=(0, 0, 0), font=id_font)
    draw.text((1050, 2750), card.org, fill=(0, 0, 0), font=other_font)
    draw.text((1050, 2895), card.life, fill=(0, 0, 0), font=other_font)

    # 头像：抠图后按 alpha 合成，(1500, 690) 为左上角
    fitted, info = prepare_avatar(avatar, auto_cut, tolerance)
    im.paste(fitted, AVATAR_POS, fitted)

    if not color:
        im = im.convert("L").convert("RGBA")
    return (im, info) if return_info else im
