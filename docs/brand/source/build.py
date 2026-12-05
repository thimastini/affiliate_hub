"""Builds Grabby concept SVGs from one module: bowl ring + stem (all filled paths, no strokes)."""
import math, sys, os

OUT = os.path.dirname(os.path.abspath(__file__))
V = sys.argv[1] if len(sys.argv) > 1 else "v1"


def f(n):
    return f"{n:.2f}".rstrip("0").rstrip(".")


def pt(cx, cy, r, a):
    return cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a))


def ring(cx, cy, ro, ri):
    """Full ring as two circles (use fill-rule evenodd)."""
    def circ(r):
        return (f"M{f(cx - r)} {f(cy)}a{f(r)} {f(r)} 0 1 0 {f(2 * r)} 0"
                f"a{f(r)} {f(r)} 0 1 0 {f(-2 * r)} 0Z")
    return circ(ro) + circ(ri)


def disc(cx, cy, r):
    return (f"M{f(cx - r)} {f(cy)}a{f(r)} {f(r)} 0 1 0 {f(2 * r)} 0"
            f"a{f(r)} {f(r)} 0 1 0 {f(-2 * r)} 0Z")


def arc(cx, cy, ro, ri, a1, a2, caps=(True, True)):
    """Ring segment from angle a1 to a2 (clockwise, SVG degrees), optional round caps."""
    span = (a2 - a1) % 360
    large = 1 if span > 180 else 0
    c = (ro - ri) / 2
    x1, y1 = pt(cx, cy, ro, a1)
    x2, y2 = pt(cx, cy, ro, a2)
    x3, y3 = pt(cx, cy, ri, a2)
    x4, y4 = pt(cx, cy, ri, a1)
    d = f"M{f(x1)} {f(y1)}A{f(ro)} {f(ro)} 0 {large} 1 {f(x2)} {f(y2)}"
    d += (f"A{f(c)} {f(c)} 0 0 1 {f(x3)} {f(y3)}" if caps[1] else f"L{f(x3)} {f(y3)}")
    d += f"A{f(ri)} {f(ri)} 0 {large} 0 {f(x4)} {f(y4)}"
    d += (f"A{f(c)} {f(c)} 0 0 1 {f(x1)} {f(y1)}Z" if caps[0] else "Z")
    return d


def rect(x, y, w, h, r=0):
    if r == 0:
        return f"M{f(x)} {f(y)}h{f(w)}v{f(h)}h{f(-w)}Z"
    return (f"M{f(x + r)} {f(y)}h{f(w - 2 * r)}a{f(r)} {f(r)} 0 0 1 {f(r)} {f(r)}v{f(h - 2 * r)}"
            f"a{f(r)} {f(r)} 0 0 1 {f(-r)} {f(r)}h{f(-(w - 2 * r))}a{f(r)} {f(r)} 0 0 1 {f(-r)} {f(-r)}"
            f"v{f(-(h - 2 * r))}a{f(r)} {f(r)} 0 0 1 {f(r)} {f(-r)}Z")


def svg(w, h, paths, title):
    body = "".join(f'<path fill-rule="evenodd" d="{p}"/>' for p in paths)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {f(w)} {f(h)}">'
            f"<title>{title}</title><g fill=\"#000\">{body}</g></svg>\n")


def save(name, content):
    with open(os.path.join(OUT, f"{name}-{V}.svg"), "w", encoding="utf-8") as fh:
        fh.write(content)


# ---------- wordmark module ----------
X = 100          # x-height
S = 24           # stem / stroke
RO, RI = X / 2, X / 2 - S
ASC, DESC = 158, 62
CAP = S / 2      # round terminal radius


def stem(x, top, bottom):
    return rect(x, top, S, bottom - top, CAP)


def stem_open(x, top, bottom):
    """Stem with a round top and a flat bottom that joins another shape."""
    h, r = bottom - top, CAP
    return (f"M{f(x)} {f(top + r)}a{f(r)} {f(r)} 0 0 1 {f(2 * r)} 0v{f(h - r)}h{f(-S)}Z")


