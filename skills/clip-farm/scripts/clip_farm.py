#!/usr/bin/env python3
"""Clip farm: turn long YouTube videos into 9:16 Instagram reels with a hook header and synced captions.

  python3 clip_farm.py check
      tells you anything missing (tools, whisper model, person tracker), one line each

  python3 clip_farm.py pull <youtube video or channel url> --handle <ig handle> [--latest 4]
      downloads each video (max 1080p) to ~/ClipFarm/<handle>/<video_id>/source.mp4 and writes transcript.txt
      (one whole sentence per line, [start-end] text) plus words.json. Skips anything already pulled.
      A channel url takes the newest --latest videos longer than 3 minutes.

  python3 clip_farm.py find <video folder> "<phrase>"
      prints the exact start-end time of every place the phrase is said (use it to set clip start and end)

  python3 clip_farm.py cut <video folder> [--layout both|crop|fit]
      reads <video folder>/picks.json and renders every pick:
        crop  = vertical: video fills the screen under a black header bar with the hook, follows the person
        fit   = the whole 16:9 frame, full width, hook above it and captions under it
        both  = both versions, for the split test (default)
      picks.json = [{"start": 61.2, "end": 118.4, "title": "short name", "hook": "On screen hook"}]
      The hook is required on every clip and shows for the whole clip. No commas, no full stop, 2 lines max.
      Start and end snap to the nearest word, so a clip never starts or ends mid word.
      Writes clips/crop/NN-name.mp4, clips/fit/NN-name.mp4, review.md and sheet.jpg (frames to eyeball).
"""
import argparse, json, os, re, shutil, subprocess, sys, tempfile
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HOME = os.path.expanduser("~/ClipFarm")
HERE = os.path.dirname(os.path.abspath(__file__))
FONT = os.path.join(HERE, "..", "fonts", "instrument-sans-700.ttf")
MODEL = os.path.join(HOME, "models", "ggml-small.en.bin")
PERSON = os.path.join(HOME, "bin", "person_box")
W, H = 1080, 1920
# where things sit, as a fraction of the 1920 px height
BAND = 320   # crop: black header bar the hook sits in, so it never covers the face
LOOK = {
    "crop": {"cap_y": 0.72},
    "fit": {"cap_y": 0.70, "video_mid": 0.45},
}


def run(cmd, **kw):
    return subprocess.run(cmd, check=True, **kw)


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height:format=duration", "-of", "json", path],
                         capture_output=True, text=True, check=True).stdout
    j = json.loads(out)
    return j["streams"][0]["width"], j["streams"][0]["height"], float(j["format"]["duration"])


def fmt(t):
    return f"{int(t // 60)}:{t % 60:05.2f}"


# ---------- check ----------

def check(_):
    bad = 0
    for tool in ["ffmpeg", "ffprobe", "yt-dlp", "whisper-cli"]:
        if shutil.which(tool):
            print(f"  ok   {tool}")
        else:
            print(f"  MISSING  {tool} (run setup.sh)"); bad = 1
    for label, path in [("whisper model", MODEL), ("person tracker", PERSON), ("font", FONT)]:
        if os.path.exists(path):
            print(f"  ok   {label}")
        else:
            print(f"  MISSING  {label} (run setup.sh)"); bad = 1
    try:
        import numpy  # noqa: F401
        print("  ok   numpy")
    except ImportError:
        print("  MISSING  numpy (run setup.sh)"); bad = 1
    print("Ready." if not bad else "Fix what's MISSING, then run check again.")
    sys.exit(bad)


# ---------- pull ----------

def video_urls(url, latest):
    if "watch?v=" in url or "youtu.be/" in url or "/shorts/" in url:
        return [url]
    base = url.rstrip("/")
    if not base.endswith("/videos"):
        base += "/videos"
    out = subprocess.run(["yt-dlp", "--flat-playlist", "--print", "%(id)s\t%(duration)s", "--playlist-end", str(latest * 3), base],
                         capture_output=True, text=True).stdout
    ids = []
    for line in out.splitlines():
        vid, dur = (line.split("\t") + ["NA"])[:2]
        if dur not in ("NA", "None") and float(dur) > 180:
            ids.append(f"https://www.youtube.com/watch?v={vid}")
        if len(ids) >= latest:
            break
    return ids


