"""Short selfie-tone Reels (1080x1920) from a narration + script, in two designs.

headline_wall: a wall of headline cards drifting upward; the card for what is being said lights up gold.
orbit:         keyword chips orbit a central ring (AI Finance logo, or Tal's avatar while she is on screen).

Both: Tal's narration (ElevenLabs), 3-word captions without punctuation (AI Finance in gold),
a short avatar circle at the opening and closing, logo outro. All rendering is local and free.

python -m remix.shorts spec.json
spec: {"audio", "script", "lang", "design", "out", "headlines": [[label, trigger_word], ...],
       "avatars": [{"file", "start"}]}
"""
from __future__ import annotations
import json, math, os, re, subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

from .reel import aligned_words, BRAND

W, H, FPS = 1080, 1920, 30
FONT = str(Path(__file__).resolve().parent.parent / "content" / "brand" / "AIFinanceSans-Bold.ttf")
NAVY1, NAVY2, GOLD, WHITE = (8, 20, 52), (20, 52, 110), (232, 181, 74), (255, 255, 255)
LEAD, OUTRO = 0.4, 2.6


def _font(size):
    return ImageFont.truetype(FONT, size)


def _dur(f):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                          "-of", "csv=p=0", str(f)]).decode())


def _background():
    bg = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(bg)
    for y in range(H):
        t = y / H
        d.line([(0, y), (W, y)], fill=tuple(int(NAVY1[i] + (NAVY2[i] - NAVY1[i]) * t) for i in range(3)))
    return bg


def _logo(width):
    lg = Image.open(BRAND / "logo.png").convert("RGBA")
    return lg.resize((width, int(lg.height * width / lg.width)))


def captions(words, lang):
    chunks, cur = [], []
    for w in words:
        cur.append(w)
        if len(cur) == 3 or re.search(r"[.,!?:]$", w[0]):
            chunks.append(cur); cur = []
    if cur:
        chunks.append(cur)
    out = []
    for i, ch in enumerate(chunks):
        end = chunks[i + 1][0][1] if i + 1 < len(chunks) else ch[-1][2] + 0.5
        out.append((ch[0][1], end, re.sub(r"[.,!?:;'\"]", "", " ".join(x[0] for x in ch))))
    return out


