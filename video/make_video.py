import os, re, subprocess, shutil
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
from PIL import Image, ImageDraw, ImageFont

W, H = 1280, 720
OUT = os.path.join(ROOT, "video", "build")
os.makedirs(OUT, exist_ok=True)

INTER = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
INTER_R = "/usr/share/fonts/opentype/inter/Inter-Regular.otf"
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
MONO_B = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
f = lambda p, s: ImageFont.truetype(p, s)

BG = (13, 17, 23); PANEL = (22, 27, 34); FG = (230, 237, 243); DIM = (139, 148, 158)
GREEN = (63, 185, 80); BLUE = (88, 166, 255); ORANGE = (240, 136, 62); PURPLE = (188, 140, 255)
YELLOW = (227, 179, 65); RED = (248, 81, 73)
PROTO_COL = {"TCP": BLUE, "UDP": PURPLE, "ICMP": ORANGE}

ENC = ["-c:v", "libx264", "-crf", "18", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-r", "30"]


def base(step=None, title=None):
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    if title:
        if step:
            d.text((60, 44), step, font=f(INTER, 20), fill=GREEN)
        d.text((60, 72), title, font=f(INTER, 40), fill=FG)
    d.text((W - 60, H - 40), "pysniff", font=f(MONO_B, 18), fill=DIM, anchor="rs")
    return im, d


def still(im, name, dur):
    png = f"{OUT}/{name}.png"; im.save(png)
    tmp = f"{OUT}/{name}.tmp.mp4"
    vf = f"format=yuv420p,loop=-1:1,trim=duration={dur},fade=in:st=0:d=0.4,fade=out:st={dur-0.4}:d=0.4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", "30", "-i", png, "-vf", vf, *ENC, tmp], check=True)
    os.rename(tmp, f"{OUT}/{name}.mp4")


KW = r"\b(?:def|return|import|for|in|if|not|and|or|None|class|while|try|except|with|as|from)\b"


def code_line(d, x, y, line, font):
    """Very small Python highlighter: comments, strings, keywords, numbers."""
    if "#" in line and not re.search(r"[\"'].*#.*[\"']", line):
        code, com = line.split("#", 1); com = "#" + com
    else:
        code, com = line, ""
    tokens = re.split(r"(\"[^\"]*\"|'[^']*'|" + KW + r"|\b0x[0-9A-Fa-f]+\b|\b\d+\b)", code)
    for t in tokens:
        if not t:
            continue
        if t[0] in "\"'":
            col = GREEN
        elif re.fullmatch(KW, t):
            col = PURPLE
        elif re.fullmatch(r"0x[0-9A-Fa-f]+|\d+", t):
            col = ORANGE
        else:
            col = FG
        d.text((x, y), t, font=font, fill=col)
        x += d.textlength(t, font=font)
    if com:
        d.text((x, y), com, font=font, fill=DIM)


def code_scene(name, step, title, lines, note, dur):
    im, d = base(step, title)
    d.rounded_rectangle((60, 140, W - 60, 560), 14, fill=PANEL)
    font = f(MONO, 21)
    for i, ln in enumerate(lines):
        code_line(d, 90, 168 + i * 32, ln, font)
    d.text((60, 590), note, font=f(INTER_R, 24), fill=DIM)
    still(im, name, dur)


