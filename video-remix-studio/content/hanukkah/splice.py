"""Paragraph-level splice of two TTS takes of the same text (same voice/model).
python3 splice.py takeA.mp3 takeB.mp3 text.txt "3,5,7,11" out.mp3   -> paragraphs listed come from takeB."""
import difflib, re, subprocess, sys, numpy as np
from faster_whisper import WhisperModel
A, B, TXT, FROM_B, OUT = sys.argv[1:6]
FROM_B = {int(x) for x in FROM_B.split(",")}
strip = lambda t: re.sub(r"[֑-ׇ]", "", t)
norm = lambda t: re.sub(r"[^\w\s]", " ", strip(t)).split()
paras = [p for p in open(TXT, encoding="utf-8").read().split("\n") if p.strip()]
ref, owner = [], []
for i, p in enumerate(paras, 1):
    for w in norm(p): ref.append(w); owner.append(i)
model = WhisperModel("small", device="cpu", compute_type="int8")

def bounds(path):
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
                         capture_output=True, check=True).stdout
    a = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
    segs, _ = model.transcribe(a, language="he", word_timestamps=True)
    words = [w for s in segs for w in s.words]
    hyp = [(norm(w.word) or [""])[0] for w in words]
    first, last = {}, {}
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(a=ref, b=hyp, autojunk=False).get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                p = owner[i1 + k]; w = words[j1 + k]
                first.setdefault(p, w.start); last[p] = w.end
    dur = len(a) / 16000
    # cut points: middle of the silence between paragraph p and p+1
    cuts = [0.0] + [(last[p] + first[p + 1]) / 2 for p in range(1, len(paras))] + [dur]
    return cuts

ca, cb = bounds(A), bounds(B)
print("A cuts", [round(x, 2) for x in ca]); print("B cuts", [round(x, 2) for x in cb])
ins, fc = ["-i", A, "-i", B], ""
for p in range(1, len(paras) + 1):
    src, c = (1, cb) if p in FROM_B else (0, ca)
    fc += f"[{src}:a]atrim={c[p - 1]:.3f}:{c[p]:.3f},asetpts=PTS-STARTPTS,afade=t=in:d=0.02,afade=t=out:st={c[p] - c[p - 1] - 0.02:.3f}:d=0.02[p{p}];"
fc += "".join(f"[p{p}]" for p in range(1, len(paras) + 1)) + f"concat=n={len(paras)}:v=0:a=1[a]"
subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *ins, "-filter_complex", fc, "-map", "[a]",
                "-c:a", "libmp3lame", "-b:a", "192k", OUT], check=True)
print("wrote", OUT)