def _draw_caption(img, text, lang, y):
    brand = "AI" in text
    f = _font(84 if brand else 74)
    d = ImageDraw.Draw(img)
    d.text((W // 2, y), text, font=f, anchor="mm", direction="rtl" if lang == "he" else None,
           fill=GOLD if brand else WHITE, stroke_width=7, stroke_fill=NAVY1)


def _chip(d, cx, cy, label, lang, active, size):
    f = _font(size)
    tw = d.textlength(label, font=f, direction="rtl" if lang == "he" else None)
    pad = 26
    box = (cx - tw / 2 - pad, cy - size * 0.75, cx + tw / 2 + pad, cy + size * 0.75)
    d.rounded_rectangle(box, radius=int(size * 0.75), fill=GOLD if active else (255, 255, 255, 40),
                        outline=GOLD, width=3)
    d.text((cx, cy), label, font=f, anchor="mm", direction="rtl" if lang == "he" else None,
           fill=NAVY1 if active else WHITE)


def avatar_box(design):
    AV = 430 if design == "orbit" else 420
    return AV, W // 2 - AV // 2, (900 if design == "orbit" else 840) - AV // 2


def render_frames(spec, words, total, pipe, av_windows=()):
    lang, design = spec["lang"], spec["design"]
    AVS, AVX, AVY = avatar_box(design)
    caps = captions(words, lang)
    heads = []
    for label, trig in spec["headlines"]:
        t = next((s for w, s, e in words if trig.lower() in w.lower()), None)
        heads.append((label, t if t is not None else 1e9))
    bg = _background()
    logo_s, logo_big = _logo(300), _logo(780)
    speech_end = LEAD + words[-1][2] + 0.4
    cta = spec.get("cta") or ("הצטרפו לקהילת AI Finance" if lang == "he" else "Join the AI Finance community")
    for n in range(int(total * FPS)):
        t = n / FPS
        ts = t - LEAD
        if t >= speech_end:                       # outro card
            img = bg.copy()
            img.paste(logo_big, ((W - logo_big.width) // 2, (H - logo_big.height) // 2 - 80), logo_big)
            od = ImageDraw.Draw(img)
            cy0 = (H + logo_big.height) // 2 + 10
            od.line([(W // 2 - 260, cy0), (W // 2 + 260, cy0)], fill=GOLD, width=5)
            fs = 70
            while od.textlength(cta, font=_font(fs)) > W - 120:
                fs -= 2
            od.text((W // 2, cy0 + 90), cta, font=_font(fs), anchor="mm", fill=GOLD,
                    direction="rtl" if lang == "he" else None)
            pipe.write(img.tobytes()); continue
        img = bg.copy().convert("RGBA")
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(layer)
        active = max((i for i, (_, s) in enumerate(heads) if s <= ts), default=-1)
        if design == "headline_wall":
            row_h = 170
            drift = (t * 22) % row_h
            for r in range(-1, 12):
                y = 520 + r * row_h - drift
                i = r % len(heads)
                label = heads[i][0]
                if not 270 < y < 1400:
                    continue
                x = W // 2 + (140 if r % 2 else -140) * (0.4 if i == active else 1)
                _chip(d, x, y, label, lang, i == active, 54 if i == active else 44)
        else:   # orbit
            cx, cy, R = W // 2, 900, 390
            d.ellipse((cx - 250, cy - 250, cx + 250, cy + 250), outline=GOLD, width=6)
            d.ellipse((cx - R, cy - R, cx + R, cy + R), outline=(255, 255, 255, 60), width=2)
            for i, (label, _) in enumerate(heads):
                a = 2 * math.pi * i / len(heads) + t * 0.18
                _chip(d, cx + R * math.cos(a), cy + R * math.sin(a), label, lang, i == active,
                      52 if i == active else 40)
            layer.paste(logo_s, (cx - 150, cy - logo_s.height // 2), logo_s)
        if design == "headline_wall":
            layer.paste(logo_s, ((W - 300) // 2, 110), logo_s)
        else:
            layer.paste(logo_s, ((W - 300) // 2, 90), logo_s)
        if design != "headline_wall" and spec.get("title"):
            f = _font(66)
            d.text((W // 2, 320), spec["title"], font=f, anchor="mm", fill=GOLD,
                   direction="rtl" if lang == "he" else None)
        # avatar windows: dark disc + gold ring under the avatar circle (overlaid later by ffmpeg)
        for (a0, a1) in av_windows:
            if a0 - 0.1 <= t <= a1 + 0.1:
                d.ellipse((AVX - 18, AVY - 18, AVX + AVS + 18, AVY + AVS + 18), fill=NAVY1, outline=GOLD, width=8)
        img = Image.alpha_composite(img, layer)
        # caption band
        cap = next((c for c in caps if c[0] <= ts < c[1]), None)
        if cap:
            band = Image.new("RGBA", (W, 190), (8, 20, 52, 255))
            img.paste(band, (0, 1470), band)
            _draw_caption(img, cap[2], lang, 1565)
        pipe.write(img.convert("RGB").tobytes())


def build(spec):
    base = Path(spec.get("base", "."))
    audio, script = base / spec["audio"], base / spec["script"]
    out = Path(spec["out"]); work = out.with_suffix(""); work.mkdir(parents=True, exist_ok=True)
    wj = Path(str(audio).rsplit(".", 1)[0] + "_words.json")
    if wj.exists():
        words = [tuple(w) for w in json.load(open(wj, encoding="utf-8"))]
    else:
        words = aligned_words(open(script, encoding="utf-8").read(), audio, spec["lang"])
        json.dump(words, open(wj, "w", encoding="utf-8"), ensure_ascii=False)
    tag = base / spec["tag"] if spec.get("tag") else None
    total = LEAD + _dur(audio) + 0.4 + max(OUTRO, (_dur(tag) + 1.2) if tag else 0)
    silent = work / "bg.mp4"
    p = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                          "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                          "-crf", "19", "-pix_fmt", "yuv420p", str(silent)], stdin=subprocess.PIPE)
    wins = [(LEAD + a["start"], LEAD + a["start"] + _dur(base / a["file"])) for a in spec.get("avatars", [])]
    render_frames(spec, words, total, p.stdin, wins)
    p.stdin.close(); p.wait()
    # avatar circles: top center on the wall, inside the ring on orbit
    AV, px, py = avatar_box(spec["design"]); pos = (px, py)
    ins, fc, last = ["-i", str(silent)], "", "0:v"
    for k, a in enumerate(spec.get("avatars", [])):
        f = base / a["file"]; ad = _dur(f); st = LEAD + a["start"]
        ins += ["-i", str(f)]
        fc += (f"[{k + 1}:v]crop=760:760:160:0,scale={AV}:{AV},format=yuva420p,"
               f"geq=lum='lum(X,Y)':cb='cb(X,Y)':cr='cr(X,Y)':a='if(lt(hypot(X-{AV / 2},Y-{AV / 2}),{AV / 2 - 4}),255,0)',"
               f"fade=t=in:st=0:d=0.3:alpha=1,fade=t=out:st={ad - 0.3:.2f}:d=0.3:alpha=1,"
               f"setpts=PTS-STARTPTS+{st:.3f}/TB[a{k}];[{last}][a{k}]overlay=x={pos[0]}:y={pos[1]}:eof_action=pass[o{k}];")
        last = f"o{k}"
    ins += ["-i", str(audio)]
    ai = len(spec.get("avatars", [])) + 1
    if tag:
        ins += ["-i", str(tag)]
        te = int((LEAD + words[-1][2] + 0.7) * 1000)
        fc += (f"[{ai}:a]adelay={int(LEAD * 1000)}|{int(LEAD * 1000)}[n];[{ai + 1}:a]adelay={te}|{te}[g];"
               f"[n][g]amix=inputs=2:normalize=0,apad[a]")
    else:
        fc += f"[{ai}:a]adelay={int(LEAD * 1000)}|{int(LEAD * 1000)},apad[a]"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *ins, "-filter_complex", fc,
                    "-map", f"[{last}]", "-map", "[a]", "-t", f"{total:.3f}", "-c:v", "libx264", "-preset", "medium",
                    "-crf", "20", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out)], check=True)
    print("done", out, round(total, 1), "s")


if __name__ == "__main__":
    build(json.load(open(sys.argv[1], encoding="utf-8")))