# ---------------------------------------------------------------- 1 title
im, d = base()
d.text((W // 2, 270), "Building a packet sniffer", font=f(INTER, 64), fill=FG, anchor="mm")
d.text((W // 2, 345), "in ~150 lines of standard-library Python", font=f(INTER_R, 30), fill=DIM, anchor="mm")
labels = [("Ethernet", DIM), ("IPv4", YELLOW), ("TCP / UDP / ICMP", BLUE), ("payload", GREEN)]
tot = sum(d.textlength(l, font=f(MONO_B, 22)) + 36 for l, _ in labels) + 18 * (len(labels) - 1)
x = (W - tot) / 2
for lab, col in labels:
    w = d.textlength(lab, font=f(MONO_B, 22)) + 36
    d.rounded_rectangle((x, 430, x + w, 478), 10, outline=col, width=2)
    d.text((x + w / 2, 454), lab, font=f(MONO_B, 22), fill=col, anchor="mm")
    x += w + 18
still(im, "s1_title", 4.5)

# ---------------------------------------------------------------- 2 layers
im, d = base("HOW IT WORKS", "A frame is layers of headers")
rows = [
    ("Ethernet header", "14 bytes", "dst MAC · src MAC · EtherType (0x0800 = IPv4)", DIM, 0),
    ("IPv4 header", "20+ bytes", "version · TTL · protocol · src IP · dst IP", YELLOW, 40),
    ("TCP header", "20+ bytes", "src port · dst port · seq · flags (SYN, ACK…)", BLUE, 80),
    ("Payload", "rest", 'e.g.  "GET /sniffer.py HTTP/1.1"', GREEN, 120),
]
for i, (n, size, desc, col, indent) in enumerate(rows):
    y = 160 + i * 98
    d.rounded_rectangle((60 + indent, y, W - 60, y + 80), 12, fill=PANEL, outline=col, width=2)
    d.text((90 + indent, y + 14), n, font=f(INTER, 26), fill=col)
    d.text((W - 90, y + 16), size, font=f(MONO, 20), fill=DIM, anchor="ra")
    d.text((90 + indent, y + 48), desc, font=f(MONO, 19), fill=FG)
d.text((60, 600), "The sniffer strips one header at a time and hands the rest to the next parser.",
       font=f(INTER_R, 24), fill=DIM)
still(im, "s2_layers", 7)

# ---------------------------------------------------------------- 3-5 code
code_scene("s3_socket", "STEP 1", "Open a raw socket", [
    "ETH_P_ALL = 0x0003          # every protocol",
    "",
    "sock = socket.socket(socket.AF_PACKET,",
    "                     socket.SOCK_RAW,",
    "                     socket.ntohs(ETH_P_ALL))",
    "sock.bind((\"lo\", 0))         # pick an interface",
    "",
    "while True:",
    "    frame, addr = sock.recvfrom(65535)   # one full frame",
], "AF_PACKET + SOCK_RAW gives whole Ethernet frames. Needs root (CAP_NET_RAW), Linux only.", 7)

code_scene("s4_parse", "STEP 2", "Unpack each header with struct", [
    "def parse_ipv4(data):",
    "    ver_ihl, tos, total_len, ident, frag, ttl, proto, csum, src, dst = \\",
    "        struct.unpack(\"!BBHHHBBH4s4s\", data[:20])",
    "    ihl = (ver_ihl & 0x0F) * 4        # header length",
    "    return {\"src\": socket.inet_ntoa(src), \"proto\": proto}, data[ihl:]",
    "",
    "def parse_tcp(data):",
    "    sport, dport, seq, ack, off_flags, win = struct.unpack(\"!HHIIHH\", data[:16])",
    "    flags = [n for bit, n in TCP_FLAGS if off_flags & bit]",
    "    return ..., data[(off_flags >> 12) * 4:]",
], "\"!\" means network byte order (big-endian). Each parser returns its fields + the remaining bytes.", 8)

code_scene("s5_filter", "STEP 3", "Filter, print, save to .pcap", [
    "if args.proto and proto.lower() != args.proto:",
    "    return None                     # filtered out",
    "if args.port and args.port not in (sport, dport):",
    "    return None",
    "",
    "class PcapWriter:",
    "    def __init__(self, path):       # libpcap global header",
    "        self.f.write(struct.pack(\"<IHHiIII\", 0xA1B2C3D4, 2, 4, 0, 0, 65535, 1))",
    "    def write(self, frame, ts):    # per-packet header + raw bytes",
    "        self.f.write(struct.pack(\"<IIII\", sec, usec, len(frame), len(frame)) + frame)",
], "Saved captures open directly in Wireshark or tcpdump -r.", 7)

# ---------------------------------------------------------------- 6 live terminal
cmd = "sudo python3 sniffer.py -i lo -c 14 -p -w demo.pcap"
run = open(os.path.join(ROOT, "demo", "capture.txt")).read().splitlines()
run = [l for l in run if l.strip()]
side = ["$ python3 traffic.py   # UDP msg, HTTP GET on :8080"]

TFONT = f(MONO, 15)
TTOP, LH = 150, 22


def term(typed, nlines, show_side):
    im, d = base("LIVE DEMO", "Capturing real traffic on loopback")
    d.rounded_rectangle((40, 125, W - 40, 690), 12, fill=(1, 4, 9), outline=(48, 54, 61))
    for i, c in enumerate([RED, YELLOW, GREEN]):
        d.ellipse((58 + i * 22, 134, 70 + i * 22, 146), fill=c)
    y = TTOP + 12
    d.text((60, y), "$ ", font=TFONT, fill=GREEN)
    d.text((60 + d.textlength("$ ", font=TFONT), y), typed, font=TFONT, fill=FG)
    if show_side:
        d.text((W - 60, 134), side[0], font=f(MONO, 13), fill=DIM, anchor="ra")
    for i, ln in enumerate(run[:nlines]):
        yy = y + LH * (i + 1)
        m = re.match(r"(\s*\d+\s+[\d.]+s\s+)(TCP|UDP|ICMP)(.*)", ln)
        if m:
            d.text((60, yy), m.group(1), font=TFONT, fill=DIM)
            x = 60 + d.textlength(m.group(1), font=TFONT)
            d.text((x, yy), m.group(2), font=f(MONO_B, 15), fill=PROTO_COL[m.group(2)])
            x += d.textlength(m.group(2), font=TFONT)
            rest = m.group(3)
            fm = re.search(r"\[[A-Z,]+\]", rest)
            if fm:
                d.text((x, yy), rest[:fm.start()], font=TFONT, fill=FG); x += d.textlength(rest[:fm.start()], font=TFONT)
                d.text((x, yy), fm.group(0), font=TFONT, fill=YELLOW); x += d.textlength(fm.group(0), font=TFONT)
                d.text((x, yy), rest[fm.end():], font=TFONT, fill=FG)
            else:
                d.text((x, yy), rest, font=TFONT, fill=FG)
        elif "payload" in ln:
            d.text((60, yy), ln, font=TFONT, fill=GREEN)
        else:
            d.text((60, yy), ln, font=TFONT, fill=DIM if ln.startswith("[*]") else FG)
    return im


frames = []  # (png, duration)
k = 0
def add(im, dur):
    global k
    p = f"{OUT}/t{k:03d}.png"; im.save(p); frames.append((p, dur)); k += 1

add(term("", 0, False), 0.6)
for i in range(0, len(cmd) + 1, 2):
    add(term(cmd[:i] + "▌", 0, False), 0.05)
add(term(cmd, 0, False), 0.4)
add(term(cmd, 1, False), 1.0)
add(term(cmd, 1, True), 0.8)
for n in range(2, len(run) + 1):
    add(term(cmd, n, True), 0.28 if "payload" not in run[n - 1] else 0.45)
add(term(cmd, len(run), True), 4.0)

total = sum(dd for _, dd in frames)
with open(f"{OUT}/term.txt", "w") as fh:
    for p, dd in frames:
        fh.write(f"file '{p}'\nduration {dd}\n")
    fh.write(f"file '{frames[-1][0]}'\n")
tmp = f"{OUT}/s6_live.tmp.mp4"
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", f"{OUT}/term.txt",
                "-vf", f"fps=30,format=yuv420p,fade=in:st=0:d=0.4,fade=out:st={total-0.4}:d=0.4",
                "-t", str(total), *ENC, tmp], check=True)
os.rename(tmp, f"{OUT}/s6_live.mp4")

# ---------------------------------------------------------------- 7 what we saw
im, d = base("WHAT WE CAUGHT", "Reading the capture")
pts = [
    (PURPLE, "UDP", "A datagram to port 5353 with the text \"hello from udp\" — no handshake."),
    (ORANGE, "ICMP", "Nothing listened on 5353, so the kernel replied \"port unreachable\"."),
    (BLUE, "TCP", "SYN → SYN,ACK → ACK: the three-way handshake to the web server."),
    (YELLOW, "PSH", "The HTTP request and response, readable in the payload preview."),
    (GREEN, "FIN", "Both sides send FIN,ACK to close the connection."),
]
for i, (col, tag, txt) in enumerate(pts):
    y = 165 + i * 86
    d.rounded_rectangle((60, y, 170, y + 52), 10, outline=col, width=2)
    d.text((115, y + 26), tag, font=f(MONO_B, 22), fill=col, anchor="mm")
    d.text((195, y + 12), txt, font=f(INTER_R, 26), fill=FG)
still(im, "s7_explain", 9)

# ---------------------------------------------------------------- 8 outro
im, d = base()
d.text((W // 2, 250), "Try it yourself", font=f(INTER, 56), fill=FG, anchor="mm")
d.rounded_rectangle((250, 320, W - 250, 380), 12, fill=PANEL)
d.text((W // 2, 350), "sudo python3 sniffer.py --proto tcp --port 80", font=f(MONO, 22), fill=GREEN, anchor="mm")
d.text((W // 2, 450), "Only capture traffic on networks you own or have permission to monitor.",
       font=f(INTER_R, 24), fill=DIM, anchor="mm")
still(im, "s8_outro", 4.5)

# ---------------------------------------------------------------- join
names = ["s1_title", "s2_layers", "s3_socket", "s4_parse", "s5_filter", "s6_live", "s7_explain", "s8_outro"]
with open(f"{OUT}/list.txt", "w") as fh:
    for n in names:
        fh.write(f"file '{OUT}/{n}.mp4'\n")
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", f"{OUT}/list.txt",
                "-c", "copy", "-movflags", "+faststart", os.path.join(ROOT, "demo", "pysniff-demo.tmp.mp4")], check=True)
os.rename(os.path.join(ROOT, "demo", "pysniff-demo.tmp.mp4"), os.path.join(ROOT, "demo", "pysniff-demo.mp4"))
print("done", total)
