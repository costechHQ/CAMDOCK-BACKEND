---
name: captions
description: Make animated kinetic captions on a green screen (to chroma-key over a talking-head video) from an audio file and an optional exact script. Use when the user asks for captions, subtitles, kinetic text or "text on green screen" in the Orquma, Anton one-word, or pink-and-white styles. Output is an MP4 (1080x1920, audio included) plus an editable .ass file.
---

# /captions

Generates word-timed, animated captions on a pure green (`#00FF00`) background so the user can key them out
(Ultra Key / Chroma Key) over their own video. The user normally uploads only the **audio** (full videos are
too big to attach) and pastes the **exact script**.

## Run it

```bash
python3 .claude/skills/captions/captions.py \
  --audio /path/to/audio.mp3 --script script.txt \
  --style orquma --track -40 --glow 0.5 --out out/orquma_v3
```

- `--style orquma|anton|pinkwhite` (see below), `--track` in 1/1000 em (editor units; `-40` = -0.04 em),
  `--glow 0..1` (orquma only; `0` removes it), `--res 1080x1920`, `--fps 30`.
- Without `--script` it uses the raw speech-recognition text (expect misheard words; ask for the real script).
- Put outputs in `out/` and send them with SendUserFile (`display: attach`). `out/` is git-ignored locally via
  `.git/info/exclude`; do **not** commit user media unless asked (a push of it was blocked once).

## Styles

| style | look |
|---|---|
| `orquma` | From the user's Orquma template: blocks of 1-3 lines, left-aligned at mid-height. Small filler words, medium normal words, one big bold **hero** word per block. Inter SemiBold/ExtraBold, white, word-by-word fade-in with slight scale, soft white glow. |
| `anton` | One word at a time, centred ~60% down, **Anton**, quick pop (72% -> 108% -> 100%), larger **red** hero words, faint shadow. |
| `pinkwhite` | First sample: 1-3 word phrases, bold Inter, white with **magenta UPPERCASE** emphasis words, word pop, slow upward drift, drop shadow. |

## Setup (once per environment)

1. `pip install faster-whisper pillow` (ffmpeg and the Inter font are already in the image).
2. The Whisper `small` model downloads from Hugging Face. The network must allow `huggingface.co`,
   `cas-bridge.xethub.hf.co`, `cas-server.xethub.hf.co`, `transfer.xethub.hf.co`, `us.aws.cdn.hf.co`,
   `cdn-lfs.huggingface.co`, `cdn-lfs-us-1.hf.co`. If blocked, propose these with `update_environment` (needs the user's approval).
3. Anton is bundled in `fonts/Anton-Regular.ttf` (OFL, from github.com/google/fonts).
4. `faster-whisper` can fail on `av` version mismatches when given a file path; the script avoids that by decoding with ffmpeg.

## Gotchas learned

- **Tracking units:** treat the user's number as 1/1000 em. `-145` on Anton overlaps every letter (unreadable); Anton is
  already tight, so ~`-20` is the readable "just touching" equivalent. Show a comparison and ask which editor's scale they use.
- **Glow/shadow fringe:** semi-transparent white glow or dark shadow can leave a fringe after keying. Offer `--glow 0` or lower.
- **Fades:** avoid fade-outs that leave semi-transparent grey text on green (keys badly); the scripts use hard or very short cuts.
- **Script alignment:** the script is aligned to the ASR words with difflib; unmatched words (numbers like "12:2") get
  interpolated timing. The log prints how many aligned directly, tell the user which part is estimated.
- Always check 3-6 rendered frames (`ffmpeg -vf select=...,tile`) before sending; a frame or two mid-fade can look faint, that's normal.
- Reference videos can only be analysed by frames (scene cuts, contact sheets); copy layout, size hierarchy and animation, and say the
  exact font cannot be identified from video.
