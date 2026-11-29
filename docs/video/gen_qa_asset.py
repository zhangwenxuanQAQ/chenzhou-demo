# -*- coding: utf-8 -*-
"""生成演示素材：一张「营业执照」示例图，用于智能问答的多模态（图片）提问演示。

产物：docs/video/assets/qa-license-sample.png
字体缺失时自动退化为默认字体，仅作演示示意，不作真实证照使用。
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).parent / "assets" / "qa-license-sample.png"
W, H = 900, 700

FONT_CANDIDATES = [
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
    r"C:\Windows\Fonts\simsun.ttc",
]


def _font(size: int) -> ImageFont.FreeTypeFont:
    for path in FONT_CANDIDATES:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    return ImageFont.load_default()


def main() -> int:
    img = Image.new("RGB", (W, H), "#fffdf7")
    d = ImageDraw.Draw(img)

    d.rectangle([16, 16, W - 16, H - 16], outline="#c9a45c", width=3)
    d.rectangle([30, 30, W - 30, H - 30], outline="#eadfc2", width=1)

    d.text((W // 2, 72), "营 业 执 照", font=_font(46), fill="#8a6a1f", anchor="mm")
    d.text((W // 2, 118), "（副本）", font=_font(20), fill="#a98d46", anchor="mm")
    d.line([120, 146, W - 120, 146], fill="#d8c69a", width=2)

    rows = [
        ("统一社会信用代码", "91431000MA4L1ABC2K"),
        ("名　　　　称", "郴州鑫盛电子有限公司"),
        ("类　　　　型", "有限责任公司（私营公司）"),
        ("法定代表人", "陈志远"),
        ("注 册 资 本", "500.00 万元"),
        ("成 立 日 期", "2018-06-12"),
        ("营 业 期 限", "长期"),
        ("住　　　　所", "湖南省郴州市北湖区解放路 188 号"),
        ("经 营 范 围", "电子产品研发、生产与销售；软件开发；"),
        ("", "信息系统集成服务。（依法须经批准的项目，"),
        ("", "经相关部门批准后方可开展经营活动）"),
    ]
    y = 186
    for label, value in rows:
        if label:
            d.text((92, y), label, font=_font(21), fill="#7a6a45")
        d.text((330, y), value, font=_font(21), fill="#2f2a1c")
        y += 34

    d.text((W // 2, H - 92), "登记机关：郴州市市场监督管理局", font=_font(19), fill="#7a6a45", anchor="mm")
    d.text((W // 2, H - 52), "2026 年 01 月 08 日", font=_font(19), fill="#7a6a45", anchor="mm")

    # 右下角电子印章示意
    d.ellipse([W - 210, H - 220, W - 60, H - 70], outline="#c0392b", width=3)
    d.text((W - 135, H - 160), "郴州市市场", font=_font(16), fill="#c0392b", anchor="mm")
    d.text((W - 135, H - 134), "监督管理局", font=_font(16), fill="#c0392b", anchor="mm")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    img.save(OUT)
    print("saved", OUT, OUT.stat().st_size, "bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