def transcribe(src, folder):
    """Word level whisper. Writes words.json (every word with its start and end) and transcript.txt with one
    whole sentence per line, so clips can start and end on a sentence."""
    with tempfile.TemporaryDirectory() as tmp:
        wav = os.path.join(tmp, "a.wav")
        run(["ffmpeg", "-v", "error", "-y", "-i", src, "-ac", "1", "-ar", "16000", wav])
        run(["whisper-cli", "-m", MODEL, "-f", wav, "-ml", "1", "-sow", "-dtw", "small.en", "-oj", "-of", os.path.join(tmp, "t"), "-np"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        segs = json.load(open(os.path.join(tmp, "t.json")))["transcription"]
    words = [[round(x["offsets"]["from"] / 1000, 2), round(x["offsets"]["to"] / 1000, 2), x["text"].strip()]
             for x in segs if x["text"].strip() and not x["text"].strip().startswith("[")]
    json.dump(words, open(os.path.join(folder, "words.json"), "w"))
    lines, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        gap = words[i + 1][0] - w[1] if i + 1 < len(words) else 9
        if re.search(r"[.?!]$", w[2]) or gap > 0.9 or len(cur) >= 40:
            lines.append(f"[{cur[0][0]:.2f}-{cur[-1][1]:.2f}] " + " ".join(x[2] for x in cur)); cur = []
    open(os.path.join(folder, "transcript.txt"), "w").write("\n".join(lines) + "\n")
    return len(lines)


def snap(folder, a, b):
    """Move a cut onto real word boundaries: start up to 0.15 s before the first word (never into the word before),
    end up to 0.3 s after the last (never into the word after)."""
    wp = os.path.join(folder, "words.json")
    if not os.path.exists(wp):
        return a, b
    words = json.load(open(wp))
    first = min(words, key=lambda w: abs(w[0] - a))
    inside = [w for w in words if w[0] >= first[0] - 0.01 and w[1] <= b + 0.6]
    last = min(inside or words, key=lambda w: abs(w[1] - b))
    nxt = [w for w in words if w[0] > last[1]]
    end = last[1] + 0.3
    if nxt:
        end = min(end, nxt[0][0] - 0.05)
    prev = [w for w in words if w[1] <= first[0] + 0.01 and w is not first]
    start = max(first[0] - 0.15, min(prev[-1][1], first[0]) if prev else 0, 0)
    return start, end


def pull(args):
    for url in video_urls(args.url, args.latest):
        vid = re.search(r"(?:v=|youtu\.be/|shorts/)([\w-]{11})", url).group(1)
        folder = os.path.join(HOME, args.handle.lstrip("@"), vid)
        os.makedirs(folder, exist_ok=True)
        src = os.path.join(folder, "source.mp4")
        if not os.path.exists(src):
            run(["yt-dlp", "-q", "--no-warnings", "-f", "bv*[height<=1080][vcodec^=avc1]+ba/bv*[height<=1080]+ba/b",
                 "--merge-output-format", "mp4", "--write-info-json", "-o", os.path.join(folder, "source.%(ext)s"), url])
        tpath = os.path.join(folder, "transcript.txt")
        n = transcribe(src, folder) if not os.path.exists(tpath) else sum(1 for _ in open(tpath))
        info = os.path.join(folder, "source.info.json")
        title = json.load(open(info)).get("title", "") if os.path.exists(info) else ""
        print(f"{folder}  |  {title}  |  {n} segments")


# ---------- cut ----------

def person_center_x(src, a, b):
    """Median horizontal centre of the person over 7 frames of the clip, 0 to 1. 0.5 when nobody is found."""
    xs = []
    with tempfile.TemporaryDirectory() as tmp:
        frames = []
        for i in range(7):
            f = os.path.join(tmp, f"f{i}.jpg")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{a + (b - a) * (i + 0.5) / 7:.2f}", "-i", src,
                            "-frames:v", "1", "-vf", "scale=640:-2", f])
            if os.path.exists(f):
                frames.append(f)
        out = subprocess.run([PERSON] + frames, capture_output=True, text=True).stdout if frames else ""
    for line in out.splitlines():
        p = line.split()
        if len(p) >= 5 and p[1] != "none":
            xs.append((float(p[1]) + float(p[3])) / 2)
    return sorted(xs)[len(xs) // 2] if xs else 0.5


def _heard(src, t0, dur):
    """Words whisper hears in src from t0 for dur seconds, normalised."""
    with tempfile.TemporaryDirectory() as tmp:
        wav = os.path.join(tmp, "a.wav")
        run(["ffmpeg", "-v", "error", "-y", "-ss", f"{max(t0, 0):.3f}", "-t", f"{dur:.3f}", "-i", src, "-ac", "1", "-ar", "16000", wav])
        r = subprocess.run(["whisper-cli", "-m", MODEL, "-f", wav, "-nt", "-np"], capture_output=True, text=True)
    return [x for x in (re.sub(r"[^a-z0-9']", "", w.lower()) for w in r.stdout.split()) if x]


def verify_edges(folder, src, a, b):
    """Listen to the first 3 s of the cut. If the first word picked is not among the first 4 words heard, it got
    clipped: start 0.1 s earlier and listen again, up to 0.5 s. Never moves the start later (whisper is noisy on
    3 s windows, a lone "so" before the first word is harmless, a missing word is not)."""
    wp = os.path.join(folder, "words.json")
    if not os.path.exists(wp):
        return a, b, ""
    norm = lambda t: re.sub(r"[^a-z0-9']", "", t.lower())
    inside = [x for x in (norm(w[2]) for w in json.load(open(wp)) if w[0] >= a - 0.05 and w[1] <= b + 0.05) if x]
    if len(inside) < 3:
        return a, b, ""
    for i in range(6):
        if inside[0] in _heard(src, a, 3.0)[:4]:
            return a, b, ""
        if i < 5:
            a -= 0.1
    return a + 0.5, b, "the first word may be clipped"


def hook_lines(text):
    """Fit the hook on at most 2 lines: 74 px, shrinking to 56 px. None if it still doesn't fit."""
    for px in range(74, 55, -2):
        font = ImageFont.truetype(FONT, px)
        if font.getlength(text) <= W - 140:
            return [text], font, px
        ws = text.split()
        best = min(((max(font.getlength(" ".join(ws[:k])), font.getlength(" ".join(ws[k:]))), k) for k in range(1, len(ws))), default=None)
        if best and best[0] <= W - 140:
            k = best[1]
            return [" ".join(ws[:k]), " ".join(ws[k:])], font, px
    return None


def hook_png(text, path, layout, video_top=None):
    """White hook with a soft shadow. crop: centred in the black bar. fit: sits just above the video."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    lines, font, px = hook_lines(text)
    step = int(px * 1.1)
    block = step * len(lines)
    y0 = (BAND - block) // 2 + 4 if layout == "crop" else video_top - block - 48
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    txt = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ds, dt = ImageDraw.Draw(sh), ImageDraw.Draw(txt)
    y = y0
    for ln in lines:
        x = (W - font.getlength(ln)) / 2
        ds.text((x, y + 3), ln, font=font, fill=(0, 0, 0, 200))
        dt.text((x, y), ln, font=font, fill=(255, 255, 255, 255))
        y += step
    sh = sh.filter(ImageFilter.GaussianBlur(9))
    img = Image.alpha_composite(Image.alpha_composite(img, sh), txt)
    img.save(path)


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:40] or "clip"


def render(src, vw, vh, a, b, layout, hook, out, tmp):
    raw = os.path.join(tmp, f"raw-{layout}.mp4")
    png = os.path.join(tmp, f"hook-{layout}.png")
    look = LOOK[layout]
    vh_out = int(W * vh / vw) // 2 * 2
    top = int(H * LOOK["fit"]["video_mid"] - vh_out / 2)
    hook_png(hook, png, layout, video_top=top)
    if layout == "crop":
        cw = min(int(vh * W / (H - BAND)) // 2 * 2, vw)
        x = int(min(max(person_center_x(src, a, b) * vw - cw / 2, 0), vw - cw)) // 2 * 2
        vf = f"[0:v]crop={cw}:{vh}:{x}:0,scale={W}:{H - BAND}:flags=lanczos,pad={W}:{H}:0:{BAND}:black,setsar=1[v0]"
    else:
        vf = f"[0:v]scale={W}:{vh_out}:flags=lanczos,pad={W}:{H}:0:{top}:black,setsar=1[v0]"
    run(["ffmpeg", "-v", "error", "-y", "-ss", f"{a:.3f}", "-to", f"{b:.3f}", "-i", src, "-loop", "1", "-i", png,
         "-filter_complex", vf + ";[v0][1:v]overlay=0:0:shortest=1,format=yuv420p[v]",
         "-map", "[v]", "-map", "0:a", "-r", "30", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
         "-c:a", "aac", "-b:a", "192k", "-af", "afade=t=in:d=0.05", "-shortest", raw])
    r = subprocess.run([sys.executable, os.path.join(HERE, "captions.py"), raw, out, "--y", str(look["cap_y"])],
                       capture_output=True, text=True)
    if r.returncode != 0:
        shutil.copy(raw, out)
        return ["captions failed, the clip has no captions: " + r.stderr.strip()[-300:]]
    return [l.strip() for l in r.stdout.splitlines() if "SYNC?" in l]


def sheet(paths, out):
    """One row per clip: 3 frames of each version, to eyeball framing, hook and captions fast."""
    rows = []
    for p in paths:
        _, _, dur = probe(p)
        frames = []
        for t in (1.0, dur / 2, max(dur - 2, 0)):
            f = p + f".{t:.0f}.jpg"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", p, "-frames:v", "1", "-vf", "scale=270:480", f])
            frames.append(Image.open(f)); os.remove(f)
        row = Image.new("RGB", (270 * 3, 480)); [row.paste(im, (i * 270, 0)) for i, im in enumerate(frames)]
        rows.append(row)
    if rows:
        cols = 2 if len(rows) > 1 else 1
        n = (len(rows) + cols - 1) // cols
        img = Image.new("RGB", (810 * cols + 20 * (cols - 1), 480 * n + 20 * (n - 1)), (40, 40, 40))
        for i, r in enumerate(rows):
            img.paste(r, ((i % cols) * 830, (i // cols) * 500))
        img.save(out, quality=82)


def cut(args):
    folder = os.path.abspath(args.folder)
    src = os.path.join(folder, "source.mp4")
    picks = json.load(open(os.path.join(folder, "picks.json")))
    for p in picks:
        h = (p.get("hook") or "").strip()
        if not h:
            sys.exit(f"Every clip needs a hook. Missing on: {p.get('title')}")
        if "," in h or h.endswith("."):
            sys.exit(f"No commas and no full stop in a hook: {h}")
        if not hook_lines(h):
            sys.exit(f"Hook too long for 2 lines, make it shorter: {h}")
    vw, vh, _ = probe(src)
    layouts = ["crop", "fit"] if args.layout == "both" else [args.layout]
    segs = [l for l in open(os.path.join(folder, "transcript.txt")) if l.startswith("[")]
    review, made = [f"# Clips from {os.path.basename(folder)}\n\nSplit test: alternate the looks across different clips (crop one day, fit the next), then compare after 2 weeks. Never post the same clip twice.\n"], []
    for n, p in enumerate(picks, 1):
        a, b = snap(folder, float(p["start"]), float(p["end"]))
        a, b, edge = verify_edges(folder, src, a, b)
        name = f"{n:02d}-{slug(p['title'])}"
        notes = [f"edges: {edge}"] if edge else []
        with tempfile.TemporaryDirectory() as tmp:
            for lay in layouts:
                os.makedirs(os.path.join(folder, "clips", lay), exist_ok=True)
                out = os.path.join(folder, "clips", lay, name + ".mp4")
                for s in render(src, vw, vh, a, b, lay, p["hook"].strip(), out, tmp):
                    notes.append(f"{lay}: {s}")
                made.append(out)
                print(out)
        wp = os.path.join(folder, "words.json")
        said = (" ".join(w[2] for w in json.load(open(wp)) if w[0] >= a and w[1] <= b + 0.05) if os.path.exists(wp) else
                " ".join(l.split("] ", 1)[1].strip() for l in segs
                         if float(l[1:].split("-")[0]) >= a - 0.5 and float(l[1:].split("]")[0].split("-")[1]) <= b + 0.5))
        review.append(f"## {n}. {p['title']}\n\n- Hook: {p['hook']}\n- Source: {fmt(a)} to {fmt(b)} ({b - a:.0f}s)\n"
                      + "".join(f"- clips/{lay}/{name}.mp4\n" for lay in layouts)
                      + (f"- Check these caption moments: {'; '.join(notes)}\n" if notes else "- Captions: sync check clean\n")
                      + f"\n> {said}\n")
    open(os.path.join(folder, "review.md"), "w").write("\n".join(review))
    sheet(made, os.path.join(folder, "sheet.jpg"))
    print(os.path.join(folder, "review.md"))


def find(args):
    """Print the start and end time of every place a phrase is said, from words.json."""
    words = json.load(open(os.path.join(os.path.abspath(args.folder), "words.json")))
    norm = lambda t: re.sub(r"[^a-z0-9']", "", t.lower())
    want = [norm(x) for x in args.phrase.split() if norm(x)]
    toks = [norm(w[2]) for w in words]
    hits = 0
    for i in range(len(toks) - len(want) + 1):
        if toks[i:i + len(want)] == want:
            j = i + len(want) - 1
            print(f"{words[i][0]:.2f}-{words[j][1]:.2f}  ...{' '.join(w[2] for w in words[max(i - 4, 0):i])} [{' '.join(w[2] for w in words[i:j + 1])}] {' '.join(w[2] for w in words[j + 1:j + 5])}...")
            hits += 1
    if not hits:
        print("not found, try fewer words")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    p1 = sub.add_parser("pull"); p1.add_argument("url"); p1.add_argument("--handle", required=True); p1.add_argument("--latest", type=int, default=4)
    p3 = sub.add_parser("find"); p3.add_argument("folder"); p3.add_argument("phrase")
    p2 = sub.add_parser("cut"); p2.add_argument("folder"); p2.add_argument("--layout", choices=["both", "crop", "fit"], default="both")
    a = ap.parse_args()
    {"check": check, "pull": pull, "cut": cut, "find": find}[a.cmd](a)
