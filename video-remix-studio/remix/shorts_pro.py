"""Premium short Reel (1080x1920): Tal on camera, story scenes, kinetic captions.

Differences from remix.shorts (Tal: "it must not look like a generic Claude video"):
- Tal's avatar is a large framed shot (not a small circle) at the opening and the closing question.
- Animated background: drifting navy/gold light and a faint finance grid.
- Story scenes timed to the narration: an email card that reveals the hidden instruction,
  a controls checklist that ticks off as each control is said, plus headline chips between them.
- Captions word-by-word: the word being spoken lights up gold.
- Gold progress bar, branded outro with a spoken sign-off.

python -m remix.shorts_pro spec.json
spec: audio, script, lang, out, title, tag, headlines [[label, trigger]], avatars [{file, start}],
      scenes [{type: email|checklist, from, to, ...}]  (from/to are trigger words, matched in order)
"""
from __future__ import annotations
import json, math, re, subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

from .reel import aligned_words
from .shorts import W, H, FPS, NAVY1, NAVY2, GOLD, WHITE, _font, _dur, _logo

LEAD, OUTRO = 0.3, 2.8
HERO = (900, 90, 250)          # size, x, y of Tal's framed shot (set per hero style)

# Each video gets its own look (Tal: "not everything should look the same").
THEMES = {
    "navy":  {"bg": ((8, 20, 52), (20, 52, 110)), "acc": (232, 181, 74), "txt": (255, 255, 255), "on_acc": (8, 20, 52),
              "cap_bg": (5, 14, 38, 235), "cap_txt": (255, 255, 255), "cap_hl": (232, 181, 74), "grid": (255, 255, 255, 10),
              "blobs": [(40, 90, 200), (232, 181, 74), (60, 140, 230)]},
    "paper": {"bg": ((247, 243, 235), (232, 226, 213)), "acc": (25, 70, 160), "txt": (18, 28, 58), "on_acc": (255, 255, 255),
              "cap_bg": (18, 28, 58, 240), "cap_txt": (255, 255, 255), "cap_hl": (240, 190, 80), "grid": (20, 40, 90, 14),
              "blobs": [(232, 181, 74), (120, 160, 230), (240, 210, 150)]},
    "ink":   {"bg": ((10, 10, 16), (30, 22, 48)), "acc": (40, 205, 255), "txt": (255, 255, 255), "on_acc": (8, 10, 20),
              "cap_bg": None, "cap_txt": (255, 255, 255), "cap_hl": (40, 205, 255), "grid": (255, 255, 255, 7),
              "blobs": [(120, 60, 220), (40, 205, 255), (232, 181, 74)]},
}
TH = THEMES["navy"]
HEROS = {"rounded": (900, 90, 250), "circle": (720, 180, 500), "full": (1080, 0, 230)}


def use_theme(name, hero):
    global TH, GOLD, WHITE, NAVY1, HERO
    TH = THEMES[name]
    GOLD, WHITE, NAVY1 = TH["acc"], TH["txt"], TH["on_acc"]
    HERO = HEROS[hero]
CAP_Y = 1600
RED = (226, 76, 76)
GREEN = (72, 190, 120)


_HEB = re.compile(r"[\u0590-\u05FF]")


def _dr(text):
    return "rtl" if _HEB.search(text) else None


def T(d, xy, text, **kw):
    """draw text with RTL direction for Hebrew (raqm)"""
    d.text(xy, text, direction=_dr(text), **kw)


def TL(d, text, f):
    return d.textlength(text, font=f, direction=_dr(text))


def _find(words, trig, after=0.0):
    for w, s, e in words:
        if s >= after and trig.lower() in w.lower():
            return s
    return None


def _blob(r, color):
    pad = r
    im = Image.new("RGBA", (2 * r + 2 * pad, 2 * r + 2 * pad), color + (0,))
    ImageDraw.Draw(im).ellipse((pad, pad, pad + 2 * r, pad + 2 * r), fill=color + (80,))
    return im.filter(ImageFilter.GaussianBlur(r // 2))


def _base():
    bg = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(bg)
    c1, c2 = TH["bg"]
    for y in range(H):
        t = y / H
        d.line([(0, y), (W, y)], fill=tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3)))
    g = Image.new("RGBA", (W, H), (0, 0, 0, 0)); gd = ImageDraw.Draw(g)
    for x in range(0, W, 90):
        gd.line([(x, 0), (x, H)], fill=TH["grid"], width=1)
    for y in range(0, H, 90):
        gd.line([(0, y), (W, y)], fill=TH["grid"], width=1)
    return Image.alpha_composite(bg.convert("RGBA"), g)


