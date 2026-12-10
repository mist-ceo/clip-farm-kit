#!/usr/bin/env python3
"""Burn spoken-word captions, synced to the voice, onto a 1080x1920 clip.

usage: captions.py <in.mp4> <out.mp4> [--fix "wrong=Right" ...] [--y 0.66] [--px 62] [--label "start-end:TEXT" ...]
  1. local whisper (whisper-cli small.en with DTW token timestamps) gives the time of every spoken word
  2. whole phrases of 2 to 5 words on ONE line, split at punctuation and pauses, never a lone word. A phrase shows when
     its first word starts and leaves when its last word ends. Starts are snapped onto the voice onset in the audio.
  3. look: Instrument Sans 700, white, soft shadow, ONE fixed spot for the whole clip (--y = fraction of the height).
     No commas and no full stops on screen, question marks kept.
  4. sync check: every phrase start is checked against the voice loudness. A phrase that starts in silence or after
     the speech already began is printed as SYNC? so it can be looked at. Music under the voice can trigger it.
  --label "20.8-39.2:TEXT" puts a small fixed label above the captions over that stretch.
  --events f.json  [[start, end, "text"], ...] use these phrase timings instead of the automatic ones
  --break T  a hard speaker switch at T seconds: no phrase spans it
Writes <out>.srt next to the video. Audio copied untouched.
"""
import difflib, json, os, re, subprocess, sys, tempfile
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
FONT = os.path.join(HERE, "..", "fonts", "instrument-sans-700.ttf")
MODEL = os.path.expanduser("~/ClipFarm/models/ggml-small.en.bin")
W, H, FPS = 1080, 1920, 30

src, out = sys.argv[1], sys.argv[2]
def arg(name, default=None, many=False):
    vals = [sys.argv[i + 1] for i, a in enumerate(sys.argv) if a == name]
    return vals if many else (vals[0] if vals else default)
script = open(arg("--script")).read() if arg("--script") else ""
fixes = [f.split("=", 1) for f in arg("--fix", many=True)]
YC, PX = float(arg("--y", "0.66")), int(arg("--px", "62"))
labels = []
for l in arg("--label", many=True):
    rng, txt = l.split(":", 1); a0, b0 = rng.split("-"); labels.append((float(a0), float(b0), txt))
breaks = sorted(float(b) for b in arg("--break", many=True))
def next_break(t): return min([b for b in breaks if b > t + 0.01] or [1e9])
tmp = tempfile.mkdtemp(prefix="caps_")

def norm(t): return re.sub(r"[^a-z0-9%$]", "", t.lower())

# ---- 1. whisper word timings
wav = os.path.join(tmp, "a.wav")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-ar", "16000", "-ac", "1", wav], check=True)
subprocess.run(["whisper-cli", "-m", MODEL, "-f", wav, "-ml", "1", "-sow", "-dtw", "small.en", "-oj", "-of", os.path.join(tmp, "w"), "-np"],
               check=True, capture_output=True)
segs = json.load(open(os.path.join(tmp, "w.json")))["transcription"]
words = []
for s in segs:
    t = s["text"].strip()
    if not t: continue
    a, b = s["offsets"]["from"] / 1000, s["offsets"]["to"] / 1000
    if words and not re.search(r"[a-z0-9]", t, re.I):   # bare punctuation token: glue to previous word
        words[-1]["t"] += t; continue
    words.append({"t": t, "s": a, "e": b})

# ---- 2. script spelling
words = [w for w in words if norm(w["t"]) not in ("uh", "um", "uhm", "erm", "hmm")]
if script:   # the script is the text: matched words keep whisper timing, any mismatched stretch becomes the script's
    sw = script.split()   # words spread evenly over the time whisper heard for that stretch ("Come at" -> "Comment")
    A, B = [norm(w["t"]) for w in words], [norm(x) for x in sw]
    out_w = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, A, B, autojunk=False).get_opcodes():
        if op == "equal":
            for k in range(i2 - i1): out_w.append(dict(words[i1 + k], t=sw[j1 + k]))
        elif op == "replace":
            a0, b0 = words[i1]["s"], words[i2 - 1]["e"]; n = j2 - j1; d = (b0 - a0) / n
            for k in range(n): out_w.append({"t": sw[j1 + k], "s": a0 + k * d, "e": a0 + (k + 1) * d})
        elif op == "delete":
            pass   # whisper heard a word the script doesn't have (filler, stutter): drop it
        elif op == "insert":   # script word whisper missed: squeeze it between its neighbours
            a0 = out_w[-1]["e"] if out_w else 0.0
            b0 = words[i1]["s"] if i1 < len(words) else a0 + 0.3 * (j2 - j1)
            n = j2 - j1; d = max(0.05, (b0 - a0) / n)
            for k in range(n): out_w.append({"t": sw[j1 + k], "s": a0 + k * d, "e": a0 + (k + 1) * d})
    words = out_w
