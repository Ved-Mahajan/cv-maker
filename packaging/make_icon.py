"""Generate platform app icons (.png, .ico, .icns).

Usage:
  python packaging/make_icon.py                 # generates cv-maker.{png,ico,icns} in packaging/
  python packaging/make_icon.py path/to/out.png # generates a single target icon file
"""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw


def render_master(size: int = 1024) -> Image.Image:
    s = size
    k = s / 512.0

    def sc(v: float) -> int:
        return round(v * k)

    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((sc(16), sc(16), s - sc(16), s - sc(16)), radius=sc(110), fill="#1d4dc6")
    # page
    d.rounded_rectangle((sc(136), sc(96), sc(376), sc(416)), radius=sc(22), fill="white")
    d.rectangle((sc(136), sc(96), sc(376), sc(170)), fill="#d7ddf0")
    d.ellipse((sc(300), sc(112), sc(352), sc(164)), fill="#1d4dc6")
    for i, w in enumerate((180, 150, 170, 120, 160)):
        y = 206 + i * 38
        d.rounded_rectangle(
            (sc(166), sc(y), sc(166 + w), sc(y + 14)),
            radius=sc(7),
            fill="#9db1e6" if i % 2 else "#1d4dc6",
        )
    # sparkle
    cx, cy, r = 392, 392, 62
    d.polygon(
        [
            (sc(cx), sc(cy - r)),
            (sc(cx + 16), sc(cy - 16)),
            (sc(cx + r), sc(cy)),
            (sc(cx + 16), sc(cy + 16)),
            (sc(cx), sc(cy + r)),
            (sc(cx - 16), sc(cy + 16)),
            (sc(cx - r), sc(cy)),
            (sc(cx - 16), sc(cy - 16)),
        ],
        fill="#fbbf24",
    )
    return img


def save_icon(master: Image.Image, out: Path) -> None:
    suffix = out.suffix.lower()
    if suffix == ".png":
        master.resize((256, 256), Image.Resampling.LANCZOS).save(out)
    elif suffix == ".ico":
        master.save(
            out,
            format="ICO",
            sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
        )
    elif suffix == ".icns":
        master.save(out, format="ICNS")
    else:
        master.save(out)


def main() -> None:
    master = render_master(1024)
    if len(sys.argv) > 1:
        save_icon(master, Path(sys.argv[1]))
        return
    pkg_dir = Path(__file__).resolve().parent
    for ext in ("png", "ico", "icns"):
        target = pkg_dir / f"cv-maker.{ext}"
        save_icon(master, target)
        print(f"Wrote {target}")


if __name__ == "__main__":
    main()
