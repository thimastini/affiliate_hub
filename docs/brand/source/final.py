"""Grabby final logo set: claw symbol (B) + modular wordmark. Writes to docs/brand/logo."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build import arc, disc, rect, wordmark, f, ASC, DESC

OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)

BERRY, INK, PRIZE, WHITE = "#B5176F", "#1E1033", "#FFC93C", "#FFFFFF"


def claw(small=False, thin=0):
    """Returns (claw paths, ball paths). small = favicon cut; thin = units shaved off the ring for reversed use."""
    if small:
        cx, cy, ro, ri = 128, 156, 86, 54
        parts = [rect(117, 22, 22, 44, 5), rect(100, 54, 56, 30, 10)]
        ball = disc(cx, cy + 6, 31)
    else:
        cx, cy, ro, ri = 128, 156, 80, 54
        parts = [rect(119, 24, 18, 46, 4), rect(104, 62, 48, 26, 9)]
        ball = disc(cx, cy + 8, 30)
    parts.append(arc(cx, cy, ro - thin / 2, ri + thin / 2, 118, 62))
    return parts, [ball]


def group(paths, fill, dx=0, dy=0, s=1):
    inner = "".join(f'<path fill-rule="evenodd" d="{p}"/>' for p in paths)
    t = f' transform="translate({f(dx)} {f(dy)}) scale({f(s)})"' if (dx or dy or s != 1) else ""
    return f'<g fill="{fill}"{t}>{inner}</g>'


def write(name, w, h, body, title="Grabby", bg=None, rx=0):
    b = f'<rect width="{f(w)}" height="{f(h)}" rx="{rx}" fill="{bg}"/>' if bg else ""
    with open(os.path.join(OUT, name), "w", encoding="utf-8") as fh:
        fh.write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {f(w)} {f(h)}">'
                 f"<title>{title}</title>{b}{body}</svg>\n")


def symbol_body(claw_fill, ball_fill, small=False, thin=0, dx=0, dy=0, s=1):
    c, b = claw(small, thin)
    return group(c, claw_fill, dx, dy, s) + group(b, ball_fill, dx, dy, s)


K = 0.78                                   # wordmark scale in a 256-high lockup
WP, WW = wordmark(False)
WMW = WW * K                               # wordmark width
WM_TOP, WM_BOT = ASC * K, DESC * K         # above / below baseline


def horizontal(claw_fill, ball_fill, word_fill, thin=0):
    base = 128 + (WM_TOP - WM_BOT) / 2
    x0 = 256 - 16
    return x0 + WMW + 8, symbol_body(claw_fill, ball_fill, thin=thin) + group(WP, word_fill, x0, base, K)


def stacked(claw_fill, ball_fill, word_fill, thin=0):
    w = WMW + 16
    sym_s = 0.9
    sym_x = (w - 256 * sym_s) / 2
    base = 256 * sym_s + 4 + WM_TOP
    h = base + WM_BOT + 8
    return w, h, symbol_body(claw_fill, ball_fill, thin=thin, dx=sym_x, s=sym_s) + group(WP, word_fill, 8, base, K)


def wordmark_only(fill):
    w, h = WMW + 16, WM_TOP + WM_BOT + 16
    return w, h, group(WP, fill, 8, 8 + WM_TOP, K)


# master files
write("grabby-symbol.svg", 256, 256, symbol_body(INK, BERRY))
write("grabby-symbol-small.svg", 256, 256, symbol_body(INK, BERRY, small=True))
write("grabby-symbol-reversed.svg", 256, 256, symbol_body(WHITE, PRIZE, thin=2))
write("grabby-symbol-black.svg", 256, 256, symbol_body("#000", "#000"))
write("grabby-symbol-white.svg", 256, 256, symbol_body(WHITE, WHITE, thin=2))

for suffix, cf, bf, wf, thin in (("", INK, BERRY, INK, 0), ("-reversed", WHITE, PRIZE, WHITE, 2),
                                  ("-black", "#000", "#000", "#000", 0), ("-white", WHITE, WHITE, WHITE, 2)):
    w, body = horizontal(cf, bf, wf, thin)
    write(f"grabby-horizontal{suffix}.svg", w, 256, body)
    w, h, body = stacked(cf, bf, wf, thin)
    write(f"grabby-stacked{suffix}.svg", w, h, body)

for suffix, wf in (("", INK), ("-white", WHITE), ("-black", "#000")):
    w, h, body = wordmark_only(wf)
    write(f"grabby-wordmark{suffix}.svg", w, h, body)

# social avatar: full-bleed berry square, platforms crop it to a circle; mark sized for the circle
write("grabby-avatar.svg", 256, 256, symbol_body(WHITE, PRIZE, thin=2, dx=128 - 128 * 0.74, dy=128 - 128 * 0.74 + 2, s=0.74),
      bg=BERRY)
# same avatar pre-cropped to a circle, for previews and mockups
write("grabby-avatar-circle.svg", 256, 256, f'<circle cx="128" cy="128" r="128" fill="{BERRY}"/>'
      + symbol_body(WHITE, PRIZE, thin=2, dx=128 - 128 * 0.74, dy=128 - 128 * 0.74 + 2, s=0.74))
# app icon tile
write("grabby-app-icon.svg", 256, 256, symbol_body(WHITE, PRIZE, small=True, thin=2, dx=128 - 128 * 0.72, dy=128 - 128 * 0.72, s=0.72),
      bg=BERRY, rx=56)
print("wrote", len(os.listdir(OUT)), "files to", OUT)
