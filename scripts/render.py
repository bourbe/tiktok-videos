"""Refait une vidéo TikTok de liste ("4 habitudes", "6 compétences"...) en motion design (1080x1920, 30 i/s).

Prérequis : Python 3, numpy, cairocffi (pip install numpy cairocffi), ffmpeg,
et les polices Anton et Inter Display installées sur la machine.

Chaque vidéo est décrite par un fichier texte JSON (voir specs/000001.json) : accroche, éléments
de la liste, appel à commenter. Le script lit ce fichier et fabrique la vidéo.

Usage :
  python3 render.py all <spec.json> <video_source_pour_la_musique.mp4> <sortie.mp4>
  python3 render.py preview <spec.json> <scene> <seconde> <image.png> [safe]
  python3 render.py cover <spec.json> <miniature.png> [safe]

Carte finale (card) : kicker, line, domain et mention (par exemple "Ad", mention publicitaire
affichée sur la carte ; vide = pas de mention).

Options du JSON : "theme" (lime, sunset, electric, candy, gold, mint ; sinon choisie d'après le
numéro de la vidéo, pour varier d'une vidéo à l'autre) et "pace" (1.0 = rythme d'origine,
1.25 par défaut = 25 % plus lent). "all" crée aussi la miniature <sortie>_miniature.png et la
place en première image de la vidéo.

Scènes : 0 = accroche, 1 à N = les éléments de la liste, N+1 = appel à commenter + domaine.
L'option "safe" colore en rouge les zones que TikTok recouvre (boutons à droite, légende en bas).
Icônes disponibles : target, bars, book, heart, mail, pen, growth, copy, code, star.
"""
import json, math, os, subprocess, sys
import numpy as np
import cairocffi as cairo

W, H, FPS = 1080, 1920, 30
BG = (0.039, 0.039, 0.051)
WHITE = (0.96, 0.96, 0.94)
GREY = (0.70, 0.70, 0.74)
LIME = (0.784, 1.0, 0.18)
DARK = (0.04, 0.04, 0.05)
VIOLET = (0.42, 0.36, 1.0)
DISPLAY = "Anton"
BODY = "Inter Display"
X0 = 80
MAXW = 840
SPEC = None      # chargé depuis le fichier JSON
SCENES = []      # [(nom, durée en secondes)]
PACE = 1.25      # 1.0 = rythme d'origine ; 1.25 = tout 25 % plus lent

# Palettes : couleur d'accent, deuxième halo, fond. Choisie par "theme" dans le JSON,
# sinon d'après le numéro de la vidéo (000001 -> palette 1), pour varier d'une vidéo à l'autre.
THEMES = {
    "lime":     ((0.784, 1.0, 0.18), (0.42, 0.36, 1.0), (0.039, 0.039, 0.051)),
    "sunset":   ((1.0, 0.62, 0.16), (0.95, 0.25, 0.55), (0.05, 0.035, 0.04)),
    "electric": ((0.20, 0.90, 1.0), (0.35, 0.30, 1.0), (0.03, 0.04, 0.06)),
    "candy":    ((1.0, 0.45, 0.74), (0.55, 0.35, 1.0), (0.05, 0.035, 0.055)),
    "gold":     ((1.0, 0.84, 0.20), (0.10, 0.70, 0.65), (0.04, 0.04, 0.035)),
    "mint":     ((0.35, 1.0, 0.75), (1.0, 0.45, 0.40), (0.03, 0.045, 0.045)),
}
THEME_ORDER = ["lime", "sunset", "electric", "candy", "gold", "mint"]

# ---------- easing ----------
def clamp(v, a=0.0, b=1.0):
    return max(a, min(b, v))

def ease_out_cubic(p):
    p = clamp(p)
    return 1 - (1 - p) ** 3

def ease_out_back(p, s=1.70158):
    p = clamp(p)
    p -= 1
    return p * p * ((s + 1) * p + s) + 1

