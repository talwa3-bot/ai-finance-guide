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
HERO = (900, 90, 250)          # size, x, y of Tal's framed shot
CAP_Y = 1600
RED = (226, 76, 76)
GREEN = (72, 190, 120)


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
    for y in range(H):
        t = y / H
        d.line([(0, y), (W, y)], fill=tuple(int(NAVY1[i] + (NAVY2[i] - NAVY1[i]) * t) for i in range(3)))
    g = Image.new("RGBA", (W, H), (0, 0, 0, 0)); gd = ImageDraw.Draw(g)
    for x in range(0, W, 90):
        gd.line([(x, 0), (x, H)], fill=(255, 255, 255, 10), width=1)
    for y in range(0, H, 90):
        gd.line([(0, y), (W, y)], fill=(255, 255, 255, 10), width=1)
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
    d.text((W // 2, 430), sc.get("title", ""), font=_font(64), anchor="mm", fill=GOLD + (int(255 * k),))
    prev = s0
    for i, (label, trig) in enumerate(sc["items"]):
        ts = _find(words, trig, prev)
        if ts is None:
            continue
        prev = ts
        if t < ts - 0.15:
            continue
        ki = _ease((t - ts + 0.15) / 0.45)
        y = 600 + i * 230
        x = int(90 + (1 - ki) * 60)
        d.rounded_rectangle((x, y, x + 900, y + 180), 32, fill=(255, 255, 255, int(30 * ki)),
                            outline=GOLD + (int(255 * ki),), width=4)
        d.ellipse((x + 40, y + 50, x + 120, y + 130), fill=GREEN + (int(255 * ki),))
        d.line([(x + 60, y + 92), (x + 76, y + 110), (x + 104, y + 72)], fill=(255, 255, 255, int(255 * ki)), width=9)
        d.text((x + 160, y + 90), label, font=_font(52), anchor="lm", fill=WHITE + (int(255 * ki),))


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
        tw = d.textlength(h[0], font=f)
        d.rounded_rectangle((W / 2 - tw / 2 - 30, y - 42, W / 2 + tw / 2 + 30, y + 42), 42,
                            outline=GOLD + (150 - j * 40,), width=3)
        d.text((W // 2, y), h[0], font=f, anchor="mm", fill=(255, 255, 255, 180 - j * 45))
    f = _font(int(60 + 16 * k))
    tw = d.textlength(cur[0], font=f)
    y = 900
    d.rounded_rectangle((W / 2 - tw / 2 - 44, y - 70, W / 2 + tw / 2 + 44, y + 70), 70, fill=GOLD + (int(255 * k),))
    d.text((W // 2, y), cur[0], font=f, anchor="mm", fill=NAVY1)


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
    fs = 68
    while True:
        f = _font(fs)
        tot = sum(d.textlength(re.sub(r"[.,!?:;'\"]", "", w[0]), font=f) for w in chunk) + d.textlength(" ", font=f) * (len(chunk) - 1)
        if tot <= W - 160 or fs <= 44:
            break
        fs -= 4
    clean = [re.sub(r"[.,!?:;'\"]", "", w[0]) for w in chunk]
    sp = d.textlength(" ", font=f)
    widths = [d.textlength(c, font=f) for c in clean]
    total = sum(widths) + sp * (len(clean) - 1)
    pad = 36
    d.rounded_rectangle((W / 2 - total / 2 - pad, CAP_Y - 70, W / 2 + total / 2 + pad, CAP_Y + 70), 36,
                        fill=(5, 14, 38, 235))
    x = W / 2 - total / 2
    for j, c in enumerate(clean):
        col = GOLD if st + j == i else WHITE
        d.text((x, CAP_Y), c, font=f, anchor="lm", fill=col)
        x += widths[j] + sp


def render(spec, words, total, pipe, av_windows):
    base = _base()
    blobs = [(_blob(420, (40, 90, 200)), 0.11, 0.0), (_blob(360, GOLD), 0.07, 2.0), (_blob(300, (60, 140, 230)), 0.09, 4.0)]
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
            while d.textlength(cta, font=_font(fs)) > W - 140:
                fs -= 2
            d.text((W // 2, y0 + 90), cta, font=_font(fs), anchor="mm", fill=GOLD + (int(255 * k),),
                   direction="rtl" if spec["lang"] == "he" else None)
            img.alpha_composite(lay)
            pipe.write(img.convert("RGB").tobytes()); continue
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
        lay.alpha_composite(logo_s, (60, 70))
        in_hero = any(a0 - 0.15 <= t <= a1 + 0.15 for a0, a1 in av_windows)
        if in_hero:
            d.rounded_rectangle((hx - 12, hy - 12, hx + size + 12, hy + size + 12), 56, outline=GOLD, width=8)
            d.text((hx + 40, hy + size + 60), spec.get("name", "Tal Wallenstein, CPA"), font=_font(46), fill=WHITE)
            d.text((hx + 40, hy + size + 120), spec.get("role", "Co-founder, AI Finance"), font=_font(38), fill=GOLD)
        else:
            sc = next((s for s in scenes if s[0] <= ts <= s[1]), None)
            if sc and sc[2]["type"] == "email":
                _email(lay, ts, sc[0], words, sc[2])
            elif sc and sc[2]["type"] == "checklist":
                _checklist(lay, ts, sc[0], words, sc[2])
            else:
                _chips(lay, t, ts, heads)
        img.alpha_composite(lay)
        _caption(img, ts, words)
        pd = ImageDraw.Draw(img)
        pd.rectangle((0, 0, int(W * min(1, t / speech_end)), 10), fill=GOLD)
        pipe.write(img.convert("RGB").tobytes())


def build(spec):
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
    _rounded_mask(size, 48).save(mask)
    ins, fc, last = ["-i", str(silent), "-i", str(mask)], "", "0:v"
    for k, a in enumerate(avs):
        f = base / a["file"]; ad = _dur(f); st = LEAD + a["start"]
        ins += ["-i", str(f)]
        fc += (f"[{k + 2}:v]crop=1000:1000:40:0,scale={size}:{size},format=rgba[v{k}];"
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
