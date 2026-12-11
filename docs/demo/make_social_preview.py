"""GitHub social preview (the picture a shared repo link shows): 1280 x 640, brand colours only.

    python docs/demo/make_social_preview.py        -> docs/social-preview.png

Navy background, the logo (installer/make_icons.py, the one geometry), the name in white, one sentence,
a gold accent line. GitHub has no API for it: upload it once in the repo's Settings -> General ->
Social preview -> Edit -> Upload an image.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

REPO = Path(__file__).resolve().parents[2]
FONT = REPO / "backend" / "sharkyclips" / "assets" / "fonts" / "ArchivoSC-ExtraBold.ttf"


def main() -> None:
    spec = importlib.util.spec_from_file_location("make_icons", REPO / "installer" / "make_icons.py")
    mi = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mi)
    W, H = 1280, 640
    img = Image.new("RGB", (W, H), mi._hex(mi.NAVY))
    glow = Image.new("L", (W, H), 0)
    ImageDraw.Draw(glow).ellipse([760, -380, 1640, 420], fill=110)
    img.paste((30, 54, 104), (0, 0), glow.filter(ImageFilter.GaussianBlur(140)))
    logo = mi.render(176, "dark")
    img.paste(logo, ((W - logo.width) // 2, 92), logo)
    d = ImageDraw.Draw(img)

    def centered(text: str, y: int, size: int, fill) -> None:
        font = ImageFont.truetype(str(FONT), size)
        w = d.textlength(text, font=font)
        d.text(((W - w) / 2, y), text, font=font, fill=fill)

    centered("SharkyClips", 296, 92, mi._hex(mi.WHITE))
    d.rectangle([W // 2 - 60, 420, W // 2 + 60, 426], fill=mi._hex(mi.GOLD))
    centered("Drop a video, get ready-to-post Shorts.", 452, 40, mi._hex(mi.WHITE))
    centered("Free  ·  local  ·  no subscriptions", 518, 28, mi._hex(mi.GOLD))
    out = REPO / "docs" / "social-preview.png"
    img.save(out, optimize=True)
    print(f"written {out} ({out.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