def prog(t, start, dur):
    return clamp((t - start) / dur)

# ---------- grain (texture fixe, légère) ----------
rng = np.random.default_rng(7)
_g = rng.integers(0, 10, size=(H, W), dtype=np.uint8)
GRAIN_ARR = np.repeat(_g[:, :, None], 4, axis=2).copy()
GRAIN = cairo.ImageSurface.create_for_data(memoryview(GRAIN_ARR).cast("B"), cairo.FORMAT_ARGB32, W, H, W * 4)

# ---------- outils de dessin ----------
def font(ctx, fam, size, bold=False):
    ctx.select_font_face(fam, cairo.FONT_SLANT_NORMAL,
                         cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(size)

def rrect(ctx, x, y, w, h, r):
    r = min(r, w / 2, h / 2)
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    ctx.close_path()

def background(ctx, T):
    ctx.set_source_rgb(*BG)
    ctx.paint()
    cx = 540 + 260 * math.sin(T * 0.45)
    cy = 760 + 180 * math.cos(T * 0.37)
    g = cairo.RadialGradient(cx, cy, 0, cx, cy, 950)
    g.add_color_stop_rgba(0, *LIME, 0.13)
    g.add_color_stop_rgba(1, *LIME, 0.0)
    ctx.set_source(g)
    ctx.paint()
    cx2 = 760 + 200 * math.cos(T * 0.31)
    cy2 = 1500 + 160 * math.sin(T * 0.42)
    g2 = cairo.RadialGradient(cx2, cy2, 0, cx2, cy2, 900)
    g2.add_color_stop_rgba(0, *VIOLET, 0.16)
    g2.add_color_stop_rgba(1, *VIOLET, 0.0)
    ctx.set_source(g2)
    ctx.paint()

def watermark(ctx, T):
    font(ctx, BODY, 50, True)
    text = SPEC["card"]["domain"]
    xa = ctx.text_extents(text)[4]
    rrect(ctx, X0 - 18, 160, xa + 76, 74, 37)
    ctx.set_source_rgba(1, 1, 1, 0.14)
    ctx.fill()
    r = 10 + 2.5 * math.sin(T * 5)
    ctx.arc(X0 + 9, 197, r, 0, 2 * math.pi)
    ctx.set_source_rgb(*LIME)
    ctx.fill()
    ctx.move_to(X0 + 34, 215)
    ctx.set_source_rgb(*WHITE)
    ctx.show_text(text)

def progress(ctx, active, fill_p, n):
    gap, y, h = 14, 268, 10
    seg = (920 - (n - 1) * gap) / n
    for i in range(n):
        x = X0 + i * (seg + gap)
        rrect(ctx, x, y, seg, h, 5)
        ctx.set_source_rgba(1, 1, 1, 0.14)
        ctx.fill()
        f = 1.0 if i < active else (ease_out_cubic(fill_p) if i == active else 0.0)
        if f > 0:
            rrect(ctx, x, y, seg * f, h, 5)
            ctx.set_source_rgb(*LIME)
            ctx.fill()

def draw_lines(ctx, lines, x, y0, size, lh, t, start, stagger, hl_words=()):
    """Titre mot par mot ; les mots de hl_words reçoivent un encadré vert.
    Plusieurs mots à encadrer ensemble : les relier par une espace insécable (\\u00a0)."""
    font(ctx, DISPLAY, size)
    widest = max(ctx.text_extents(line)[4] for line in lines) + size * 0.2
    if widest > MAXW:
        f = MAXW / widest
        size, lh = size * f, lh * f
        font(ctx, DISPLAY, size)
    space = ctx.text_extents(" ")[4] * 1.05
    cap = ctx.text_extents("H")
    k = 0
    for li, line in enumerate(lines):
        cx = x
        y = y0 + li * lh
        for word in line.split(" "):
            ws = start + k * stagger
            p = prog(t, ws, 0.28)
            if p > 0:
                xa = ctx.text_extents(word)[4]
                s = 0.72 + 0.28 * ease_out_back(p)
                a = clamp(p * 1.8)
                dy = (1 - ease_out_cubic(p)) * 46
                mx, my = cx + xa / 2, y - size * 0.36
                ctx.save()
                ctx.translate(mx, my + dy)
                ctx.scale(s, s)
                ctx.translate(-mx, -my)
                col = WHITE
                if word in hl_words:
                    hp = prog(t, ws + 0.12, 0.26)
                    if hp > 0:
                        pad = size * 0.09
                        rrect(ctx, cx - pad, y + cap[1] - pad, (xa + 2 * pad) * ease_out_cubic(hp),
                              cap[3] + 2 * pad, 14)
                        ctx.set_source_rgba(*LIME, a)
                        ctx.fill()
                        if hp > 0.35:
                            col = DARK
                ctx.move_to(cx, y)
                ctx.set_source_rgba(*col, a)
                ctx.show_text(word)
                ctx.restore()
            cx += ctx.text_extents(word)[4] + space
            k += 1

def wrap(ctx, text, maxw):
    words, lines, cur = text.split(), [], ""
    for w_ in words:
        test = (cur + " " + w_).strip()
        if ctx.text_extents(test)[4] <= maxw or not cur:
            cur = test
        else:
            lines.append(cur)
            cur = w_
    if cur:
        lines.append(cur)
    return lines

def sub_text(ctx, text, x, y, size, t, start, color=GREY):
    p = prog(t, start, 0.35)
    if p <= 0 or not text:
        return
    font(ctx, BODY, size, True)
    a = ease_out_cubic(p)
    dy = (1 - a) * 30
    for i, line in enumerate(wrap(ctx, text, MAXW)):
        ctx.move_to(x, y + i * size * 1.25 + dy)
        ctx.set_source_rgba(*color, a)
        ctx.show_text(line)

# ---------- icônes ----------
def icon(ctx, kind, cx, cy, t):
    p = prog(t, 0.15, 0.45)
    if p <= 0:
        return
    s = ease_out_back(p, 2.0)
    float_y = math.sin(t * 2.2) * 8
    ctx.save()
    ctx.translate(cx, cy + float_y)
    ctx.scale(s, s)
    ctx.arc(0, 0, 135, 0, 2 * math.pi)
    ctx.set_source_rgba(*LIME, 0.10)
    ctx.fill_preserve()
    ctx.set_source_rgba(*LIME, 0.45)
    ctx.set_line_width(3)
    ctx.stroke()
    ctx.set_source_rgb(*LIME)
    ctx.set_line_width(13)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    if kind == "target":
        for r in (72, 42):
            ctx.arc(0, 0, r, 0, 2 * math.pi)
            ctx.stroke()
        ctx.arc(0, 0, 12, 0, 2 * math.pi)
        ctx.fill()
        ctx.move_to(92, -92); ctx.line_to(14, -14); ctx.stroke()
        ctx.move_to(92, -92); ctx.line_to(92, -52)
        ctx.move_to(92, -92); ctx.line_to(52, -92); ctx.stroke()
    elif kind == "bars":
        rrect(ctx, -70, -80, 52, 150, 10); ctx.stroke()
        rrect(ctx, 18, 10, 52, 60, 10); ctx.fill()
        ctx.move_to(-95, 70); ctx.line_to(95, 70); ctx.stroke()
    elif kind == "book":
        ctx.move_to(0, -48)
        ctx.curve_to(-30, -66, -70, -66, -96, -54)
        ctx.line_to(-96, 58)
        ctx.curve_to(-70, 46, -30, 46, 0, 64)
        ctx.curve_to(30, 46, 70, 46, 96, 58)
        ctx.line_to(96, -54)
        ctx.curve_to(70, -66, 30, -66, 0, -48)
        ctx.close_path(); ctx.stroke()
        ctx.move_to(0, -48); ctx.line_to(0, 64); ctx.stroke()
    elif kind == "heart":
        ctx.move_to(0, 78)
        ctx.curve_to(-120, 0, -88, -96, 0, -46)
        ctx.curve_to(88, -96, 120, 0, 0, 78)
        ctx.close_path(); ctx.stroke()
        ctx.set_line_width(10)
        ctx.move_to(-110, 4); ctx.line_to(-34, 4); ctx.line_to(-14, -34)
        ctx.line_to(8, 40); ctx.line_to(28, 4); ctx.line_to(110, 4); ctx.stroke()
    elif kind == "mail":
        rrect(ctx, -92, -62, 184, 124, 14); ctx.stroke()
        ctx.move_to(-84, -52); ctx.line_to(0, 14); ctx.line_to(84, -52); ctx.stroke()
    elif kind == "pen":
        ctx.move_to(-82, 52); ctx.curve_to(-40, -70, 40, 70, 82, -52); ctx.stroke()
        ctx.set_line_width(6)
        ctx.move_to(-82, 52); ctx.line_to(-30, -60)
        ctx.move_to(82, -52); ctx.line_to(30, 60); ctx.stroke()
        for (x, y) in ((-82, 52), (82, -52)):
            ctx.rectangle(x - 14, y - 14, 28, 28); ctx.fill()
        for (x, y) in ((-30, -60), (30, 60)):
            ctx.arc(x, y, 11, 0, 2 * math.pi); ctx.fill()
    elif kind == "growth":
        ctx.move_to(-92, -80); ctx.line_to(-92, 76); ctx.line_to(92, 76); ctx.stroke()
        ctx.move_to(-62, 40); ctx.line_to(-18, 0); ctx.line_to(14, 26); ctx.line_to(76, -46); ctx.stroke()
        ctx.move_to(76, -46); ctx.line_to(40, -46)
        ctx.move_to(76, -46); ctx.line_to(76, -10); ctx.stroke()
    elif kind == "copy":
        rrect(ctx, -70, -88, 140, 176, 16); ctx.stroke()
        ctx.set_line_width(10)
        for y in (-44, -8, 28):
            ctx.move_to(-38, y); ctx.line_to(38 if y < 28 else 8, y)
        ctx.stroke()
    elif kind == "code":
        ctx.move_to(-40, -56); ctx.line_to(-92, 0); ctx.line_to(-40, 56)
        ctx.move_to(40, -56); ctx.line_to(92, 0); ctx.line_to(40, 56)
        ctx.move_to(18, -70); ctx.line_to(-18, 70); ctx.stroke()
    elif kind == "star":
        for k in range(10):
            ang = -math.pi / 2 + k * math.pi / 5
            r = 92 if k % 2 == 0 else 40
            (ctx.move_to if k == 0 else ctx.line_to)(r * math.cos(ang), r * math.sin(ang) + 6)
        ctx.close_path(); ctx.stroke()
    ctx.restore()

# ---------- scènes ----------
def load_spec(path):
    global SPEC, SCENES, PACE, LIME, VIOLET, BG
    with open(path, encoding="utf-8") as f:
        SPEC = json.load(f)
    theme = SPEC.get("theme")
    if theme not in THEMES:
        digits = "".join(ch for ch in os.path.basename(path) if ch.isdigit())
        theme = THEME_ORDER[int(digits or 0) % len(THEME_ORDER)]
    LIME, VIOLET, BG = THEMES[theme]
    PACE = SPEC.get("pace", PACE)
    n = len(SPEC["items"])
    item_dur = SPEC.get("item_seconds", 4.0 if n <= 4 else 3.2)
    SCENES = [("hook", SPEC["hook"].get("seconds", 2.6) * PACE)] + \
             [("item%d" % i, item_dur * PACE) for i in range(n)] + \
             [("cta", SPEC["cta"].get("seconds", 4.2) * PACE)]
    print("Palette :", theme, "| rythme :", PACE)

def scene_start(idx):
    return sum(d for _, d in SCENES[:idx])

def content(ctx, name, t, dur):
    n = len(SPEC["items"])
    if name == "hook":
        h = SPEC["hook"]
        draw_lines(ctx, h["lines"], X0, 820, 178, 172, t, 0.05, 0.11, hl_words=h.get("hl", []))
        sub_text(ctx, h.get("sub", ""), X0, 1250, 54, t, 1.3, WHITE)
        p = prog(t, 1.75, 0.3)
        if p > 0:
            font(ctx, BODY, 54, True)
            bounce = math.sin(t * 9) * 8 * p
            ctx.move_to(X0, 1350 + bounce)
            ctx.set_source_rgba(*LIME, ease_out_cubic(p))
            ctx.show_text("Watch till #%d  ↓" % n)
        return
    if name.startswith("item"):
        i = int(name[4:])
        it = SPEC["items"][i]
        progress(ctx, i, prog(t, 0.0, 0.45), n)
        p = prog(t, 0.05, 0.3)
        font(ctx, BODY, 40, True)
        ctx.move_to(X0, 452)
        ctx.set_source_rgba(*LIME, ease_out_cubic(p))
        ctx.show_text("%s %d OF %d" % (SPEC.get("label", "TIP"), i + 1, n))
        pn = ease_out_cubic(prog(t, 0.0, 0.38))
        font(ctx, DISPLAY, 380)
        ctx.save()
        ctx.move_to(X0 - (1 - pn) * 260, 850)
        ctx.text_path("%02d" % (i + 1))
        ctx.set_source_rgba(*LIME, 0.08 * pn)
        ctx.fill_preserve()
        ctx.set_source_rgba(*LIME, pn)
        ctx.set_line_width(6)
        ctx.stroke()
        ctx.restore()
        icon(ctx, it.get("icon", "target"), 760, 680, t)
        draw_lines(ctx, it["lines"], X0, 1065, 138, 138, t, 0.35, 0.09, hl_words=it.get("hl", []))
        sub_text(ctx, it.get("sub", ""), X0, 1065 + 138 * (len(it["lines"]) - 1) + 120, 52, t, 1.0)
        return
    if name == "cta":
        c = SPEC["cta"]
        progress(ctx, n, 0, n)
        draw_lines(ctx, c["lines"], X0, 620, 150, 148, t, 0.05, 0.1, hl_words=c.get("hl", []))
        sub_text(ctx, c.get("prompt", "Comment the number"), X0, 1022, 50, t, 0.75, WHITE)
        size = min(110, (MAXW - (n - 1) * 20) / n)
        for k in range(n):
            pk = prog(t, 0.9 + k * 0.07, 0.3)
            if pk <= 0:
                continue
            s = ease_out_back(pk, 2.2)
            x = X0 + k * (size + 20) + size / 2
            y = 1118
            ctx.save()
            ctx.translate(x, y)
            ctx.scale(s, s)
            rrect(ctx, -size / 2, -size / 2, size, size, 22)
            ctx.set_source_rgba(*LIME, 0.12)
            ctx.fill_preserve()
            ctx.set_source_rgb(*LIME)
            ctx.set_line_width(4)
            ctx.stroke()
            font(ctx, DISPLAY, size * 0.64)
            ext = ctx.text_extents(str(k + 1))
            ctx.move_to(-ext[4] / 2, size * 0.23)
            ctx.set_source_rgb(*WHITE)
            ctx.show_text(str(k + 1))
            ctx.restore()
        card = SPEC["card"]
        pl = prog(t, 1.45, 0.4)
        if pl > 0:
            a = ease_out_cubic(pl)
            sc = 0.85 + 0.15 * ease_out_back(pl, 1.8)
            pulse = 1 + 0.025 * math.sin((t - 1.9) * 6.0) if t > 1.9 else 1
            cx, cy = X0 + 410, 1340
            ctx.save()
            ctx.translate(cx, cy)
            ctx.scale(sc * pulse, sc * pulse)
            ctx.translate(-cx, -cy)
            rrect(ctx, X0 - 4, 1222, 820, 236, 36)
            ctx.set_source_rgba(*LIME, a)
            ctx.fill()
            font(ctx, BODY, 30, True)
            ctx.move_to(X0 + 36, 1272)
            ctx.set_source_rgba(*DARK, a * 0.7)
            ctx.show_text(card.get("kicker", "LINK IN BIO"))
            mention = card.get("mention", "")
            if mention:
                # Mention publicitaire (« Ad ») : pastille sombre en haut à droite de la carte,
                # hors de la colonne des boutons TikTok (x > 930).
                font(ctx, BODY, 38, True)
                tw = ctx.text_extents(mention)[4]
                bx = X0 - 4 + 820 - 28 - (tw + 36)
                rrect(ctx, bx, 1238, tw + 36, 54, 27)
                ctx.set_source_rgba(*DARK, a * 0.85)
                ctx.fill()
                ctx.move_to(bx + 18, 1278)
                ctx.set_source_rgba(*LIME, a)
                ctx.show_text(mention)
            font(ctx, BODY, 36, True)
            ctx.move_to(X0 + 36, 1316)
            ctx.set_source_rgba(*DARK, a * 0.9)
            ctx.show_text(card.get("line", ""))
            font(ctx, DISPLAY, 124)
            ctx.move_to(X0 + 32, 1436)
            ctx.set_source_rgba(*DARK, a)
            ctx.show_text(card["domain"])
            ctx.restore()

def render_cover(safe=False):
    """Miniature : l'accroche entière, le nombre d'éléments et le domaine, dans la zone
    que TikTok garde visible dans la grille du profil (format 3:4 centré)."""
    n = len(SPEC["items"])
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    background(ctx, 1.0)
    h = SPEC["hook"]
    draw_lines(ctx, h["lines"], X0, 760, 178, 172, 99, 0, 0, hl_words=h.get("hl", []))
    font(ctx, DISPLAY, 92)
    badge = "%d %sS" % (n, SPEC.get("label", "TIP"))
    xa = ctx.text_extents(badge)[4]
    rrect(ctx, X0 - 4, 1188, xa + 64, 124, 30)
    ctx.set_source_rgb(*LIME)
    ctx.set_line_width(6)
    ctx.stroke()
    ctx.move_to(X0 + 28, 1286)
    ctx.set_source_rgb(*LIME)
    ctx.show_text(badge)
    font(ctx, BODY, 50, True)
    dom = SPEC["card"]["domain"]
    xd = ctx.text_extents(dom)[4]
    rrect(ctx, X0 - 4, 1380, xd + 80, 84, 42)
    ctx.set_source_rgba(1, 1, 1, 0.14)
    ctx.fill()
    ctx.arc(X0 + 26, 1422, 11, 0, 2 * math.pi)
    ctx.set_source_rgb(*LIME)
    ctx.fill()
    ctx.move_to(X0 + 52, 1440)
    ctx.set_source_rgb(*WHITE)
    ctx.show_text(dom)
    ctx.set_source_surface(GRAIN, 0, 0)
    ctx.paint()
    if safe:   # zone visible dans la grille du profil
        ctx.set_source_rgba(1, 0, 0, 0.35)
        ctx.rectangle(0, 0, W, 240); ctx.fill()
        ctx.rectangle(0, 1680, W, H - 1680); ctx.fill()
    surf.flush()
    return surf

def render_frame(idx, t, safe=False):
    name, dur = SCENES[idx]
    T = scene_start(idx) + t
    t, dur = t / PACE, dur / PACE      # ralenti : toutes les animations suivent le rythme choisi
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    background(ctx, T)
    punch = 1 + 0.06 * (1 - ease_out_cubic(prog(t, 0, 0.22)))   # petit zoom à chaque changement de scène
    drift = 1 + 0.02 * (t / dur)                                  # lent zoom avant
    s = punch * drift
    ctx.save()
    ctx.translate(W / 2, H * 0.45)
    ctx.scale(s, s)
    ctx.translate(-W / 2, -H * 0.45)
    content(ctx, name, t, dur)
    ctx.restore()
    watermark(ctx, T)
    flash = 0.18 * (1 - prog(t, 0, 0.13)) if idx > 0 else 0
    if flash > 0:
        ctx.set_source_rgba(1, 1, 1, flash)
        ctx.paint()
    ctx.set_source_surface(GRAIN, 0, 0)
    ctx.paint()
    if safe:
        ctx.set_source_rgba(1, 0, 0, 0.35)
        ctx.rectangle(0, 0, W, 150); ctx.fill()
        ctx.rectangle(0, 1500, W, H - 1500); ctx.fill()
        ctx.rectangle(930, 950, W - 930, 550); ctx.fill()
    surf.flush()
    return surf

def render_scene(idx, out):
    name, dur = SCENES[idx]
    n = int(round(dur * FPS))
    tmp = out[:-4] + ".tmp.mp4"
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
           "-pix_fmt", "yuv420p", "-r", str(FPS), tmp]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for f in range(n):
        p.stdin.write(bytes(render_frame(idx, f / FPS).get_data()))
    p.stdin.close()
    if p.wait() == 0:
        os.replace(tmp, out)
    else:
        sys.exit("ffmpeg a échoué sur la scène %d" % idx)

