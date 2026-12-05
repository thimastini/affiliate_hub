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


# ---------- "para afiliados" descriptor: same bowl-and-stem system, lighter stroke ----------
DS = 20                      # descriptor stroke (about half the wordmark weight once scaled)
DRO, DRI = 50, 50 - DS       # bowl ring
DC = DS / 2                  # round terminal radius


def d_stem(x, top, bottom, round_top=True, round_bottom=True):
    """A stem with round or flat ends (flat where it joins a bowl at the x-height)."""
    p = rect(x, top + (DC if round_top else 0), DS, bottom - top - (DC if round_top else 0) - (DC if round_bottom else 0))
    caps = []
    if round_top:
        caps.append(disc(x + DC, top + DC, DC))
    if round_bottom:
        caps.append(disc(x + DC, bottom - DC, DC))
    return [p] + caps


def d_ring(cx):
    from build import ring
    return ring(cx, -50, DRO, DRI)


def descriptor():
    """'para afiliados' at x-height 100, baseline 0. Returns (paths, width)."""
    P, x, gap = [], 0.0, 12

    def bowl_right_stem(top):              # a, d: bowl with a stem on its right
        nonlocal x
        P.append(d_ring(x + 50)); P.extend(d_stem(x + 100 - DS, top, 0, round_top=top < -100))
        x += 100 + gap

    def p_():
        nonlocal x
        P.append(d_ring(x + 50)); P.extend(d_stem(x, -100, 62, round_top=False)); x += 100 + gap

    def r_():
        nonlocal x
        P.extend(d_stem(x, -100, 0, round_top=False)); P.append(arc(x + 50, -50, DRO, DRI, 180, 300, (False, True)))
        x += 72 + gap - 4

    def f_():
        nonlocal x
        x += 8
        P.extend(d_stem(x, -134, 0, round_top=False))
        P.append(arc(x + DC + 26, -134, 26 + DC, 26 - DC, 180, 300, (False, True)))
        P.append(rect(x - 14, -100, 50, DS, DC))
        x += 40 + gap

    def i_():
        nonlocal x
        P.extend(d_stem(x, -100, 0)); P.append(disc(x + DC, -130, 9.5)); x += DS + gap + 4

    def l_():
        nonlocal x
        P.extend(d_stem(x, -158, 0)); x += DS + gap + 4

    def o_():
        nonlocal x
        P.append(d_ring(x + 50)); x += 100 + gap

    def s_():
        nonlocal x
        rc = 25
        P.append(arc(x + 33, -75, rc + DC, rc - DC, 90, 340, (False, True)))
        P.append(arc(x + 33, -25, rc + DC, rc - DC, 270, 160, (False, True)))
        x += 66 + gap

    def space():
        nonlocal x
        x += 34

    for fn in (p_, lambda: bowl_right_stem(-100), r_, lambda: bowl_right_stem(-100), space,
               lambda: bowl_right_stem(-100), f_, i_, l_, i_, lambda: bowl_right_stem(-100),
               lambda: bowl_right_stem(-158), o_, s_):
        fn()
    return P, x - gap


DP, DW = descriptor()
DK = 0.62 * K                     # descriptor x-height = 62 % of the wordmark's
D_GAP = 46                        # between "grabby" and "para afiliados", in lockup units


def with_descriptor(word_fill, desc_fill, x0, base):
    """Wordmark plus descriptor on the same baseline. Returns (body, right edge)."""
    xd = x0 + WMW + D_GAP
    return group(WP, word_fill, x0, base, K) + group(DP, desc_fill, xd, base, DK), xd + DW * DK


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

# affiliate face: "grabby para afiliados", with and without the claw
for suffix, cf, bf, wf, df, thin in (("", INK, BERRY, INK, INK, 0), ("-reversed", WHITE, PRIZE, WHITE, WHITE, 2),
                                      ("-black", "#000", "#000", "#000", "#000", 0), ("-white", WHITE, WHITE, WHITE, WHITE, 2)):
    base = 128 + (WM_TOP - WM_BOT) / 2
    body, right = with_descriptor(wf, df, 256 - 16, base)
    write(f"grabby-afiliados-horizontal{suffix}.svg", right + 8, 256, symbol_body(cf, bf, thin=thin) + body,
          title="Grabby para afiliados")
for suffix, wf in (("", INK), ("-white", WHITE), ("-black", "#000")):
    body, right = with_descriptor(wf, wf, 8, 8 + WM_TOP)
    write(f"grabby-afiliados-wordmark{suffix}.svg", right + 8, WM_TOP + WM_BOT + 16, body, title="Grabby para afiliados")

# social avatar: full-bleed ink square, platforms crop it to a circle; mark sized for the circle
write("grabby-avatar.svg", 256, 256, symbol_body(WHITE, PRIZE, thin=2, dx=128 - 128 * 0.74, dy=128 - 128 * 0.74 + 2, s=0.74),
      bg=INK)
# same avatar pre-cropped to a circle, for previews and mockups
write("grabby-avatar-circle.svg", 256, 256, f'<circle cx="128" cy="128" r="128" fill="{INK}"/>'
      + symbol_body(WHITE, PRIZE, thin=2, dx=128 - 128 * 0.74, dy=128 - 128 * 0.74 + 2, s=0.74))
# app icon tile
write("grabby-app-icon.svg", 256, 256, symbol_body(WHITE, PRIZE, small=True, thin=2, dx=128 - 128 * 0.72, dy=128 - 128 * 0.72, s=0.72),
      bg=INK, rx=56)
print("wrote", len(os.listdir(OUT)), "files to", OUT)
