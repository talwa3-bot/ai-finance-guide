"""Hanukkah greeting v2: Tal's original clip stays the base, narration over it,
occasional avatar circle (bottom right), gentle per-section color grades and a
slow push-in, quieter music, then the Tal & Roei ending and the logo card.

python3 build.py narration.mp3 out.mp4 [avatars.json]
avatars.json: [{"file": "av1.mp4", "start": 3.2}, ...]  start = narration time (s)
"""
import json, re, subprocess, sys, os
HERE = os.path.dirname(os.path.abspath(__file__))
P = lambda f: os.path.join(HERE, f)
LEAD = 1.0          # music alone before the voice starts
TAIL = 1.2          # breath after the narration, before the ending
MUSIC = 0.09        # was 0.14 in v1
END_ANIM = 4.0      # Tal & Roei clip, Tal says "חג שמח"
END_CARD = 2.8      # logo card
CHAG = "chag_el.mp3"  # Tal saying "חג שמח" over the ending
AV = 300            # avatar circle diameter (px)

# One look per section: a clear color grade plus a light design layer on the original clip.
# The clip's Hebrew title stays readable (no hue rotation on the text area, push-in <= 4%).
GRADES = [
    "eq=saturation=1.0",                                                                  # original
    "colorbalance=rh=0.14:gh=0.05:bh=-0.14:rm=0.06,eq=saturation=1.25:contrast=1.05,vignette=PI/5",  # candle gold
    "colorbalance=bs=0.14:gs=0.06:rs=-0.10,eq=saturation=1.2,drawbox=x=18:y=18:w=iw-36:h=ih-36:color=0xE8B54A@0.85:t=3",  # teal night + gold frame
    "colorbalance=rs=0.10:bs=0.12:gs=-0.06,eq=saturation=1.3:contrast=1.06",             # violet festive
    "eq=saturation=1.35:contrast=1.08:brightness=0.02,vignette=PI/4",                       # vivid spotlight
    "colorbalance=gs=0.08:bs=0.04:rs=-0.06,eq=saturation=1.15,drawbox=x=0:y=ih-8:w=iw:h=8:color=0xE8B54A@0.9:t=fill",  # emerald + gold bar
    "colorbalance=rh=0.10:bh=-0.08,eq=saturation=1.1:gamma=1.05,vignette=PI/5",            # warm glow
]
AIF_TIMES = [40.3, 99.4, 126.0]   # narration seconds where "AI Finance" / "AI" is said -> logo badge


def dur(f):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                          "-of", "csv=p=0", f]).decode())


def run(args):
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *args], check=True)


CAP_TEXT = "captions_he.txt"   # Tal's written text (not the TTS spelling)
CAP_FONT = os.path.join(HERE, "..", "brand", "AIFinanceSans-Bold.ttf")