def render_all(source, out):
    # Miniature : enregistrée à part (.png) et placée en toute première image de la vidéo (0,2 s).
    cover = render_cover()
    cover.write_to_png(out[:-4] + "_miniature.png")
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
           "-pix_fmt", "yuv420p", "-r", str(FPS), "scene_cover.mp4"]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    data = bytes(cover.get_data())
    for _ in range(6):
        p.stdin.write(data)
    p.stdin.close()
    if p.wait() != 0:
        sys.exit("ffmpeg a échoué sur la miniature")
    parts = ["scene_cover.mp4"]
    for i in range(len(SCENES)):
        part = "scene_%d.mp4" % i
        print("Scène %d / %d" % (i + 1, len(SCENES)))
        render_scene(i, part)
        parts.append(part)
    with open("scenes.txt", "w") as f:
        f.writelines("file '%s'\n" % p for p in parts)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", "scenes.txt",
                    "-c", "copy", "video_sans_son.mp4"], check=True)
    total = sum(d for _, d in SCENES) + 6 / FPS
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-stream_loop", "-1", "-i", source, "-vn", "-t", str(total),
                    "-af", "afade=t=in:st=0:d=0.2,afade=t=out:st=%.2f:d=1.0" % (total - 1.0),
                    "-c:a", "aac", "-b:a", "192k", "son.m4a"], check=True)
    tmp = out[:-4] + ".tmp.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", "video_sans_son.mp4", "-i", "son.m4a",
                    "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-shortest",
                    "-movflags", "+faststart", tmp], check=True)
    os.replace(tmp, out)
    print("Vidéo prête :", out)

if __name__ == "__main__":
    mode = sys.argv[1]
    load_spec(sys.argv[2])
    if mode == "all":
        render_all(sys.argv[3], sys.argv[4])
    elif mode == "preview":
        idx, t, out = int(sys.argv[3]), float(sys.argv[4]), sys.argv[5]
        render_frame(idx, t, safe=len(sys.argv) > 6).write_to_png(out)
    elif mode == "cover":
        render_cover(safe=len(sys.argv) > 4).write_to_png(sys.argv[3])
