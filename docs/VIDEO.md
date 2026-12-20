# The demo video

[`demo/pysniff-demo.mp4`](../demo/pysniff-demo.mp4) — 1:01, 1280×720, 30 fps, H.264, no audio, ~750 KB.

It's made of animated slides drawn with code, not a screen recording. The terminal scene replays the real sniffer output from [`demo/capture.txt`](../demo/capture.txt) line by line.

## Scenes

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

## How it's rendered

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

## Rebuilding it

Requirements: Python 3, Pillow, FFmpeg, and the Inter and DejaVu fonts. On Debian/Ubuntu:

```bash
sudo apt install ffmpeg fonts-dejavu fonts-inter
pip install pillow
python3 video/make_video.py
```

Font paths are set at the top of the script (`INTER`, `MONO` …); change them if your fonts live elsewhere. Intermediate files go to `video/build/` (ignored by git). The output overwrites `demo/pysniff-demo.mp4`; copy it to `website/demo.mp4` to update the site.

To show a different capture, replace `demo/capture.txt` with new sniffer output and edit the command string `cmd` in the script.
