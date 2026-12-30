"""Full project video: slides + sniffer scenes + recorded website with captions + original soundtrack."""
import os, json, subprocess
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
OLD = f"{REPO}/demo/pysniff-demo.mp4"
OUT = f"{HERE}/build"; os.makedirs(OUT, exist_ok=True)
W, H = 1280, 720
FD = os.environ.get("FONTS_DIR", os.path.join(HERE, "fonts"))  # Space Grotesk + JetBrains Mono .ttf files
SG = f"{FD}/space-grotesk-700.ttf"; SGM = f"{FD}/space-grotesk-500.ttf"
INTER = "/usr/share/fonts/opentype/inter/Inter-Regular.otf"; INTERB = "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf"
MONO = f"{FD}/jetbrains-mono-400.ttf"; MONOB = f"{FD}/jetbrains-mono-600.ttf"
f = lambda p, s: ImageFont.truetype(p, s)
BG = (13, 17, 23); PANEL = (22, 27, 34); FG = (240, 242, 245); DIM = (139, 148, 158); MINT = (184, 245, 208)
BLUE = (124, 196, 255); PURPLE = (216, 180, 254); ORANGE = (253, 186, 116); YELLOW = (253, 230, 138)
ENC = ["-c:v", "libx264", "-crf", "18", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-r", "30"]
run = lambda *a: subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *a], check=True)

def finish(tmp, name):
    os.rename(tmp, f"{OUT}/{name}.mp4")

def base():
    im = Image.new("RGB", (W, H), BG); d = ImageDraw.Draw(im)
    d.text((W - 56, H - 40), "pysniff", font=f(MONOB, 17), fill=DIM, anchor="rs")
    return im, d

def still(im, name, dur):
    png = f"{OUT}/{name}.png"; im.save(png); tmp = f"{OUT}/{name}.tmp.mp4"
    run("-framerate", "30", "-i", png, "-vf", f"format=yuv420p,loop=-1:1,trim=duration={dur},fade=in:st=0:d=0.4,fade=out:st={dur-0.4}:d=0.4", *ENC, tmp)
    finish(tmp, name)

def wrap(d, text, font, width):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if d.textlength(t, font=font) <= width: cur = t
        else: lines.append(cur); cur = w
    return lines + [cur]