def _rounded_mask(size, r):
    m = Image.new("L", (size, size), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, size - 1, size - 1), r, fill=255)
    return m


def _ease(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def _email(layer, t, s0, words, sc):
    """Email card sliding in; the hidden instruction is revealed in red at its trigger word."""
    d = ImageDraw.Draw(layer)
    k = _ease((t - s0) / 0.5)
    x0, y0, w, h = 90, int(330 + (1 - k) * 120), 900, 980
    a = int(255 * k)
    d.rounded_rectangle((x0, y0, x0 + w, y0 + h), 36, fill=(248, 248, 250, a))
    d.rounded_rectangle((x0, y0, x0 + w, y0 + 110), 36, fill=(232, 236, 244, a))
    d.rectangle((x0, y0 + 70, x0 + w, y0 + 110), fill=(232, 236, 244, a))
    for i, c in enumerate([(236, 95, 90), (240, 190, 70), (90, 200, 110)]):
        d.ellipse((x0 + 40 + i * 44, y0 + 40, x0 + 68 + i * 44, y0 + 68), fill=c + (a,))
    f1, f2, f3 = _font(40), _font(52), _font(40)
    d.text((x0 + 60, y0 + 160), sc.get("sender", "From: Finance team"), font=f1, fill=(110, 118, 135, a))
    d.text((x0 + 60, y0 + 230), sc.get("subject", ""), font=f2, fill=(20, 30, 55, a))
    for i in range(4):
        d.rounded_rectangle((x0 + 60, y0 + 340 + i * 62, x0 + w - 60 - (i % 2) * 180, y0 + 372 + i * 62), 12,
                            fill=(214, 218, 228, a))
    rev = _find(words, sc.get("reveal", "hidden"), s0)
    if rev is not None and t >= rev:
        kr = _ease((t - rev) / 0.4)
        ry = y0 + 640
        d.rounded_rectangle((x0 + 40, ry, x0 + w - 40, ry + 260), 22, fill=(255, 235, 235, int(255 * kr)),
                            outline=RED + (int(255 * kr),), width=5)
        d.text((x0 + 70, ry + 30), "HIDDEN INSTRUCTION", font=_font(34), fill=RED + (int(255 * kr),))
        for i, line in enumerate(sc.get("hidden", [])):
            d.text((x0 + 70, ry + 90 + i * 54), line, font=f3, fill=(120, 20, 20, int(255 * kr)))


def _checklist(layer, t, s0, words, sc):
    d = ImageDraw.Draw(layer)
    k = _ease((t - s0) / 0.5)
    T(d, (W // 2, 430), sc.get("title", ""), font=_font(64), anchor="mm", fill=GOLD + (int(255 * k),))
    n = len(sc["items"]); gap = min(230, 860 // n); bh = min(180, gap - 36)
    rtl = bool(_HEB.search(sc.get("title", "") + "".join(i[0] for i in sc["items"])))
    prev = s0
    for i, it in enumerate(sc["items"]):
        label, trig = it[0], it[1]
        bad = len(it) > 2 and it[2] == "bad"
        ts = _find(words, trig, prev)
        if ts is None:
            continue
        prev = ts
        if t < ts - 0.15:
            continue
        ki = _ease((t - ts + 0.15) / 0.45)
        al = int(255 * ki)
        y = 560 + i * gap
        x = int(90 + (1 - ki) * (-60 if rtl else 60))
        col = RED if bad else GREEN
        d.rounded_rectangle((x, y, x + 900, y + bh), 32, fill=(255, 255, 255, int(30 * ki)),
                            outline=(RED if bad else GOLD) + (al,), width=4)
        cx = x + 900 - 80 if rtl else x + 80
        cy = y + bh // 2
        d.ellipse((cx - 40, cy - 40, cx + 40, cy + 40), fill=col + (al,))
        if bad:
            d.line([(cx - 16, cy - 16), (cx + 16, cy + 16)], fill=(255, 255, 255, al), width=9)
            d.line([(cx - 16, cy + 16), (cx + 16, cy - 16)], fill=(255, 255, 255, al), width=9)
        else:
            d.line([(cx - 20, cy + 2), (cx - 4, cy + 20), (cx + 24, cy - 20)], fill=(255, 255, 255, al), width=9)
        fs = 52
        while TL(d, label, _font(fs)) > 700 and fs > 34:
            fs -= 2
        if rtl:
            T(d, (x + 900 - 150, cy), label, font=_font(fs), anchor="rm", fill=WHITE + (al,))
        else:
            T(d, (x + 160, cy), label, font=_font(fs), anchor="lm", fill=WHITE + (al,))


def _chat(layer, t, s0, words, sc):
    """Chat window: messages stack up; at the reveal word the oldest ones fade out of the window."""
    d = ImageDraw.Draw(layer)
    k = _ease((t - s0) / 0.4)
    x0, y0, w, h = 90, 330, 900, 1060
    d.rounded_rectangle((x0, y0, x0 + w, y0 + h), 40, fill=(12, 26, 62, int(235 * k)), outline=GOLD + (int(200 * k),), width=4)
    T(d, (x0 + w // 2, y0 + 60), sc.get("title", ""), font=_font(44), anchor="mm", fill=GOLD + (int(255 * k),))
    msgs = sc["messages"]
    rev = _find(words, sc.get("reveal", ""), s0) if sc.get("reveal") else None
    end = rev or _find(words, sc["to"], s0) or (s0 + 10)
    late = sc.get("after_reveal", 0)          # last messages appear only after the old ones are gone
    step = max(0.5, (end - s0) / (len(msgs) - late + 0.5))
    gone = sc.get("forget", 2)
    y = y0 + 140
    for i, (text, side) in enumerate(msgs):
        ti = s0 + 0.3 + i * step
        if rev is not None and i >= len(msgs) - late:
            ti = rev + 1.0 + (i - (len(msgs) - late)) * 0.8
        if t < ti:
            break
        a = _ease((t - ti) / 0.35)
        if rev is not None and t >= rev and i < gone:
            a *= max(0.0, 1 - (t - rev) / 0.8)
            if a <= 0.02:
                y += 124 * max(0.0, 1 - (t - rev - 0.8) / 0.5)
                continue
        f = _font(40)
        tw = min(TL(d, text, f), 640)
        bw = tw + 60
        bx = x0 + w - 50 - bw if side == "me" else x0 + 50
        fill = (232, 181, 74, int(255 * a)) if side == "me" else (255, 255, 255, int(235 * a))
        d.rounded_rectangle((bx, y, bx + bw, y + 96), 30, fill=fill)
        T(d, (bx + bw / 2, y + 48), text, font=f, anchor="mm", fill=(15, 25, 50, int(255 * a)))
        y += 124
    if rev is not None and t >= rev:
        a = _ease((t - rev) / 0.5)
        T(d, (x0 + w // 2, y0 + h - 70), sc.get("forget_label", ""), font=_font(46), anchor="mm", fill=RED + (int(255 * a),))


def _chips(layer, t, ts, heads):
    """Current headline big in the middle, the previous ones stacked small above it."""
    d = ImageDraw.Draw(layer)
    done = [h for h in heads if h[1] <= ts]
    if not done:
        return
    cur = done[-1]
    k = _ease((ts - cur[1]) / 0.35)
    for j, h in enumerate(reversed(done[-4:-1])):
        y = 760 - (j + 1) * 130
        f = _font(44)
        tw = TL(d, h[0], f)
        d.rounded_rectangle((W / 2 - tw / 2 - 30, y - 42, W / 2 + tw / 2 + 30, y + 42), 42,
                            outline=GOLD + (150 - j * 40,), width=3)
        T(d, (W // 2, y), h[0], font=f, anchor="mm", fill=(255, 255, 255, 180 - j * 45))
    f = _font(int(60 + 16 * k))
    tw = TL(d, cur[0], f)
    y = 900
    d.rounded_rectangle((W / 2 - tw / 2 - 44, y - 70, W / 2 + tw / 2 + 44, y + 70), 70, fill=GOLD + (int(255 * k),))
    T(d, (W // 2, y), cur[0], font=f, anchor="mm", fill=NAVY1)


def _wall(layer, t, items, strong, tag):
    """headline_wall: two staggered columns of headline cards drifting upward."""
    d = ImageDraw.Draw(layer)
    a = 120 if strong else 55
    ch, gap = 190, 40
    f, ft = _font(40), _font(26)
    for col in range(2):
        off = (t * (26 + col * 8) + col * 110) % (len(items) * (ch + gap))
        for r in range(-1, len(items) + 9):
            y = 120 + r * (ch + gap) - off
            if y < -ch or y > H:
                continue
            txt = items[(r + col * 3) % len(items)]
            x0 = 40 + col * 520
            d.rounded_rectangle((x0, y, x0 + 480, y + ch), 22, fill=TH["txt"] + (a // 6,), outline=TH["txt"] + (a // 3,), width=2)
            d.rectangle((x0 + 26, y + 26, x0 + 120, y + 52), fill=GOLD + (a,))
            T(d, (x0 + 30, y + 39), tag, font=ft, anchor="lm", fill=NAVY1 + (a + 40,))
            words_ = txt.split(); lines, cur = [], ""
            for w in words_:
                if TL(d, (cur + " " + w).strip(), f) > 420:
                    lines.append(cur); cur = w
                else:
                    cur = (cur + " " + w).strip()
            lines.append(cur)
            for li, ln in enumerate(lines[:2]):
                rtl = bool(_HEB.search(ln))
                T(d, (x0 + 450 if rtl else x0 + 30, y + 95 + li * 50), ln, font=f, anchor="rm" if rtl else "lm", fill=TH["txt"] + (a + 60,))


def _ticker(layer, t, items, strong):
    """ticker: rows of big outlined headlines scrolling in alternating directions."""
    d = ImageDraw.Draw(layer)
    f = _font(110)
    a = 90 if strong else 40
    for r in range(7):
        y = 330 + r * 190
        txt = "   •   ".join(items[(r + k) % len(items)] for k in range(4))
        tw = TL(d, txt, f)
        sp = 70 + r * 9
        x = -((t * sp) % tw) if r % 2 == 0 else ((t * sp) % tw) - tw
        for rep in range(3):
            T(d, (x + rep * tw, y), txt, font=f, anchor="lm", fill=(0, 0, 0, 0), stroke_width=2, stroke_fill=TH["txt"] + (a,))


def _orbit(layer, t, items, strong, active=None, center=(540, 860)):
    """orbit: rings around a center, keyword chips travelling on them."""
    d = ImageDraw.Draw(layer)
    cx, cy = center
    a = 255 if strong else 90
    for R, w in ((400, 3), (500, 2), (600, 2)):
        d.ellipse((cx - R, cy - R, cx + R, cy + R), outline=GOLD + (int(a * 0.5),), width=w)
    for k in range(3):
        R = (400, 500, 600)[k]; ang = t * (0.5 - k * 0.12) + k
        d.ellipse((cx + R * math.cos(ang) - 9, cy + R * math.sin(ang) - 9, cx + R * math.cos(ang) + 9, cy + R * math.sin(ang) + 9), fill=GOLD + (a,))
    n = len(items)
    for i, label in enumerate(items):
        R = (500, 600)[i % 2]
        ang = 2 * math.pi * i / n + t * (0.16 if i % 2 else -0.12)
        x, y = cx + R * math.cos(ang), cy + R * math.sin(ang) * 0.92
        on = label == active
        f = _font(48 if on else 38)
        tw = TL(d, label, f)
        d.rounded_rectangle((x - tw / 2 - 26, y - 40, x + tw / 2 + 26, y + 40), 40,
                            fill=(GOLD + (a,)) if on else (TH["bg"][0] + (int(a * 0.9),)), outline=GOLD + (a,), width=3)
        T(d, (x, y), label, font=f, anchor="mm", fill=(NAVY1 if on else TH["txt"]) + (a,))


def _stat(layer, t, s0, words, sc):
    d = ImageDraw.Draw(layer)
    k = _ease((t - s0) / 1.2)
    v = sc["value"]
    num = int(round(float(re.sub(r"[^0-9.]", "", v)) * k))
    shown = re.sub(r"[0-9.]+", str(num), v)
    T(d, (W // 2, 820), shown, font=_font(300), anchor="mm", fill=GOLD + (int(255 * min(1, k * 2)),))
    T(d, (W // 2, 1060), sc.get("label", ""), font=_font(60), anchor="mm", fill=TH["txt"] + (int(255 * k),))


def _caption(img, t, words):
    """Up to 4 words; the spoken one is gold."""
    cur = [i for i, (w, s, e) in enumerate(words) if s <= t]
    if not cur or t > words[cur[-1]][2] + 0.6:
        return
    i = cur[-1]
    # chunks of up to 4 words that never cross a sentence end
    st, j = 0, 0
    while True:
        end = j
        while end < len(words) and end - j < 4:
            end += 1
            if re.search(r"[.!?]$", words[end - 1][0]):
                break
        if j <= i < end:
            st, chunk = j, words[j:end]
            break
        j = end
    d = ImageDraw.Draw(img)
    fs = 68 if TH["cap_bg"] else 80
    while True:
        f = _font(fs)
        tot = sum(TL(d, re.sub(r"[.,!?:;'\"]", "", w[0]), f) for w in chunk) + d.textlength(" ", font=f) * (len(chunk) - 1)
        if tot <= W - 160 or fs <= 44:
            break
        fs -= 4
    clean = [re.sub(r"[.,!?:;'\"]", "", w[0]) for w in chunk]
    sp = d.textlength(" ", font=f)
    widths = [TL(d, c, f) for c in clean]
    total = sum(widths) + sp * (len(clean) - 1)
    pad = 36
    if TH["cap_bg"]:
        d.rounded_rectangle((W / 2 - total / 2 - pad, CAP_Y - 70, W / 2 + total / 2 + pad, CAP_Y + 70), 36,
                            fill=TH["cap_bg"])
    kw = {} if TH["cap_bg"] else {"stroke_width": 6, "stroke_fill": (0, 0, 0)}
    rtl = any(_HEB.search(c) for c in clean)
    x = W / 2 + total / 2 if rtl else W / 2 - total / 2
    for j, c in enumerate(clean):
        col = TH["cap_hl"] if st + j == i else TH["cap_txt"]
        if rtl:
            T(d, (x, CAP_Y), c, font=f, anchor="rm", fill=col, **kw)
            x -= widths[j] + sp
        else:
            d.text((x, CAP_Y), c, font=f, anchor="lm", fill=col, **kw)
            x += widths[j] + sp


def render(spec, words, total, pipe, av_windows):
    base = _base()
    bc = TH["blobs"]
    blobs = [(_blob(420, bc[0]), 0.11, 0.0), (_blob(360, bc[1]), 0.07, 2.0), (_blob(300, bc[2]), 0.09, 4.0)]
    design = spec.get("design", "headline_wall")
    items = spec.get("wall") or [h[0] for h in spec.get("headlines", [])]
    logo_s, logo_big = _logo(260), _logo(780)
    heads = []
    for label, trig in spec.get("headlines", []):
        s = _find(words, trig)
        if s is not None:
            heads.append((label, s))
    scenes = []
    for sc in spec.get("scenes", []):
        a = _find(words, sc["from"]); b = _find(words, sc["to"], a or 0)
        if a is not None and b is not None:
            scenes.append((a - 0.1, b + 0.6, sc))
    speech_end = LEAD + words[-1][2] + 0.35
    size, hx, hy = HERO
    cta = spec.get("cta", "Join the AI Finance community")
    for n in range(int(total * FPS)):
        t = n / FPS
        ts = t - LEAD
        img = base.copy()
        for bi, (b, sp, ph) in enumerate(blobs):
            cx = W / 2 + math.sin(t * sp * 2 * math.pi / 3 + ph) * 380
            cy = H / 2 + math.cos(t * sp * 2 * math.pi / 4 + ph * 1.3) * 650
            img.alpha_composite(b, (int(cx - b.width / 2), int(cy - b.height / 2)))
        if t >= speech_end:
            k = _ease((t - speech_end) / 0.6)
            lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
            lg = logo_big.copy(); lg.putalpha(lg.getchannel("A").point(lambda v: int(v * k)))
            lay.alpha_composite(lg, ((W - lg.width) // 2, (H - lg.height) // 2 - 90))
            y0 = (H + logo_big.height) // 2 - 20
            half = int(270 * k)
            d.line([(W // 2 - half, y0), (W // 2 + half, y0)], fill=GOLD, width=5)
            fs = 66
            while TL(d, cta, _font(fs)) > W - 140:
                fs -= 2
            T(d, (W // 2, y0 + 90), cta, font=_font(fs), anchor="mm", fill=GOLD + (int(255 * k),))
            img.alpha_composite(lay)
            pipe.write(img.convert("RGB").tobytes()); continue
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
        in_hero = any(a0 - 0.15 <= t <= a1 + 0.15 for a0, a1 in av_windows)
        sc = None if in_hero else next((s for s in scenes if s[0] <= ts <= s[1]), None)
        idle = not in_hero and sc is None
        done = [h for h in heads if h[1] <= ts]
        active = done[-1][0] if done else None
        if design == "headline_wall":
            _wall(lay, t, items, idle, spec.get("wall_tag", "AI"))
        elif design == "ticker":
            _ticker(lay, t, items, idle)
        elif design == "orbit":
            _orbit(lay, t, items, idle or in_hero, active if idle else None)
        img.alpha_composite(lay)
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
        lay.alpha_composite(logo_s, (60, 70))
        if in_hero:
            hs = spec.get("hero", "rounded")
            if hs == "circle":
                d.ellipse((hx - 14, hy - 14, hx + size + 14, hy + size + 14), fill=TH["bg"][0], outline=GOLD, width=10)
            elif hs == "full":
                d.rectangle((0, hy + size, W, hy + size + 10), fill=GOLD)
            else:
                d.rounded_rectangle((hx - 12, hy - 12, hx + size + 12, hy + size + 12), 56, outline=GOLD, width=8)
            nm, rl = spec.get("name", "Tal Wallenstein, CPA"), spec.get("role", "Co-founder, AI Finance")
            ny = hy + size + (90 if hs == "circle" else 60)
            # solid plate under name/role so the wall cards / orbit chips never run through the text
            pw = max(d.textlength(nm, font=_font(50)), d.textlength(rl, font=_font(40))) + 70
            if hs == "circle":
                px0 = W // 2 - pw / 2; py0 = ny - 42
            elif spec["lang"] == "he":
                px1 = min(W - 60, hx + size - 40) + 30; px0 = px1 - pw; py0 = ny - 16
            else:
                px0 = max(60, hx + 40) - 30; py0 = ny - 16
            d.rounded_rectangle((px0, py0, px0 + pw, py0 + 134), 28, fill=TH["bg"][0] + (235,))
            if hs == "circle":
                T(d, (W // 2, ny), nm, font=_font(50), anchor="mm", fill=WHITE)
                T(d, (W // 2, ny + 62), rl, font=_font(40), anchor="mm", fill=GOLD)
            elif spec["lang"] == "he":
                T(d, (min(W - 60, hx + size - 40), ny), nm, font=_font(46), anchor="ra", fill=WHITE)
                T(d, (min(W - 60, hx + size - 40), ny + 60), rl, font=_font(38), anchor="ra", fill=GOLD)
            else:
                d.text((max(60, hx + 40), ny), nm, font=_font(46), fill=WHITE)
                d.text((max(60, hx + 40), ny + 60), rl, font=_font(38), fill=GOLD)
        else:
            if sc and sc[2]["type"] == "email":
                _email(lay, ts, sc[0], words, sc[2])
            elif sc and sc[2]["type"] == "chat":
                _chat(lay, ts, sc[0], words, sc[2])
            elif sc and sc[2]["type"] == "checklist":
                _checklist(lay, ts, sc[0], words, sc[2])
            elif sc and sc[2]["type"] == "stat":
                _stat(lay, ts, sc[0], words, sc[2])
            elif design == "orbit":
                if active:
                    k = _ease((ts - done[-1][1]) / 0.35)
                    T(d, (540, 860), active, font=_font(int(56 + 12 * k)), anchor="mm", fill=GOLD)
            else:
                _chips(lay, t, ts, heads)
        img.alpha_composite(lay)
        _caption(img, ts, words)
        pd = ImageDraw.Draw(img)
        pd.rectangle((0, 0, int(W * min(1, t / speech_end)), 10), fill=GOLD)
        pipe.write(img.convert("RGB").tobytes())


def build(spec):
    use_theme(spec.get("theme", "navy"), spec.get("hero", "rounded"))
    base = Path(spec.get("base", "."))
    audio, script = base / spec["audio"], base / spec["script"]
    out = Path(spec["out"])
    wj = Path(str(audio).rsplit(".", 1)[0] + "_words.json")
    if wj.exists():
        words = [tuple(w) for w in json.load(open(wj, encoding="utf-8"))]
    else:
        words = aligned_words(open(script, encoding="utf-8").read(), audio, spec["lang"])
        json.dump(words, open(wj, "w", encoding="utf-8"), ensure_ascii=False)
    tag = base / spec["tag"] if spec.get("tag") else None
    speech_end = LEAD + words[-1][2] + 0.35
    total = max(LEAD + _dur(audio) + 0.3, speech_end) + max(OUTRO, (_dur(tag) + 1.3) if tag else 0)
    avs = spec.get("avatars", [])
    wins = [(LEAD + a["start"], LEAD + a["start"] + _dur(base / a["file"])) for a in avs]
    silent = out.with_suffix(".bg.mp4")
    p = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "17",
                          "-pix_fmt", "yuv420p", str(silent)], stdin=subprocess.PIPE)
    render(spec, words, total, p.stdin, wins)
    p.stdin.close(); p.wait()
    size, hx, hy = HERO
    mask = out.with_suffix(".mask.png")
    hs = spec.get("hero", "rounded")
    if hs == "circle":
        m = Image.new("L", (size, size), 0); ImageDraw.Draw(m).ellipse((0, 0, size - 1, size - 1), fill=255); m.save(mask)
    else:
        _rounded_mask(size, 0 if hs == "full" else 48).save(mask)
    ins, fc, last = ["-i", str(silent), "-i", str(mask)], "", "0:v"
    for k, a in enumerate(avs):
        f = base / a["file"]; ad = _dur(f); st = LEAD + a["start"]
        ins += ["-i", str(f)]
        sq = "min(iw,ih)*0.93"
        fc += (f"[{k + 2}:v]crop=w='{sq}':h='{sq}':x='(iw-{sq})/2':y='if(gt(ih,iw),ih*0.04,(ih-{sq})*0.2)',"
               f"scale={size}:{size},format=rgba[v{k}];"
               f"[1:v]format=gray,scale={size}:{size}[m{k}];[v{k}][m{k}]alphamerge,"
               f"fade=t=in:st=0:d=0.25:alpha=1,fade=t=out:st={ad - 0.25:.2f}:d=0.25:alpha=1,"
               f"setpts=PTS-STARTPTS+{st:.3f}/TB[a{k}];[{last}][a{k}]overlay=x={hx}:y={hy}:eof_action=pass[o{k}];")
        last = f"o{k}"
    ai = len(avs) + 2
    ins += ["-i", str(audio)]
    lead = int(LEAD * 1000)
    if tag:
        ins += ["-i", str(tag)]
        te = int((speech_end + 0.4) * 1000)
        fc += (f"[{ai}:a]adelay={lead}|{lead}[n];[{ai + 1}:a]adelay={te}|{te}[g];"
               f"[n][g]amix=inputs=2:normalize=0,apad[a]")
    else:
        fc += f"[{ai}:a]adelay={lead}|{lead},apad[a]"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *ins, "-filter_complex", fc, "-map", f"[{last}]", "-map", "[a]",
                    "-t", f"{total:.3f}", "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-c:a", "aac", "-b:a", "192k",
                    "-movflags", "+faststart", str(out)], check=True)
    silent.unlink(); mask.unlink()
    cover = out.with_name(out.stem + "_cover.jpg")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", "1.5", "-i", str(out), "-frames:v", "1", "-q:v", "2", str(cover)], check=True)
    tmp = out.with_suffix(".tmp.mp4")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(out), "-i", str(cover), "-map", "0", "-map", "1", "-c", "copy",
                    "-disposition:v:1", "attached_pic", str(tmp)], check=True)
    tmp.replace(out)
    print("done", out, round(total, 1), "s")


if __name__ == "__main__":
    build(json.load(open(sys.argv[1], encoding="utf-8")))
