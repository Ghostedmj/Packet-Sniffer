# The videos

There are two videos:

| File | Length | What it is |
|---|---|---|
| [`demo/pysniff-project-video.mp4`](../demo/pysniff-project-video.mp4) | 2:13 | **Project video**: the whole project, including the live website and AI assistant filmed in use, with captions and an original soundtrack. Shown on the website. |
| [`demo/pysniff-demo.mp4`](../demo/pysniff-demo.mp4) | 1:01 | **Build demo**: how the sniffer is built and a replay of the real capture. Silent. |

## Project video

![Project video title](img/project-video.jpg)

### Scenes

| Time | Scene |
|---|---|
| 0:00 | Title |
| 0:05 | What's in the project: the sniffer, the live demo, the AI assistant, GitHub |
| 0:13 | **Part 1 — The sniffer**: header layers, opening the raw socket, unpacking headers with `struct`, the real loopback capture |
| 0:52 | **Part 2 — The live demo**: the website filmed in use, with captions: the real capture replaying, a web page load, the packet inspector, field-to-byte highlighting, filters, HTTPS, and the AI assistant |
| 1:55 | **Part 3 — On GitHub**: repo layout, docs, automatic deploys |
| 2:06 | Outro with the live demo URL |

### How it's made

All three scripts are in [`video/project/`](../video/project/).

1. **[`record_site.py`](../video/project/record_site.py) films the website.** Playwright drives headless Chrome through a scripted tour (scroll, click, hover, type) while its screen recorder captures 1280×720 video. A drawn cursor follows the mouse so viewers can see the clicks, and the script logs when each step happens so captions can be timed to it.
2. **[`music.py`](../video/project/music.py) composes the soundtrack** (see below).
3. **[`make_project_video.py`](../video/project/make_project_video.py) assembles everything.** It draws the title, overview, chapter, GitHub and outro slides with Pillow; reuses the sniffer scenes from the build demo; overlays timed captions on the website recording; joins every scene with the concat demuxer (no re-encoding); then renders music to the exact length and muxes it in, normalised to −16 LUFS.

### The soundtrack

The music is an **original composition generated entirely by code** in [`music.py`](../video/project/music.py). It uses no samples, loops or third-party recordings: every sound is synthesized from basic waveforms with NumPy.

- 100 BPM, A minor, chord loop Am – F – C – G – Am – F – G – Em
- **Pad**: detuned sawtooth waves through a low-pass filter
- **Arpeggio**: plucked triangle waves on 8th notes, panned left and right
- **Bass**: sine plus a soft sawtooth, pulsing on 8th notes
- **Lead**: a simple sine melody with vibrato in the middle sections
- **Drums**: a pitch-swept sine kick, filtered-noise snare and hi-hats
- **Mix**: stereo delay, a 42 Hz high-pass to keep the low end clean, soft clipping, fade in and out

It builds in layers: pad only under the title, arpeggio then bass then drums as Part 1 starts, a short drum break, the lead melody under the live demo, then drums drop out for the outro. The track on its own is [`demo/soundtrack.mp3`](../demo/soundtrack.mp3).

### Rebuilding it

```bash
pip install numpy scipy pillow playwright && playwright install chromium
# fonts: put Space Grotesk (500, 700) and JetBrains Mono (400, 600) .ttf files in video/project/fonts/
# and the matching .woff2 files in a copy of website/ under f/, then serve that copy:
cd /path/to/website-copy && python3 -m http.server 8771 &
python3 video/project/record_site.py          # films the site -> video/project/rec/
python3 video/project/make_project_video.py   # -> demo/pysniff-project-video.mp4
cp demo/pysniff-project-video.mp4 website/demo.mp4
```

Set `CHROME` to your Chrome path if it isn't `/usr/bin/google-chrome`, or `FONTS_DIR` if the fonts live elsewhere.

---

## Build demo


[`demo/pysniff-demo.mp4`](../demo/pysniff-demo.mp4) — 1:01, 1280×720, 30 fps, H.264, no audio, ~750 KB.

It's made of animated slides drawn with code, not a screen recording. The terminal scene replays the real sniffer output from [`demo/capture.txt`](../demo/capture.txt) line by line.

### Scenes

| # | Scene | Length | Content |
|---|---|---|---|
| 1 | Title | 4.5 s | "Building a packet sniffer" and the layer tags |
| 2 | How it works | 7 s | Ethernet → IPv4 → TCP → payload, with sizes and fields |
| 3 | Step 1 | 7 s | Opening the raw socket |
| 4 | Step 2 | 8 s | Unpacking headers with `struct` |
| 5 | Step 3 | 7 s | Filters and the pcap writer |
| 6 | Live demo | ~14.5 s | Command typed out, then the 14 captured packets appear one by one |
| 7 | Reading the capture | 9 s | What the UDP, ICMP, handshake, PSH and FIN packets mean |
| 8 | Outro | 4.5 s | Example command and a responsible-use note |

![Code step scene](img/video-code-step.jpg)

### How it's rendered

[`video/make_video.py`](../video/make_video.py):

1. **Draws each slide with Pillow** at 1280×720 using Inter for text and DejaVu Sans Mono for code. Code gets a small regex-based syntax highlighter (comments, strings, keywords, numbers).
2. **Encodes still scenes with FFmpeg** by looping one PNG for the scene's length, with 0.4 s fade in/out:
   ```
   ffmpeg -framerate 30 -i scene.png \
     -vf "format=yuv420p,loop=-1:1,trim=duration=7,fade=in:st=0:d=0.4,fade=out:st=6.6:d=0.4" \
     -c:v libx264 -crf 18 -preset veryfast -pix_fmt yuv420p scene.mp4
   ```
3. **Builds the terminal scene** as a sequence of images — one per typed character pair and one per new output line — and gives each a duration in an FFmpeg concat list, so the typing and scrolling are timed without rendering every frame by hand.
4. **Joins all scenes** with the concat demuxer and `-c copy` (no re-encoding), plus `-movflags +faststart` so it starts playing before it has fully downloaded.

Every scene uses identical encoder settings so they can be joined without re-encoding.

### Rebuilding it

Requirements: Python 3, Pillow, FFmpeg, and the Inter and DejaVu fonts. On Debian/Ubuntu:

```bash
sudo apt install ffmpeg fonts-dejavu fonts-inter
pip install pillow
python3 video/make_video.py
```

Font paths are set at the top of the script (`INTER`, `MONO` …); change them if your fonts live elsewhere. Intermediate files go to `video/build/` (ignored by git). The output overwrites `demo/pysniff-demo.mp4`. (The website now shows the project video instead.)

To show a different capture, replace `demo/capture.txt` with new sniffer output and edit the command string `cmd` in the script.
