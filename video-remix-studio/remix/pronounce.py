"""Hebrew pronunciation layer for narration.

1. `spoken(text, engine)`: rewrite the script into the form the TTS engine reads best
   (lexicon below). The on-screen text and captions keep the original script.
2. `check(audio, text)`: listen back with faster-whisper large-v3-turbo and report every
   sentence whose words were not heard as written, with its time span, so only those
   sentences are regenerated. Sound-alike letters (ט/ת, כ/ק/ח, ס/ש, א/ע) are folded so
   spelling homophones are not reported as errors.

python -m remix.pronounce spoken script.txt --engine elevenlabs > spoken.txt
python -m remix.pronounce check narration.mp3 script.txt
"""
from __future__ import annotations
import argparse, difflib, re, subprocess, sys

# Written form -> spoken form, per engine. Add a word here once, every video benefits.
LEXICON = {
    "elevenlabs": {
        "איי איי פייננס": "AI Finance",
        "AI Finance": "AI Finance",
        "מיט אפ": "meetup",
        "וובינרים": "webinars",
        "וובינר": "webinar",
        "סבב": "סְבַב",
        "חלון הקשר": "חַלּוֹן הֶקְשֵׁר",
        "תסכם": "תְּסַכֵּם",
        "לקבץ": "לְקַבֵּץ",
        "ההרצאות": "הַהַרְצָאוֹת",
        "איי איי": "AI",
        "ולנשטין": "Valenshten",   # Tal chose this (Latin spelling reads best in eleven_v3)
    },
    # HeyGen 'tal v' (tested 2026-12-05 with large-v3-turbo): Latin "AI Finance" is read correctly
    # inside Hebrew; the Hebrew spelling came out "פיזיננס"; niqqud makes it WORSE (ביקשה -> "בקישה").
    # So: no niqqud for HeyGen, English names in Latin letters.
    "heygen": {
        "איי איי פייננס": "AI Finance",
        "איי איי": "AI",
    },
}

_NIQQUD = re.compile(r"[֑-ׇ]")
_FOLD = str.maketrans({"ט": "ת", "ק": "כ", "ח": "כ", "ס": "ש", "ע": "א",
                       "ך": "כ", "ם": "מ", "ן": "נ", "ף": "פ", "ץ": "צ"})
# English names the recognizer writes in Latin letters count as correct.
_LATIN_OK = {"ai": "א", "finance": "פננש"}


def spoken(text: str, engine: str) -> str:
    for a, b in sorted(LEXICON.get(engine, {}).items(), key=lambda kv: -len(kv[0])):
        text = text.replace(a, b)
    return text


STRICT = False   # True: do not fold ו/י, so "ביקשה" vs "בקשה" is reported


def _fold(w: str) -> str:
    w = _NIQQUD.sub("", w).lower()
    if STRICT:
        return w
    if w in _LATIN_OK:
        return _LATIN_OK[w]
    return re.sub(r"(?<=.)[וי]", "", w.translate(_FOLD))


def _words(t: str) -> list[str]:
    return [_fold(w) for w in re.sub(r"[^\w\s]", " ", _NIQQUD.sub("", t)).split()]


def check(audio: str, text: str, model: str = "large-v3-turbo", lang: str = "he") -> dict:
    import numpy as np
    from faster_whisper import WhisperModel
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", audio, "-ac", "1", "-ar", "16000",
                          "-f", "s16le", "-"], capture_output=True, check=True).stdout
    a = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
    segs, _ = WhisperModel(model, device="cpu", compute_type="int8").transcribe(
        a, language=lang, word_timestamps=True)
    heard = [w for s in segs for w in s.words]
    hyp = [(_words(w.word) or [""])[0] for w in heard]
    sents = [s for s in re.split(r"(?<=[.!?,:])\s+|\n", text) if s.strip()]
    ref, owner = [], []
    for i, s in enumerate(sents):
        for w in _words(s):
            ref.append(w); owner.append(i)
    sm = difflib.SequenceMatcher(a=ref, b=hyp, autojunk=False)
    span, bad = {}, {}
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        for k in range(i1, i2):
            o = owner[k]
            if tag == "equal":
                w = heard[j1 + k - i1]
                span[o] = (min(span.get(o, (w.start, 0))[0], w.start), max(span.get(o, (0, w.end))[1], w.end))
            else:
                bad.setdefault(o, []).append((ref[k], " ".join(h.word.strip() for h in heard[j1:j2])))
    return {"score": round(sm.ratio(), 3),
            "problems": [{"sentence": sents[i], "heard_as": v, "span": span.get(i)} for i, v in sorted(bad.items())]}


def main(argv=None):
    p = argparse.ArgumentParser(prog="python -m remix.pronounce")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("spoken"); s.add_argument("script"); s.add_argument("--engine", default="elevenlabs")
    c = sub.add_parser("check"); c.add_argument("audio"); c.add_argument("script")
    c.add_argument("--model", default="large-v3-turbo")
    c.add_argument("--strict", action="store_true", help="exact spelling (catches ביקשה/בקשה)")
    a = p.parse_args(argv)
    txt = open(a.script, encoding="utf-8").read()
    if a.cmd == "spoken":
        sys.stdout.write(spoken(txt, a.engine))
    else:
        global STRICT
        STRICT = getattr(a, "strict", False)
        r = check(a.audio, txt, a.model)
        print("score", r["score"])
        for pr in r["problems"]:
            print(f"- {pr['span']}  {pr['sentence']}\n    " + "; ".join(f"{x} -> {y or '∅'}" for x, y in pr["heard_as"]))


if __name__ == "__main__":
    main()