def letter_g(x):
    cx = x + RO
    return [ring(cx, -RO, RO, RI), rect(x + X - S, -X, S, X + 11),
            arc(cx, 10, RO, RI, 0, 160, (False, True))], X


def letter_r(x):
    cx = x + RO
    return [stem(x, -X, 0), arc(cx, -RO, RO, RI, 180, 300, (False, True))], 76


def letter_a(x):
    cx = x + RO
    return [ring(cx, -RO, RO, RI), rect(x + X - S, -X, S, X - CAP), stem(x + X - S, -X + CAP, 0)], X


def letter_b(x, eye=False):
    cx = x + RO
    p = [ring(cx, -RO, RO, RI), stem(x, -ASC, 0)]
    if eye:
        p.append(disc(cx + 8, -RO, 13))
    return p, X


def letter_y(x):
    cx = x + RO
    return [stem_open(x, -X, -RO + 1), arc(cx, -RO, RO, RI, 0, 180, (False, False)),
            stem_open(x + X - S, -X, 11), arc(cx, 10, RO, RI, 0, 160, (False, True))], X


def wordmark(eyes=False, gap=14):
    parts, x = [], 0
    seq = [letter_g, letter_r, letter_a,
           lambda x: letter_b(x, eyes), lambda x: letter_b(x, eyes), letter_y]
    gaps = [gap, gap - 4, gap + 2, gap, gap, 0]  # r's shoulder is open: tuck the a in
    for fn, g in zip(seq, gaps):
        p, w = fn(x)
        parts += p
        x += w + g
    return parts, x


def shift(paths, dx, dy):
    """Wrap paths in a translate by re-emitting them inside a group string."""
    return [("T", dx, dy, paths)]


def svg_groups(w, h, groups, title):
    body = ""
    for dx, dy, s, paths in groups:
        inner = "".join(f'<path fill-rule="evenodd" d="{p}"/>' for p in paths)
        body += f'<g transform="translate({f(dx)} {f(dy)}) scale({f(s)})">{inner}</g>'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {f(w)} {f(h)}">'
            f"<title>{title}</title><g fill=\"#000\">{body}</g></svg>\n")


# ---------- symbols (256 canvas) ----------
def sym_a():
    """g with a cupped descender holding the find."""
    cx, cy, ro, ri = 128, 86, 60, 32
    cupy = 166
    return [ring(cx, cy, ro, ri),
            rect(cx + ri, cy, ro - ri, cupy - cy + 1),
            arc(cx, cupy, ro, ri, 0, 180, (False, True)),
            disc(cx, cupy + 8, 17)]


def sym_b():
    """Claw-machine claw closing on a ball."""
    cx, cy, ro, ri = 128, 156, 80, 54
    return [rect(119, 24, 18, 46, 4),
            rect(104, 62, 48, 26, 9),
            arc(cx, cy, ro, ri, 118, 62, (True, True)),
            disc(cx, cy + 4, 30)]


def sym_c():
    """The two b's as eyes glancing right."""
    s = 1.0
    p1, _ = letter_b(0, True)
    p2, _ = letter_b(X + 14, True)
    return p1 + p2, 2 * X + 14


if __name__ == "__main__":
    save("a-symbol", svg(256, 256, sym_a(), "Grabby concept A"))
    save("b-symbol", svg(256, 256, sym_b(), "Grabby concept B"))

    cpaths, cw = sym_c()
    sc = 0.95
    save("c-symbol", svg_groups(256, 256, [((256 - cw * sc) / 2, 128 + (ASC * sc) / 2, sc, cpaths)],
                                "Grabby concept C"))

    for name, eyes, sym in (("a", False, sym_a), ("b", False, sym_b), ("c", True, None)):
        wpaths, ww = wordmark(eyes)
        k = 0.78                       # wordmark scale inside 256-high lockup
        base = 128 + (ASC - DESC) / 2 * k
        groups = []
        x0 = 0
        if sym:
            groups.append((0, 0, 1, sym()))
            x0 = 256 + 8
        groups.append((x0, base, k, wpaths))
        save(f"{name}-lockup", svg_groups(x0 + ww * k + 8, 256, groups, f"Grabby {name} lockup"))
    print("built", V)