for w in words:
    for bad, good in fixes:
        if norm(w["t"]) == norm(bad):
            w["t"] = re.sub(re.escape(re.sub(r"[^\w']", "", w["t"])), good, w["t"]) if re.sub(r"[^\w']", "", w["t"]) else good

# ---- 3. phrases: 2 to 5 words, one line
WEAK = {"the", "a", "an", "of", "to", "and", "my", "your", "in", "on", "at", "for", "their", "his", "but", "so", "that", "i", "you", "is", "with"}
font = ImageFont.truetype(FONT, PX)
MAXW = W - 96
def screen(t): return re.sub(r"(?<!\d)[.,!;:\"]+|[.,!;:\"]+(?!\d)", "", t).replace("\u2014", " ").strip()
def text_of(p): return " ".join(screen(x["t"]) for x in p)
runs, cur = [], []
for k, w in enumerate(words):
    cur.append(w)
    nxt = words[k + 1] if k + 1 < len(words) else None
    crosses = nxt is not None and any(w["s"] < b <= nxt["s"] + 0.15 for b in breaks)
    if nxt is None or crosses or re.search(r"[.,?!;:]$", w["t"]) or nxt["s"] - w["e"] > 0.4:
        runs.append(cur); cur = []
NOEND = WEAK | {"it", "i'll", "i'm", "i've", "we", "they", "he", "only", "just", "don't", "can't", "can", "will", "was", "are",
                "have", "has", "had", "be", "been", "more", "than", "into", "from", "as", "or", "if", "when", "because", "every", "one", "no",
                "send", "free", "lower", "body", "need", "want",
                "do", "next", "through", "which", "still", "what", "those", "these", "keeps", "being", "the"}  # last four keep the CTA "and I'll send you | my free lower body protocol" whole
def kn(t): return re.sub(r"[^a-z0-9']", "", t.lower().replace("\u2019", "'"))
NOSTART = {"of", "behind", "up", "down", "off", "out", "than", "back"}
def cost(chunk, last, nxt=None):
    n = len(chunk); c = (n - 3.5) ** 2
    if nxt is not None and nxt["s"] - chunk[-1]["e"] > 0.3: c -= 3          # a pause is a good place to break
    if nxt is not None and kn(nxt["t"]) in NOSTART: c += 8
    if n < 2 and not last: c += 6
    if kn(chunk[-1]["t"]) in NOEND and not last: c += 8
    if font.getlength(text_of(chunk)) > MAXW or n > 5: c += 1000
    return c
phr = []
for r in runs:   # best split of each run into 2..5 word one-line chunks (dynamic programming)
    best = [(0.0, [])] + [(1e9, [])] * len(r)
    for j in range(1, len(r) + 1):
        for i in range(max(0, j - 5), j):
            c = best[i][0] + cost(r[i:j], j == len(r), r[j] if j < len(r) else None)
            if c < best[j][0]: best[j] = (c, best[i][1] + [(i, j)])
    for i, j in best[len(r)][1]: phr.append(r[i:j])
# a 1-word phrase joins its shorter neighbour when the result still fits (never "Now" or "down" alone)
k = 0
while k < len(phr):
    p = phr[k]
    if len(p) == 1 and len(phr) > 1:
        prev = phr[k - 1] if k > 0 else None; nxt = phr[k + 1] if k + 1 < len(phr) else None
        opts = []
        if prev and len(prev) < 5 and font.getlength(text_of(prev + p)) <= MAXW and not re.search(r"[.?!]$", prev[-1]["t"]): opts.append(("p", len(prev)))
        if nxt and len(nxt) < 5 and font.getlength(text_of(p + nxt)) <= MAXW and (not re.search(r"[.?!]$", p[0]["t"]) or len(nxt) == 1):
            opts.append(("n", len(nxt)))   # "Stop." never glues onto the next sentence; "Sleep. Steps." may pair
        if opts:
            side = min(opts, key=lambda o: o[1])[0]
            if side == "p": phr[k - 1] = prev + p; del phr[k]; continue
            phr[k + 1] = p + nxt; del phr[k]; continue
    k += 1

