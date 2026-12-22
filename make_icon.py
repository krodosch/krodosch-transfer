"""Erzeugt icon.png und icon.ico: Tablet und Handy, dazwischen zwei Pfeile fuer beide Richtungen."""
from PIL import Image, ImageDraw

S = 4  # Supersampling
N = 1024
BLUE, DARK, LIGHT, WHITE = (0, 120, 212, 255), (16, 62, 117, 255), (190, 225, 250, 255), (255, 255, 255, 255)

img = Image.new("RGBA", (N * S, N * S))
d = ImageDraw.Draw(img)


def box(x0, y0, x1, y1, r, fill):
    d.rounded_rectangle([x0 * S, y0 * S, x1 * S, y1 * S], r * S, fill=fill)


def arrow(x0, x1, y, fill, t=34, head=92):
    """Waagerechter Pfeil von x0 nach x1."""
    k = 1 if x1 > x0 else -1
    neck = x1 - k * head
    d.rounded_rectangle([min(x0, neck + k * 6) * S, (y - t) * S, max(x0, neck + k * 6) * S, (y + t) * S], 14 * S, fill=fill)
    d.polygon([(neck * S, (y - head) * S), (x1 * S, y * S), (neck * S, (y + head) * S)], fill=fill)


# Tablet links hinten
box(50, 90, 690, 934, 84, DARK)
box(108, 148, 632, 876, 36, LIGHT)
# Handy rechts vorne, mit Abstand abgesetzt
d.rounded_rectangle([546 * S, 330 * S, 994 * S, 994 * S], 100 * S, fill=(0, 0, 0, 0))
box(580, 364, 960, 960, 74, BLUE)
box(628, 412, 912, 912, 34, WHITE)
# Pfeile
arrow(170, 520, 330, BLUE)
arrow(860, 680, 662, DARK, t=26, head=78)

img = img.resize((N, N), Image.LANCZOS)
img.resize((256, 256), Image.LANCZOS).save("icon.png", optimize=True)
img.save("icon.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
print("ok")