# ---------- 1. title
im, d = base()
d.rectangle((0, 0, W, 8), fill=MINT)
d.text((W // 2, 250), "pysniff", font=f(SG, 92), fill=FG, anchor="mm")
d.text((W // 2, 330), "A packet sniffer, a live demo, and an AI assistant", font=f(INTER, 32), fill=DIM, anchor="mm")
d.text((W // 2, 375), "— the whole project in two minutes", font=f(INTER, 32), fill=DIM, anchor="mm")
tags = [("Python", FG), ("raw sockets", YELLOW), ("TCP · UDP · ICMP", BLUE), ("in-browser AI", MINT)]
tw = [d.textlength(t, font=f(MONOB, 20)) + 34 for t, _ in tags]; x = (W - sum(tw) - 16 * 3) / 2
for (t, c), w in zip(tags, tw):
    d.rounded_rectangle((x, 450, x + w, 494), 10, outline=c, width=2); d.text((x + w / 2, 472), t, font=f(MONOB, 20), fill=c, anchor="mm"); x += w + 16
still(im, "a_title", 5)

# ---------- 2. overview
im, d = base()
d.text((64, 70), "What's in the project", font=f(SG, 46), fill=FG)
cards = [("1", "The sniffer", "sniffer.py reads every packet on a network interface and decodes it layer by layer. Standard-library Python only.", YELLOW),
         ("2", "The live demo", "A website where you make traffic, filter it, and inspect every header and byte — right in your browser.", BLUE),
         ("3", "The AI assistant", "A tiny neural network on the site that answers questions about the project. Nothing leaves your device.", MINT),
         ("4", "On GitHub", "Code, docs, a step-by-step build guide, and automatic deploys with GitHub Pages.", PURPLE)]
for i, (n, t, desc, c) in enumerate(cards):
    x = 64 + (i % 2) * 586; y = 165 + (i // 2) * 235
    d.rounded_rectangle((x, y, x + 566, y + 215), 16, fill=PANEL)
    d.rectangle((x, y + 16, x + 5, y + 199), fill=c)
    d.text((x + 32, y + 24), n, font=f(SG, 34), fill=c); d.text((x + 72, y + 26), t, font=f(SG, 32), fill=FG)
    for k, ln in enumerate(wrap(d, desc, f(INTER, 23), 490)):
        d.text((x + 32, y + 88 + k * 33), ln, font=f(INTER, 23), fill=DIM)
still(im, "b_overview", 8)

# ---------- chapter cards
def chapter(name, num, title, sub, color, dur=3):
    im, d = base()
    d.text((W // 2, 300), f"Part {num}", font=f(SGM, 30), fill=color, anchor="mm")
    d.text((W // 2, 360), title, font=f(SG, 64), fill=FG, anchor="mm")
    d.text((W // 2, 430), sub, font=f(INTER, 26), fill=DIM, anchor="mm")
    d.rectangle((W // 2 - 40, 480, W // 2 + 40, 484), fill=color)
    still(im, name, dur)
chapter("c_ch1", 1, "The sniffer", "How sniffer.py turns raw bytes into readable packets", YELLOW)
chapter("g_ch2", 2, "The live demo", "Everything runs in the browser — let's use it", BLUE)
chapter("i_ch3", 3, "On GitHub", "Open source, documented, deployed automatically", PURPLE)

# ---------- reuse sniffer scenes from the first demo video (same size, fps and encoder)
for name, a, z in [("d_layers", 4.5, 11.5), ("e_socket", 11.5, 18.5), ("e2_parse", 18.5, 26.5), ("f_capture", 33.5, 48.0667)]:
    tmp = f"{OUT}/{name}.tmp.mp4"
    run("-ss", str(a), "-to", str(z), "-i", OLD, "-an", "-vf", "format=yuv420p", *ENC, tmp); finish(tmp, name)

# ---------- website recording with captions
marks = json.load(open(f"{HERE}/rec/marks.json")); START = marks["hero"] - 0.2; END = marks["end"]
CAPS = [
    ("hero", "live", "The project website: video, explanation, source code — and a live demo"),
    ("live", "http", "Try it live: the real capture from this project replays as you scroll in"),
    ("http", "inspect", "“Load a web page” builds a full TCP conversation, byte for byte"),
    ("inspect", "hex", "Click any packet to see every header field the sniffer decodes"),
    ("hex", "filter", "Hover a field to find its exact bytes in the hex dump"),
    ("filter", "https", "Filters work like the command-line flags — the matching command updates live"),
    ("https", "ask", "HTTPS: addresses and ports are visible, but the payload is encrypted"),
    ("ask", "other", "Ask the built-in AI — a tiny neural network running in your browser"),
    ("other", "end", "Off-topic? It says so honestly instead of guessing"),
]
inputs, chain, prevl = [], [], "[0:v]"
for k, (a, z, text) in enumerate(CAPS):
    cap = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(cap); fn = f(INTERB, 27)
    tw = d.textlength(text, font=fn); x0 = (W - tw) / 2 - 26
    d.rounded_rectangle((x0, H - 96, x0 + tw + 52, H - 40), 14, fill=(10, 10, 10, 230), outline=(184, 245, 208, 255), width=2)
    d.text((W / 2, H - 68), text, font=fn, fill=(255, 255, 255, 255), anchor="mm")
    p = f"{OUT}/cap{k}.png"; cap.save(p); inputs += ["-i", p]
    ta, tz = marks[a] - START, marks[z] - START
    chain.append(f"{prevl}[{k+1}:v]overlay=0:0:enable='between(t,{ta:.2f},{tz-0.05:.2f})'[v{k}]"); prevl = f"[v{k}]"
dur = END - START
vf = ";".join([f"[0:v]fps=30,trim=start={START}:duration={dur},setpts=PTS-STARTPTS[s]"] + [c.replace("[0:v]", "[s]", 1) if i == 0 else c for i, c in enumerate(chain)])
vf += f";{prevl}fade=in:st=0:d=0.4,fade=out:st={dur-0.5}:d=0.5,format=yuv420p[out]"
tmp = f"{OUT}/h_site.tmp.mp4"
run("-i", f"{HERE}/rec/site.webm", *inputs, "-filter_complex", vf, "-map", "[out]", *ENC, tmp); finish(tmp, "h_site")

# ---------- GitHub
im, d = base()
d.text((64, 56), "Open source on GitHub", font=f(SG, 46), fill=FG)
d.text((64, 118), "github.com/Ghostedmj/Packet-Sniffer", font=f(MONO, 24), fill=MINT)
d.rounded_rectangle((64, 175, 650, 640), 14, fill=PANEL)
tree = [("sniffer.py", "the packet sniffer"), ("tools/", "test-traffic generator"), ("demo/", "video, capture, .pcap"),
        ("website/", "the live demo site"), ("model/", "AI training + site build"), ("video/", "video renderer"),
        ("docs/", "guides + build log"), (".github/workflows/", "auto-deploy")]
for i, (n, desc) in enumerate(tree):
    y = 200 + i * 53
    d.text((92, y), n, font=f(MONOB, 21), fill=BLUE if n.endswith("/") else FG)
    d.text((620, y + 2), desc, font=f(INTER, 19), fill=DIM, anchor="ra")
x = 690
d.text((x, 180), "Documented", font=f(SG, 28), fill=FG)
for i, t in enumerate(["How it works — every header, byte by byte", "The demo capture, packet by packet", "How the AI assistant was trained",
                       "How I made it — 17 steps, start to finish"]):
    d.ellipse((x, 236 + i * 40, x + 9, 245 + i * 40), fill=MINT); d.text((x + 22, 228 + i * 40), t, font=f(INTER, 21), fill=DIM)
d.text((x, 420), "Deployed automatically", font=f(SG, 28), fill=FG)
for i, t in enumerate(["Every push to main runs GitHub Actions", "and publishes the site to GitHub Pages"]):
    d.text((x, 468 + i * 32), t, font=f(INTER, 21), fill=DIM)
d.rounded_rectangle((x, 548, x + 526, 600), 12, outline=MINT, width=2)
d.text((x + 263, 574), "ghostedmj.github.io/Packet-Sniffer", font=f(MONOB, 21), fill=MINT, anchor="mm")
still(im, "j_github", 8)

# ---------- outro
im, d = base()
d.rectangle((0, H - 8, W, H), fill=MINT)
d.text((W // 2, 220), "Try it live", font=f(SG, 72), fill=FG, anchor="mm")
d.rounded_rectangle((W // 2 - 330, 280, W // 2 + 330, 352), 16, fill=MINT)
d.text((W // 2, 316), "ghostedmj.github.io/Packet-Sniffer", font=f(MONOB, 30), fill=(10, 10, 10), anchor="mm")
d.text((W // 2, 410), "Code and docs: github.com/Ghostedmj/Packet-Sniffer", font=f(INTER, 26), fill=DIM, anchor="mm")
d.text((W // 2, 520), "Only capture traffic on networks you own or are allowed to monitor.", font=f(INTER, 22), fill=DIM, anchor="mm")
d.text((W // 2, 560), "Music: original track composed in code for this video", font=f(INTER, 20), fill=(110, 118, 128), anchor="mm")
still(im, "k_outro", 6.5)

# ---------- join + music
order = ["a_title", "b_overview", "c_ch1", "d_layers", "e_socket", "e2_parse", "f_capture", "g_ch2", "h_site", "i_ch3", "j_github", "k_outro"]
with open(f"{OUT}/list.txt", "w") as fh:
    for n in order: fh.write(f"file '{OUT}/{n}.mp4'\n")
run("-f", "concat", "-safe", "0", "-i", f"{OUT}/list.txt", "-c", "copy", f"{OUT}/silent.mp4")
total = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f"{OUT}/silent.mp4"]))
subprocess.run(["python3", f"{HERE}/music.py", f"{total:.2f}"], check=True)
final = f"{REPO}/demo/pysniff-project-video.mp4"; tmp = final.replace(".mp4", ".tmp.mp4")
run("-i", f"{OUT}/silent.mp4", "-i", f"{HERE}/music.wav", "-map", "0:v", "-map", "1:a", "-c:v", "copy",
    "-af", "loudnorm=I=-16:TP=-1.5:LRA=7", "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-shortest", "-movflags", "+faststart", tmp)
os.rename(tmp, final)
print("done", round(total, 2), "s ->", final)
