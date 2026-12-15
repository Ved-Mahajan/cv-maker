"""Generate the app icon (run once; output is committed)."""
import sys
from PIL import Image, ImageDraw, ImageFont

S = 512
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
d.rounded_rectangle((16, 16, S - 16, S - 16), radius=110, fill="#1d4dc6")
# page
d.rounded_rectangle((136, 96, 376, 416), radius=22, fill="white")
d.rectangle((136, 96, 376, 170), fill="#d7ddf0")
d.ellipse((300, 112, 352, 164), fill="#1d4dc6")
for i, w in enumerate((180, 150, 170, 120, 160)):
    y = 206 + i * 38
    d.rounded_rectangle((166, y, 166 + w, y + 14), radius=7, fill="#9db1e6" if i % 2 else "#1d4dc6")
# sparkle
cx, cy, r = 392, 392, 62
d.polygon([(cx, cy - r), (cx + 16, cy - 16), (cx + r, cy), (cx + 16, cy + 16), (cx, cy + r),
           (cx - 16, cy + 16), (cx - r, cy), (cx - 16, cy - 16)], fill="#fbbf24")
img.resize((256, 256), Image.LANCZOS).save(sys.argv[1])