def caption_png(text, path):
    """One caption line, white with a dark outline; Pillow+raqm handles RTL and mixed English."""
    from PIL import Image, ImageDraw, ImageFont
    brand = "AI" in text   # emphasize AI Finance: gold, larger
    f = ImageFont.truetype(CAP_FONT, 56 if brand else 46)
    img = Image.new("RGBA", (860, 90), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    d.text((430, 45), text, font=f, anchor="mm", direction="rtl", fill=(255, 205, 70) if brand else "white",
           stroke_width=5, stroke_fill=(10, 20, 50))
    img.save(path)


def caption_track(vo, total):
    """Script words timed to the narration (reel.aligned_words), 3 words per caption."""
    sys.path.insert(0, os.path.join(HERE, "..", ".."))
    from remix.reel import aligned_words
    from pathlib import Path
    words = aligned_words(open(P(CAP_TEXT), encoding="utf-8").read(), Path(vo), "he")
    chunks, cur = [], []
    for w in words:
        cur.append(w)
        if len(cur) == 3 or w[0][-1] in ".,!?:":
            chunks.append(cur); cur = []
    if cur:
        chunks.append(cur)
    lines, t = ["ffconcat version 1.0"], 0.0
    blank = P("_tmp/cap_blank.png")
    from PIL import Image
    Image.new("RGBA", (860, 90), (0, 0, 0, 0)).save(blank)
    for i, ch in enumerate(chunks):
        s = LEAD + ch[0][1]
        e = LEAD + (chunks[i + 1][0][1] if i + 1 < len(chunks) else ch[-1][2] + 0.4)
        if s > t + 0.01:
            lines += [f"file '{blank}'", f"duration {s - t:.3f}"]
        f = P(f"_tmp/cap_{i:03d}.png"); caption_png(re.sub(r"[.,!?:;]", "", " ".join(x[0] for x in ch)), f)
        lines += [f"file '{f}'", f"duration {e - s:.3f}"]; t = e
    lines += [f"file '{blank}'", f"duration {max(total - t, 0.1):.3f}", f"file '{blank}'"]
    lst = P("_tmp/captions.ffconcat"); open(lst, "w").write("\n".join(lines) + "\n")
    return lst


def main(vo, out, avatars_json=None):
    avatars = json.load(open(avatars_json)) if avatars_json else []
    body = LEAD + dur(vo) + TAIL
    tmp = P("_tmp"); os.makedirs(tmp, exist_ok=True)

    # 1. Base: boomerang loop of the original clip, cut into sections, each with its own grade
    #    and a slow 0-4% push-in (4% keeps the logo and bottom line inside the frame).
    boom = P("_tmp/boom.mp4")
    if not os.path.exists(boom):
        run(["-i", P("source.mp4"), "-filter_complex",
             "[0:v]split[a][b];[b]reverse[r];[a][r]concat=n=2:v=1:a=0,format=yuv420p[v]",
             "-map", "[v]", "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", boom])
    n = len(GRADES)
    sec = body / n
    XF = 0.8
    parts = []
    for i, g in enumerate(GRADES):
        d = sec + (XF if i < n - 1 else 0)
        f = P(f"_tmp/sec{i}.mp4"); parts.append((f, d))
        zoom = f"scale=w='1280*(1+0.04*t/{d:.3f})':h=-2:eval=frame,crop=1280:720"
        run(["-stream_loop", "-1", "-ss", f"{(i * 7.3) % 20:.2f}", "-i", boom, "-t", f"{d:.3f}",
             "-vf", f"{zoom},{g},fps=30,format=yuv420p", "-an",
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", f])
    inputs, fc, last, off = [], "", "0:v", 0.0
    for f, _ in parts:
        inputs += ["-i", f]
    for i in range(1, n):
        off += parts[i - 1][1] - XF
        fc += f"[{last}][{i}:v]xfade=transition=fade:duration={XF}:offset={off:.3f}[x{i}];"
        last = f"x{i}"
    base = P("_tmp/base.mp4")
    run([*inputs, "-filter_complex", fc.rstrip(";"), "-map", f"[{last}]", "-t", f"{body:.3f}",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", base])

    # 2. Avatar circles over the base, timed to the narration.
    v = base
    if avatars:
        ins, fc, last = ["-i", base], "", "0:v"
        for k, a in enumerate(avatars):
            ins += ["-i", P(a["file"])]
            st = LEAD + a["start"]; ad = dur(P(a["file"]))
            fc += (f"[{k + 1}:v]crop=760:760:160:0,scale={AV}:{AV},"
                   f"format=yuva420p,geq=lum='lum(X,Y)':cb='cb(X,Y)':cr='cr(X,Y)':"
                   f"a='if(lt(hypot(X-{AV / 2},Y-{AV / 2}),{AV / 2 - 6}),255,0)',"
                   f"fade=t=in:st=0:d=0.35:alpha=1,fade=t=out:st={ad - 0.35:.3f}:d=0.35:alpha=1,"
                   f"setpts=PTS-STARTPTS+{st:.3f}/TB[a{k}];"
                   # gold ring behind the circle
                   f"color=c=0xE8B54A:s={AV + 10}x{AV + 10}:d={ad:.3f},format=yuva420p,"
                   f"geq=lum='lum(X,Y)':cb='cb(X,Y)':cr='cr(X,Y)':"
                   f"a='if(lt(hypot(X-{(AV + 10) / 2},Y-{(AV + 10) / 2}),{(AV + 10) / 2 - 1}),255,0)',"
                   f"fade=t=in:st=0:d=0.35:alpha=1,fade=t=out:st={ad - 0.35:.3f}:d=0.35:alpha=1,"
                   f"setpts=PTS-STARTPTS+{st:.3f}/TB[r{k}];"
                   f"[{last}][r{k}]overlay=x=W-{AV + 10}-36:y=H-{AV + 10}-70:eof_action=pass[o{k}a];"
                   f"[o{k}a][a{k}]overlay=x=W-{AV}-41:y=H-{AV}-75:eof_action=pass[o{k}];")
            last = f"o{k}"
        v = P("_tmp/base_av.mp4")
        run([*ins, "-filter_complex", fc.rstrip(";"), "-map", f"[{last}]", "-t", f"{body:.3f}",
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", v])

    # 2b. Captions above the bottom name line, left of the avatar circle.
    if os.path.exists(P(CAP_TEXT)):
        lst = caption_track(vo, body)
        vc = P("_tmp/base_cap.mp4")
        run(["-i", v, "-f", "concat", "-safe", "0", "-i", lst, "-filter_complex",
             "[1:v]format=rgba[c];[0:v][c]overlay=x=(W-860)/2-90:y=H-178:eof_action=pass[o]",
             "-map", "[o]", "-t", f"{body:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", vc])
        v = vc

    # 2c. AI Finance logo badge pops in (top left) whenever the name is said.
    badge = P("_tmp/badge.png")
    from PIL import Image, ImageDraw
    lg = Image.open(os.path.join(HERE, "..", "brand", "logo.png")).convert("RGBA").resize((300, 87))
    b = Image.new("RGBA", (312, 99), (0, 0, 0, 0)); ImageDraw.Draw(b).rounded_rectangle((0, 0, 311, 98), 18, fill=(232, 181, 74, 255))
    m = Image.new("L", lg.size, 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, 299, 86), 14, fill=255)
    b.paste(lg, (6, 6), m); b.save(badge)
    ins, fc, last = ["-i", v], "", "0:v"
    for k, t0 in enumerate(AIF_TIMES):
        st = LEAD + t0
        if st > body - 1:
            continue
        ins += ["-loop", "1", "-t", "3", "-i", badge]; idx = ins.count("-i") - 1
        fc += (f"[{idx}:v]format=rgba,fade=t=in:st=0:d=0.3:alpha=1,fade=t=out:st=2.6:d=0.4:alpha=1,"
               f"setpts=PTS-STARTPTS+{st:.3f}/TB[b{k}];[{last}][b{k}]overlay=x=34:y=118:eof_action=pass[g{k}];")
        last = f"g{k}"
    if fc:
        vb = P("_tmp/base_badge.mp4")
        run([*ins, "-filter_complex", fc.rstrip(";"), "-map", f"[{last}]", "-t", f"{body:.3f}",
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", vb])
        v = vb

    # 3. Ending: Tal & Roei clip (with "חג שמח") then the logo card, crossfaded.
    endv = P("_tmp/end.mp4")
    run(["-i", P("ending_anim.mp4"), "-loop", "1", "-t", f"{END_CARD}", "-i", P("endcard.png"),
         "-filter_complex",
         f"[0:v]trim=duration={END_ANIM},setpts=PTS-STARTPTS,fps=30,format=yuv420p[e];"
         f"[1:v]scale=1280:720,fps=30,format=yuv420p[c];"
         f"[e][c]xfade=transition=fade:duration=0.6:offset={END_ANIM - 0.6}[v]",
         "-map", "[v]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", endv])
    total = body + END_ANIM + END_CARD - 0.6 - 0.8

    # 4. Join, mix audio: music (looped original track) low under everything, narration,
    #    then "חג שמח" over the ending.
    run(["-i", v, "-i", endv, "-stream_loop", "-1", "-i", P("source.mp4"), "-i", vo, "-i", P(CHAG),
         "-filter_complex",
         f"[0:v][1:v]xfade=transition=fade:duration=0.8:offset={body - 0.8:.3f},"
         f"fade=t=out:st={total - 1.0:.3f}:d=1.0[v];"  # no fade-in: first frame = Hanukkah image (thumbnail)

         f"[2:a]atrim=duration={total:.3f},asetpts=PTS-STARTPTS,volume={MUSIC},"
         f"afade=t=in:st=0:d=1,afade=t=out:st={total - 2:.3f}:d=2[m];"
         f"[3:a]adelay={int(LEAD * 1000)}|{int(LEAD * 1000)}[vo];"
         f"[4:a]adelay={int((body - 0.8 + 0.7) * 1000)}|{int((body - 0.8 + 0.7) * 1000)}[ch];"
         f"[m][vo][ch]amix=inputs=3:duration=first:normalize=0,alimiter=limit=0.95[a]",
         "-map", "[v]", "-map", "[a]", "-t", f"{total:.3f}",
         "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-c:a", "aac", "-b:a", "192k",
         "-movflags", "+faststart", out])
    # Cover image: a clean frame of the menorah, embedded as the video's cover and saved as JPG.
    cover = os.path.splitext(out)[0] + "_cover.jpg"
    run(["-ss", "1.5", "-i", P("source.mp4"), "-frames:v", "1", "-q:v", "2", cover])
    tmpo = out + ".tmp.mp4"
    run(["-i", out, "-i", cover, "-map", "0", "-map", "1", "-c", "copy", "-c:v:1", "mjpeg",
         "-disposition:v:1", "attached_pic", tmpo])
    os.replace(tmpo, out)
    print("done", out, round(total, 2), "s")


if __name__ == "__main__":
    main(*sys.argv[1:])
