#!/bin/bash
# Installs or updates the Clip Farm Kit. Safe to rerun.
cd "$(dirname "$0")" || exit 1
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"

ok() { printf "  ok   %s\n" "$1"; }
miss() { printf "  MISSING  %s\n" "$1"; MISSING=1; }

# Apple developer tools. On a fresh Mac, git, python3 and swift exist only as stand-ins that pop up an
# installer when something runs them. Check the real thing first.
if [ "$(uname)" = "Darwin" ] && ! xcode-select -p >/dev/null 2>&1; then
  miss "Apple developer tools (git, python3 and swift need them)"
  echo "  An installer window is opening. Click Install, accept the license and wait 5 to 15 minutes (about 1 GB)."
  echo "  If no window appears, check behind your other windows and the Dock, or run: xcode-select --install"
  echo "  When it finishes, run setup.sh again."
  xcode-select --install >/dev/null 2>&1
  exit 1
fi

echo "Updating"
if git remote get-url origin 2>/dev/null | grep -q "clip-farm-kit"; then
  git pull -q --rebase origin main 2>/dev/null && ok "latest version" || echo "  (couldn't pull, using what's here)"
else
  echo "  (not a git clone of the kit, skipping update)"
fi

echo "Checking Homebrew"
if ! command -v brew >/dev/null; then
  miss "Homebrew"
  echo "  Open Terminal and paste the install line from brew.sh (it asks for your Mac password, that is normal)."
  echo "  When it finishes, run setup.sh again."
  exit 1
fi
ok "Homebrew"

echo "Installing video tools (first time takes a few minutes)"
for f in ffmpeg yt-dlp whisper-cpp; do
  if brew list --versions "$f" >/dev/null 2>&1; then ok "$f"; else brew install -q "$f" >/dev/null 2>&1 && ok "$f" || miss "$f (run: brew install $f)"; fi
done
brew upgrade -q yt-dlp >/dev/null 2>&1   # YouTube changes often, an old yt-dlp stops downloading

echo "Installing Python parts"
python3 -c "import PIL, numpy" 2>/dev/null || python3 -m pip install -q --user pillow numpy 2>/dev/null || python3 -m pip install -q --user --break-system-packages pillow numpy 2>/dev/null
python3 -c "import PIL, numpy" 2>/dev/null && ok "pillow + numpy" || miss "pillow + numpy (run: python3 -m pip install --user pillow numpy)"

mkdir -p "$HOME/ClipFarm/models" "$HOME/ClipFarm/bin" "$HOME/.claude/skills"

echo "Speech model (about 470 MB, once)"
M="$HOME/ClipFarm/models/ggml-small.en.bin"
if [ -s "$M" ]; then ok "whisper small.en"; else
  curl -L --fail -s -o "$M.part" "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-small.en.bin" && mv "$M.part" "$M" && ok "whisper small.en" || miss "whisper model (check your internet and rerun)"
fi

echo "Person tracker"
swiftc -O skills/clip-farm/scripts/person_box.swift -o "$HOME/ClipFarm/bin/person_box" 2>/dev/null && ok "person_box" || miss "person tracker (needs the Apple developer tools)"

echo "Installing the skill"
for d in skills/*/; do
  n=$(basename "$d")
  [ -f "$d/SKILL.md" ] || continue
  rm -rf "$HOME/.claude/skills/$n" && cp -R "$d" "$HOME/.claude/skills/$n" && ok "/$n"
done
ok "your work folder: ~/ClipFarm"

[ -n "$MISSING" ] && echo "Install what's MISSING, then rerun." || echo "Done. Type /clip-farm check in Claude to start."
