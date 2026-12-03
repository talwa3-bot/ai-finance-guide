"""Varied Reel layouts with an appended logo outro, never covering speech."""
from __future__ import annotations

import hashlib
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

DESIGNS = ("auto", "cinematic", "editorial", "minimal", "blue")


def select(title, design="auto"):
    if design not in DESIGNS:
        raise ValueError(f"Unknown design: {design}")
    return ("cinematic", "editorial", "minimal")[int(hashlib.sha256(title.encode()).hexdigest()[:8], 16) % 3] if design == "auto" else design


def layout(design):
    if design == "cinematic":
        return "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920", 1450
    if design == "editorial":
        return "scale=1080:1320:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:330:color=0xF3EEE5", 1640
    if design == "minimal":
        return "scale=1080:1500:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=0x111111", 1510
    raise ValueError("Use legacy make_reel for blue")


def title_image(title, path, font_path, lang, design):
    img = Image.new("RGBA", (1080, 330), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    font = ImageFont.truetype(str(font_path), 60)
    direction = "rtl" if lang == "he" else None
    lines, current = [], ""
    for word in title.split():
        attempt = f"{current} {word}".strip()
        if d.textlength(attempt, font=font, direction=direction) > 920 and current:
            lines.append(current)
            current = word
        else:
            current = attempt
    lines.append(current)
    if len(lines) > 3:
        raise ValueError("Shorten title to fit three lines")
    color = "#191919" if design == "editorial" else "white"
    for i, line in enumerate(lines):
        d.text((540, 70 + i * 75), line, font=font, anchor="mt", fill=color,
               direction=direction, stroke_width=2, stroke_fill="#F3EEE5" if design == "editorial" else "black")
    img.save(path)


def logo_card(logo, path):
    if not logo.is_file():
        raise FileNotFoundError("AI Finance logo is required for the outro")
    card = Image.new("RGB", (1080, 1920), "#111111")
    with Image.open(logo) as source:
        mark = source.convert("RGBA")
        mark.thumbnail((860, 700))
        card.paste(mark, ((1080 - mark.width) // 2, (1920 - mark.height) // 2), mark)
    card.save(path)


def finish(src, script, title, lang, out, design="auto", cta=None, name=None, role=None):
    from .reel import BRAND, CAP_FONT, aligned_words, caption_events, caption_track, probe_duration
    src, dest = Path(src).resolve(), Path(out).resolve()
    dest.parent.mkdir(parents=True, exist_ok=True)
    chosen = select(title, design)
    if lang == "he":
        from PIL import features
        if not features.check_feature("raqm"):
            raise RuntimeError("Hebrew rendering requires Pillow built with libraqm (RTL shaping)")
    work = dest.with_name(dest.stem + "_design")
    work.mkdir(parents=True, exist_ok=True)
    dur, tail = probe_duration(src), 2.8
    caps = caption_track(caption_events(aligned_words(script, src, lang), dur), lang == "he", dur, work / "caps")
    title_png, outro_png = work / "title.png", work / "outro.png"
    title_image(title, title_png, CAP_FONT, lang, chosen)
    logo_card(BRAND / "logo.png", outro_png)
    if cta:
        cta_png = work / "cta.png"
        title_image(cta, cta_png, CAP_FONT, lang, "minimal")
        with Image.open(outro_png) as card, Image.open(cta_png) as text:
            card.paste(text, (0, 1260), text)
            card.save(outro_png)
    lower_png = work / "lower.png"
    title_image(" ".join(x for x in (name, role) if x), lower_png, CAP_FONT, lang, "minimal")
    vf, cap_y = layout(chosen)
    # Separate outro segment with silence: every spoken word remains visible.
    fc = (f"[0:v]{vf},setsar=1,fps=30,format=yuv420p[base];"
          "[1:v]fps=30,format=rgba[cap];"
          f"[base][cap]overlay=0:{cap_y}:eof_action=pass[captioned];"
          "[captioned][2:v]overlay=0:0:enable='lt(t,4)'[titled];"
          "[titled][5:v]overlay=0:1100:enable='between(t,0.4,4.8)'[content];"
          f"[content]trim=duration={dur},setpts=PTS-STARTPTS[cv];"
          f"[0:a]aresample=48000,aformat=channel_layouts=stereo,apad,atrim=duration={dur},asetpts=PTS-STARTPTS[ca];"
          f"[3:v]fps=30,setsar=1,format=yuv420p,trim=duration={tail},setpts=PTS-STARTPTS[ev];"
          f"[4:a]atrim=duration={tail},asetpts=PTS-STARTPTS[ea];"
          "[cv][ca][ev][ea]concat=n=2:v=1:a=1[v][a]")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(src),
                    "-f", "concat", "-safe", "0", "-i", str(caps),
                    "-loop", "1", "-i", str(title_png), "-loop", "1", "-i", str(outro_png),
                    "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-loop", "1", "-i", str(lower_png),
                    "-filter_complex", fc,
                    "-map", "[v]", "-map", "[a]", "-t", str(dur + tail), "-r", "30",
                    "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(dest)], check=True)
    print(f"reel: {dest} ({chosen}; includes {tail}s logo outro)")
    return dest
