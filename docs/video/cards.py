# -*- coding: utf-8 -*-
"""画面基础素材：字体、渐变、封面/章节/片尾卡片、字幕条、进度条。"""
from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H = 1920, 1080
FONT = "C:/Windows/Fonts/msyh.ttc"
FONT_B = "C:/Windows/Fonts/msyhbd.ttc"
GOLD = (196, 158, 88)
INK = (28, 36, 48)


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_B if bold else FONT, size)


def vgrad(size, top, bottom) -> Image.Image:
    w, h = size
    ramp = np.linspace(0, 1, h).reshape(h, 1, 1)
    arr = (np.array(top).reshape(1, 1, 3) * (1 - ramp) + np.array(bottom).reshape(1, 1, 3) * ramp)
    return Image.fromarray(arr.astype(np.uint8).repeat(w, axis=1))


def card_cover() -> Image.Image:
    img = vgrad((W, H), (252, 248, 240), (233, 219, 192)).convert("RGB")
    d = ImageDraw.Draw(img, "RGBA")
    d.ellipse([W - 620, -260, W + 240, 560], fill=(196, 158, 88, 26))
    d.ellipse([W - 420, -120, W + 60, 380], fill=(196, 158, 88, 22))
    d.line([140, 300, 140, 760], fill=GOLD + (255,), width=6)

    d.text((196, 300), "郴州市市场监督管理局 · 经营主体年报", font=font(34), fill=(120, 104, 78))
    d.text((196, 372), "郴州市经营主体 AI 年报服务平台", font=font(92, True), fill=INK)
    d.text((196, 496), "演示录屏", font=font(64, True), fill=GOLD)
    d.text((196, 604), "智能填报 · 分级分类监管 · 报告自动生成 · 扩展能力 · 后台管理",
           font=font(38), fill=(88, 94, 106))
    d.line([198, 700, 900, 700], fill=(196, 158, 88, 180), width=3)
    d.text((196, 736), "全程为真实页面操作，数据来自本地演示服务，可逐条核对",
           font=font(32), fill=(120, 126, 138))
    d.text((W - 396, H - 78), "2026", font=font(30), fill=(152, 144, 128))
    return img


def card_section(no: str, name: str, desc: str) -> Image.Image:
    img = vgrad((W, H), (250, 247, 240), (232, 220, 196)).convert("RGB")
    d = ImageDraw.Draw(img, "RGBA")
    d.text((W - 690, 132), no, font=font(400, True), fill=(196, 158, 88, 30))
    d.line([160, 340, 160, 700], fill=GOLD + (255,), width=6)
    d.text((206, 348), f"第 {no} 部分", font=font(34, True), fill=(150, 126, 76))
    d.text((200, 400), name, font=font(96, True), fill=INK)
    d.line([206, 540, 620, 540], fill=(196, 158, 88, 170), width=3)
    d.text((204, 580), desc, font=font(36), fill=(104, 110, 122))
    return img


def card_ending() -> Image.Image:
    img = vgrad((W, H), (250, 247, 240), (232, 220, 196)).convert("RGB")
    d = ImageDraw.Draw(img, "RGBA")
    d.ellipse([-260, H - 520, 520, H + 260], fill=(196, 158, 88, 24))
    d.text((196, 330), "演示结束 · 谢谢观看", font=font(86, True), fill=INK)
    d.line([198, 470, 780, 470], fill=GOLD + (255,), width=4)
    lines = [
        "登录与准入：四种登录方式，填报须知读到文末才能继续",
        "智能填报：历史数据一键复用，字段带来源，边填边问",
        "分级分类监管：三维打分，风险可溯源，核查任务闭环",
        "报告自动生成与扩展能力：企业 / 辖区 / 全市多视角，可导出",
        "后台管理：智能体、模型库与模板统一配置",
    ]
    for i, t in enumerate(lines):
        d.text((200, 486 + i * 70), t, font=font(36), fill=(72, 78, 92))
    d.text((200, 862), "郴州市经营主体 AI 年报服务平台 · 本地演示环境", font=font(28), fill=(152, 144, 128))
    return img


def card_image(seg: dict) -> Image.Image:
    if seg["kind"] == "cover":
        return card_cover()
    if seg["kind"] == "section":
        return card_section(seg["no"], seg["name"], seg["desc"])
    return card_ending()


def subtitle_band(text: str, max_w: int = 1500, size: int = 36) -> Image.Image:
    f = font(size)
    lines, cur = [], ""
    for ch in text:
        if f.getlength(cur + ch) > max_w and cur:
            lines.append(cur)
            cur = ch
        else:
            cur += ch
    if cur:
        lines.append(cur)
    lines = lines[:2]
    lh = 50
    widths = [f.getlength(l) for l in lines]
    bw = int(max(widths)) + 76
    bh = lh * len(lines) + 28
    img = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, bw - 1, bh - 1], radius=16,
                        fill=(9, 14, 26, 205), outline=(255, 255, 255, 32), width=1)
    for i, l in enumerate(lines):
        d.text(((bw - widths[i]) / 2, 14 + i * lh), l, font=f, fill=(255, 255, 255))
    return img
