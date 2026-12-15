# -*- coding: utf-8 -*-
"""身份证照片（证件照）生成子包 · fnOS Web 版

移植自 https://github.com/w5456448820/id-number-generator 的 idphoto 子包，
坐标、字号、字体与上游完全一致，仅做两处 Web 化改造：

1. 资源改为随包压缩版：模板 empty.png → empty.webp（体积从 6.3MB 降到 0.97MB），
   字体做 GB2312 子集化（hei.ttf 10MB → 2.1MB），零画质影响的体积削减；
2. 头像由用户上传（base64）后即时抠图，不再读本地文件。

抠图仍为纯 Pillow 实现，不引入 opencv / numpy。
"""
from .cardgen import (Card, AVATAR_POS, AVATAR_SIZE, font_check,
                      generate_card_image, load_avatar, prepare_avatar,
                      wrap_addr)
from .matte import auto_matte

__all__ = ["Card", "AVATAR_POS", "AVATAR_SIZE", "font_check",
           "generate_card_image", "load_avatar", "prepare_avatar",
           "wrap_addr", "auto_matte"]
