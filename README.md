# pysniff

A small packet sniffer written in standard-library Python. It opens a raw socket, receives every Ethernet frame on a network interface, and decodes it layer by layer: Ethernet → IPv4 → TCP / UDP / ICMP → payload. It can filter traffic and save captures as `.pcap` files that open in Wireshark.

This repository also contains:

- a **two-minute project video** with an original soundtrack, plus a one-minute demo of how the sniffer is built
- a **[live demo website](https://ghostedmj.github.io/Packet-Sniffer/)** where you generate traffic and watch it decoded byte by byte, plus an **AI assistant** — a tiny neural network that runs in the browser and answers questions about the sniffer and networking basics
- every script used to build the video, train the model, and generate the website
- a [step-by-step guide to how it was made](docs/HOW_I_MADE_IT.md)

> **Use responsibly.** Only capture traffic on networks and devices you own or are explicitly authorized to monitor. Intercepting other people's traffic without consent is illegal in many places.

[![Project video](docs/img/project-video.jpg)](demo/pysniff-project-video.mp4)

*Click the image to watch the 2-minute project video ([`demo/pysniff-project-video.mp4`](demo/pysniff-project-video.mp4)): the sniffer, the live demo and the AI assistant, with an original soundtrack. The earlier 1-minute build demo is [`demo/pysniff-demo.mp4`](demo/pysniff-demo.mp4).*

---

## Quick start

Requirements: **Linux**, **Python 3.8+**, and **root** (or the `CAP_NET_RAW` capability). No packages to install.

```bash
git clone https://github.com/Ghostedmj/Packet-Sniffer.git
cd Packet-Sniffer

# capture the first 20 packets on eth0
sudo python3 sniffer.py -i eth0 -c 20

# only HTTPS traffic, save to a file for Wireshark
sudo python3 sniffer.py --proto tcp --port 443 -w https.pcap

# watch loopback with payload previews
sudo python3 sniffer.py -i lo -p
```

Press **Ctrl+C** to stop. Example output:

```
[*] sniffing on lo — Ctrl+C to stop
   1   1.314s  UDP  127.0.0.1:34792 -> 127.0.0.1:5353 len=14
      payload: "hello from udp"
   2   1.314s  ICMP 127.0.0.1 -> 127.0.0.1 unreachable ttl=64
   3   1.525s  TCP  127.0.0.1:44904 -> 127.0.0.1:8080 [SYN] seq=2835667435 win=65495 len=0
   4   1.525s  TCP  127.0.0.1:8080 -> 127.0.0.1:44904 [SYN,ACK] seq=1819985814 win=65483 len=0
   5   1.525s  TCP  127.0.0.1:44904 -> 127.0.0.1:8080 [ACK] seq=2835667436 win=64 len=0
   6   1.525s  TCP  127.0.0.1:44904 -> 127.0.0.1:8080 [PSH,ACK] seq=2835667436 win=64 len=128
      payload: "GET /sniffer.py HTTP/1.1..Accept"
```

## Command-line options

| Option | Meaning |
|---|---|
| `-i`, `--iface NAME` | Interface to listen on (`eth0`, `wlan0`, `lo` …). Default: all interfaces |
| `-c`, `--count N` | Stop after N matching packets |
| `--proto tcp\|udp\|icmp` | Only show one protocol |
| `--port N` | Only packets whose source or destination port is N |
| `--host A.B.C.D` | Only packets to or from this IPv4 address |
| `-p`, `--payload` | Print the first 32 bytes of each payload (non-printable bytes as `.`) |
| `-w`, `--write FILE` | Save matching frames to a libpcap file |

Filters combine: `--proto tcp --port 80 --host 10.0.0.5` shows only HTTP traffic involving 10.0.0.5.

## Repository layout

```
pysniff/
├── sniffer.py              the packet sniffer (stdlib only)
├── tools/traffic.py        generates test traffic on loopback for the demo
├── demo/
│   ├── pysniff-project-video.mp4  the 2-minute project video (with music)
│   ├── pysniff-demo.mp4    the 1-minute build demo
│   ├── soundtrack.mp3      the original music track on its own
│   ├── capture.txt         sniffer output from the demo run
│   └── demo.pcap           the same capture, open it in Wireshark
├── website/                the project site (static; open index.html via a web server)
│   ├── index.html
│   ├── model.json          trained weights of the in-browser AI assistant
│   ├── demo.mp4, poster.jpg
├── model/
│   ├── intents.py          training data: topics, example questions, answers
│   ├── train.py            trains the assistant and writes website/model.json
│   ├── template.html       website source
│   └── build_site.py       fills the template with sniffer.py + capture → website/index.html
├── video/make_video.py     renders the 1-minute build demo
├── video/project/          films the website, composes the music, renders the project video
└── docs/                   detailed documentation and screenshots
```

## Documentation

| Document | What it covers |
|---|---|
| [docs/HOW_I_MADE_IT.md](docs/HOW_I_MADE_IT.md) | **Step-by-step build process**: from the first line of the sniffer through testing, the video, the AI model, the website and GitHub |
| [docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md) | Raw sockets, header layouts, `struct` format strings, TCP flags, the pcap format — a walk through `sniffer.py` |
| [docs/DEMO.md](docs/DEMO.md) | How the demo traffic was generated and a packet-by-packet reading of the capture |
| [docs/AI_ASSISTANT.md](docs/AI_ASSISTANT.md) | The tiny neural network: features, architecture, training, quantization, limits, how to add topics |
| [docs/VIDEO.md](docs/VIDEO.md) | How both videos and the original soundtrack are made, and how to rebuild them |
| [docs/WEBSITE.md](docs/WEBSITE.md) | Website structure, running it locally, deploying with GitHub Pages |
| [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) | Permission errors, other operating systems, duplicate packets, FAQ |

## Live demo

**[ghostedmj.github.io/Packet-Sniffer](https://ghostedmj.github.io/Packet-Sniffer/)**

![Live demo: packet list and inspector](docs/img/live-demo.jpg)

Click to generate traffic (load a web page, a DNS lookup, a ping, an HTTPS request, UDP to a closed port) or replay the real capture from `demo/demo.pcap`. Filter it the same way as the command-line flags, and the equivalent `sniffer.py` command updates as you go. Click a packet to see each header field; hover a field to highlight its bytes in the hex dump.

Browsers can't open raw sockets, so the demo builds each packet byte for byte (with valid IPv4, TCP, UDP and ICMP checksums) and decodes it with a JavaScript port of `sniffer.py`'s parsers. A test decodes every demo packet with both and confirms they print identical lines.

## The website and AI assistant

![Website hero](docs/img/website-hero.jpg)

The site in [`website/`](website/) has the live demo, the video, a step-by-step explanation, the real capture, the full source with a copy button, and an **"Any questions?"** chat.

![The AI assistant answering questions](docs/img/website-chat.jpg)

The assistant is a 2-layer neural network (2,048 hashed n-gram features → 48 ReLU neurons → 34 topics) trained on about 280 example questions. Its weights are int8-quantized into a 140 KB JSON file and it runs entirely in the browser — no server, no API calls, nothing typed leaves the page. It shows its confidence and admits when a question is outside what it knows. Details in [docs/AI_ASSISTANT.md](docs/AI_ASSISTANT.md).

Run the site locally:

```bash
cd website
python3 -m http.server 8000
# open http://localhost:8000
```

(Opening `index.html` directly as a file won't load `model.json` in most browsers, so use a local server.)

## Rebuilding everything

Only the sniffer is dependency-free. The build scripts need:

```bash
pip install -r requirements-dev.txt   # numpy, pillow
# plus ffmpeg on your PATH for the video
```

```bash
python3 model/train.py        # retrain the assistant  -> website/model.json
python3 model/build_site.py   # regenerate the page    -> website/index.html
python3 video/make_video.py   # re-render the video    -> demo/pysniff-demo.mp4
```

To record a fresh capture first (Linux, root):

```bash
sudo python3 sniffer.py -i lo -c 14 -p -w demo/demo.pcap > demo/capture.txt &
sleep 1; python3 tools/traffic.py
```

## Limitations

- Linux only (uses `AF_PACKET`). On macOS or Windows use Scapy, tcpdump or Wireshark.
- Decodes IPv4 with TCP, UDP and ICMP. IPv6, ARP and other EtherTypes show as a one-line `ETH` summary.
- Sees only traffic that reaches your machine; it does not enable promiscuous or monitor mode.
- Cannot read encrypted traffic (HTTPS/TLS) — only addresses, ports, sizes and timing.
- The AI assistant matches questions to 34 fixed topics; it does not generate new text.

## Built with

Python 3 standard library (`socket`, `struct`, `argparse`, `time`) for the sniffer; NumPy for training; Pillow and FFmpeg for the video; plain HTML/CSS/JavaScript for the site.