# ---- 4. timing: show at first word start, hide at last word end, hold across gaps under 0.3 s
import numpy as np
raw = subprocess.run(["ffmpeg", "-v", "error", "-i", wav, "-f", "s16le", "-"], capture_output=True).stdout
x = np.frombuffer(raw, np.int16).astype(np.float32)
rms = np.sqrt(np.convolve(x * x, np.ones(160) / 160, "same"))[::160]
thr = max(300.0, np.percentile(rms, 60) * 0.25)
def loud(t0, t1): s0, s1 = int(max(0, t0) * 100), int(t1 * 100); return rms[s0:s1].mean() if s1 > s0 else 0
prev_end = 0.0
orig = [p[0]["s"] for p in phr]   # whisper's own starts: a phrase may not take an onset that belongs to the next one
for pi, p in enumerate(phr):   # snap each phrase onto the real voice onset (whisper drifts, up to ~1 s before a splice or long pause)
    if p[0]["s"] < prev_end:   # never start before the previous phrase finished (trim the start only, no chain push)
        p[0]["s"] = min(prev_end, p[0]["e"] - 0.05)
    nxt_s = orig[pi + 1] - 0.15 if pi + 1 < len(phr) else 1e9
    if pi + 1 < len(phr) and rms[int(orig[pi + 1] * 100):int(orig[pi + 1] * 100) + 15].mean() < thr:
        nxt_s = 1e9   # the next phrase starts in silence too: the whole stretch drifted, so moving forward is right
    keep = [(w["s"], w["e"]) for w in p]
    nxt_s = min(nxt_s, next_break(p[0]["s"]) - 0.05)   # never snap across a speaker switch
    s0 = p[0]["s"]; k0 = int(s0 * 100)
    if rms[k0:k0 + 15].mean() < thr:         # starts in silence: move the whole phrase to where the voice starts
        k = k0
        while k < k0 + 20 and rms[k] >= thr: k += 1          # skip the tail of the previous word
        while k < min(len(rms) - 1, k0 + 150) and rms[k:k + 3].mean() < thr: k += 1
        if k < k0 + 150 and k / 100 < nxt_s:
            d = k / 100 - s0
            for w in p: w["s"] += d; w["e"] += d
    elif any((rms[k:k + 30] < thr).all() for k in range(k0, k0 + 15)):   # tail of the last word, then a 0.3 s pause: start after it
        k = next(k for k in range(k0, k0 + 15) if (rms[k:k + 30] < thr).all()) + 30
        while k < min(len(rms) - 1, k0 + 150) and rms[k:k + 3].mean() < thr: k += 1
        if k / 100 < nxt_s:
            d = k / 100 - s0
            for w in p: w["s"] += d; w["e"] += d
    else:                                     # starts mid-word: back up to the onset
        k = k0
        while k > max(0, k0 - 60, int(prev_end * 100)) and rms[k - 1] >= thr: k -= 1
        p[0]["s"] = k / 100
    a1, b1 = int((p[0]["s"] + 0.3) * 100), int(p[-1]["e"] * 100)   # a silence of 0.25 s inside = the phrase already ended
    for k in range(a1, max(a1, b1 - 24)):
        if (rms[k:k + 25] < thr).all():
            p[-1]["e"] = max(p[-1]["s"] + 0.1, k / 100 + 0.05); break
    if p[-1]["e"] - p[0]["s"] < 0.3:   # a snap that leaves the phrase too short to read: undo it (no 1-frame flashes)
        for w, (a0, b0) in zip(p, keep): w["s"], w["e"] = a0, b0
        p[0]["s"] = max(p[0]["s"], prev_end)
    prev_end = p[-1]["e"]
