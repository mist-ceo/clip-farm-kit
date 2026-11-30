---
name: clip-farm
description: "Use when the coach or his editor wants Instagram reels cut from his long YouTube videos: '/clip-farm', 'clip farm', 'clip my latest videos', 'clip this video', a YouTube link plus 'clip it'. Downloads the videos, reads the transcripts, picks the moments that stand on their own, writes a strong hook for each, renders every clip twice (full screen vertical and full frame) with synced captions for a split test, and hands back a review sheet. Nothing is posted."
---

# Clip Farm

`/clip-farm check` · `/clip-farm <video or channel link>` · `/clip-farm latest`

Read `CLAUDE.md` in the kit folder first.

Helper: `python3 ~/.claude/skills/clip-farm/scripts/clip_farm.py`. Work folder: `~/ClipFarm/<handle>/<video_id>/`.

```
~/ClipFarm/<handle>/
  profile.md        channel link, IG handle, what the coach teaches, who it's for, words he uses (written once at first run)
  <video_id>/
    source.mp4      the downloaded video
    transcript.txt  [start-end] text, one line per sentence (or 40 words when the speaker doesn't pause)
    words.json      every word with its exact start and end
    picks.json      the clips you chose (you write this)
    clips/crop/     full screen 9:16 versions
    clips/fit/      full frame versions, hook above, captions under
    review.md       every clip: hook, timestamps, what is said, caption check
    sheet.jpg       3 frames per clip to eyeball fast
```

## check

Run `clip_farm.py check`. Anything MISSING: tell the user to run setup.sh in the kit folder, in one line.

## First run (no profile.md yet)

Ask in one message: the YouTube channel link, the coach's Instagram handle, and who his clients are in one sentence. Write `profile.md`. Then read the coach's 10 most viewed Instagram reels captions if the user pastes them, so hooks sound like him.

## Each run

1. **Pull.** `clip_farm.py pull <link> --handle <handle> --latest 4` (or the one video they sent). Downloads are slow, run it in the background and tell the user it's downloading.
2. **Pick.** Read the whole `transcript.txt` and choose 3 to 6 moments per video (rules below). For each one, get the exact times with `clip_farm.py find <video folder> "first words of the clip"` and `find ... "last words of the clip"`: the start is the first word's start, the end is the last word's end. Write `picks.json`. The cut snaps to word boundaries on its own.
3. **Cut.** `clip_farm.py cut <video folder>` renders both versions of every clip.
4. **Look.** Open `sheet.jpg` and check every row: the person is in frame on the crop version, the hook reads, captions sit clear of the face, nothing important is cut off. Read `review.md`: any line under "Check these caption moments" means play that clip at that second and confirm the words match the voice. Fix and re-cut what's wrong.
5. **Hand off.** Show the user the review sheet path and the list: hook, length, both file paths per clip. Remind them of the split test: alternate the looks across different clips (crop one day, fit the next, same time of day, swap the next week), then compare average views and comments per look after 2 weeks and keep the winner. Never post the same clip twice. Nothing gets posted from here.

## latest

Read the channel link from `profile.md`, run `pull <channel> --handle <handle> --latest 4`, and skip any video folder that already has a `clips/` folder. Then pick, cut, look and hand off as above for the new ones only.

## Picking rules

- **Stands on its own.** A stranger who never saw the video gets it. No "like I said", "as we saw", "in this next part". Cut those openers off or skip the moment.
- **Starts on the strongest line.** A claim, a callout or a question. Never on setup, "so", "um" or a greeting.
- **Ends on the payoff.** Cut right after the point lands, on a sentence end. No sign-off, no "subscribe", no "link in the description".
- **30 to 90 seconds.** Longer explanations do well, but every second has to earn its place.
- **Cut on words, not on transcript lines.** Lines can split a sentence. Use `find` for the first and last words, and check the 4 words before the start are not part of the same sentence (no "and so", "but" or "because" left hanging).
- **One idea per clip.** Two ideas means two clips.
- **Playing examples** are fine when the talk right before sets them up inside the same clip.

## Hook rules (every clip has one, it shows for the whole clip)

- 3 to 8 words, fits on 2 lines (the cut refuses longer ones), the reason to keep watching, in the coach's words.
- Call out the viewer or name the result: "Stop sliding around to find the note", "Why you still can't play by ear", "The 5 chord has one note that gives it away".
- No commas, no full stop, no emojis, no hashtags. Question marks are fine.
- Never promise something the clip doesn't deliver.
- Never the same hook twice across the coach's clips.

## picks.json

```json
[{"start": 61.2, "end": 118.4, "title": "chromatic sliding", "hook": "Stop sliding around to find the note"}]
```

## Never

- Never post, schedule or upload anywhere. The user does that.
- Never download videos from a channel that isn't the coach's own.
- No em dashes anywhere.