events = []
for i, p in enumerate(phr):
    a = p[0]["s"]; b = p[-1]["e"] + 0.1
    if i + 1 < len(phr):
        nx = phr[i + 1][0]["s"]
        b = nx if nx - b < 0.3 else b
        b = min(b, nx)
    b = min(b, next_break(a))   # the first speaker's last phrase is gone before the second starts
    events.append([a, b, text_of(p)])

if arg("--events"):   # hand-checked phrase timings [[start, end, "text"], ...] replace the automatic ones (hard splices, sped-up audio)
    events = [[float(x[0]), float(x[1]), x[2]] for x in json.load(open(arg("--events")))]
# ---- 5. sync check against the voice's loudness (10 ms frames)
warn = []
for (a, b, t) in events:
    if loud(a, a + 0.15) < thr: warn.append(f"SYNC? starts before the voice: {a:.2f}s {t}")
    elif loud(a - 0.25, a - 0.05) > thr * 1.5 and loud(a - 0.25, a - 0.05) > loud(a, a + 0.15) * 0.9 and events.index([a, b, t]) > 0 \
            and events[events.index([a, b, t]) - 1][1] < a - 0.2:
        warn.append(f"SYNC? voice already going: {a:.2f}s {t}")

# ---- 6. render (header look) and burn, one fixed spot
def png(path, txt, label=""):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ds, dt = ImageDraw.Draw(sh), ImageDraw.Draw(im)
    if txt:
        x0 = (W - font.getlength(txt)) / 2; y0 = H * YC - PX * 0.6
        ds.text((x0, y0 + 3), txt, font=font, fill=(0, 0, 0, 190)); dt.text((x0, y0), txt, font=font, fill=(255, 255, 255, 255))
    if label:
        lf = ImageFont.truetype(FONT, int(PX * 0.55)); lx = (W - lf.getlength(label)) / 2; ly = H * YC - PX * 1.9
        ds.text((lx, ly + 2), label, font=lf, fill=(0, 0, 0, 190)); dt.text((lx, ly), label, font=lf, fill=(255, 255, 255, 230))
    sh = sh.filter(ImageFilter.GaussianBlur(9)); sh = Image.alpha_composite(sh, sh)
    Image.alpha_composite(sh, im).save(path)
dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", src],
                           capture_output=True, text=True).stdout)
# timeline of states (caption text, label) at every boundary
cuts = sorted({0.0, dur} | {e[0] for e in events} | {e[1] for e in events} | {l[0] for l in labels} | {l[1] for l in labels})
def fq(v): return round(v * FPS) / FPS
lines, cache = [], {}
for t0, t1 in zip(cuts, cuts[1:]):
    a, b = fq(t0), fq(t1)
    if b <= a: continue
    mid = (t0 + t1) / 2
    txt = next((e[2] for e in events if e[0] <= mid < e[1]), "")
    lab = next((l[2] for l in labels if l[0] <= mid < l[1]), "")
    key = (txt, lab)
    if key not in cache:
        cache[key] = os.path.join(tmp, f"s{len(cache):04d}.png"); png(cache[key], txt, lab)
    lines += [f"file '{cache[key]}'", f"duration {b - a:.6f}"]
lines.append(lines[-2])
open(os.path.join(tmp, "caps.txt"), "w").write("\n".join(lines) + "\n")
with open(os.path.splitext(out)[0] + ".srt", "w") as f:
    def ts(v): return f"{int(v // 3600):02d}:{int(v % 3600 // 60):02d}:{int(v % 60):02d},{int(v * 1000 % 1000):03d}"
    for i, (a, b, t) in enumerate(events, 1): f.write(f"{i}\n{ts(a)} --> {ts(b)}\n{t}\n\n")
fc = f"[1:v]fps={FPS},format=rgba[cap];[0:v][cap]overlay=0:0:eof_action=pass:format=auto[v]"
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-f", "concat", "-safe", "0", "-i", os.path.join(tmp, "caps.txt"),
                "-filter_complex", fc, "-map", "[v]", "-map", "0:a?", "-c:v", "libx264", "-preset", "medium", "-crf", "17",
                "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", out], check=True)
print(f"{len(events)} phrases, {len(words)} words -> {out}")
print(" | ".join(e[2] for e in events))
for w_ in warn: print(w_)
