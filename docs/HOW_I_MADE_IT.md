# How I made it step by step

This is the full build process for the project, in the order it happened: the packet sniffer, testing it, the demo video, the AI assistant, the website, and publishing to GitHub. Every command here is one you can run yourself to reproduce it.

**Contents**

1. [Plan the project](#1-plan-the-project)
2. [Set up the environment](#2-set-up-the-environment)
3. [Write the packet sniffer](#3-write-the-packet-sniffer)
4. [Test it with real traffic](#4-test-it-with-real-traffic)
5. [Verify the pcap file](#5-verify-the-pcap-file)
6. [Fix what testing found](#6-fix-what-testing-found)
7. [Make the demo video](#7-make-the-demo-video)
8. [Write the AI assistant's training data](#8-write-the-ai-assistants-training-data)
9. [Train the model](#9-train-the-model)
10. [Run the model in the browser](#10-run-the-model-in-the-browser)
11. [Build the website](#11-build-the-website)
12. [Test the website](#12-test-the-website)
13. [Organize the repository](#13-organize-the-repository)
14. [Write the documentation](#14-write-the-documentation)
15. [Publish to GitHub](#15-publish-to-github)
16. [Fix the GitHub Pages deploy](#16-fix-the-github-pages-deploy)
17. [Turn it into a live demo](#17-turn-it-into-a-live-demo)
18. [Make the project video with original music](#18-make-the-project-video-with-original-music)

---

## 1. Plan the project

I set three goals:

- **A packet sniffer** that needs nothing but Python's standard library, so it's easy to read and run.
- **A demo video** that shows how it's built and what it captures.
- **A website** with a small AI model that answers visitors' questions about the project.

The sniffer design came from how network data is layered. A frame on the wire is a stack of headers, so the program peels them off one at a time:

```
Ethernet (14 bytes) → IPv4 (20+ bytes) → TCP / UDP / ICMP → payload
```

Each layer gets its own small parser function that returns its fields and the bytes left over for the next one.

## 2. Set up the environment

- **Linux**, because the sniffer uses `AF_PACKET` raw sockets, which only exist on Linux.
- **Python 3** for everything.
- **Root access**, because raw sockets need it.
- For the build tools only: `numpy` (training the model), `pillow` (drawing video frames), `ffmpeg` (encoding video), and a headless Chrome with Playwright (testing the website).

```bash
python3 --version
pip install numpy pillow playwright
sudo apt install ffmpeg fonts-dejavu fonts-inter
```

## 3. Write the packet sniffer

File: [`sniffer.py`](../sniffer.py)

**3.1 Open a raw socket.** This makes the kernel hand over every Ethernet frame on the interface, headers included:

```python
sock = socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.ntohs(0x0003))
sock.bind((args.iface, 0))
frame, addr = sock.recvfrom(65535)
```

**3.2 Write one parser per layer** using `struct.unpack`. The `!` in each format string means network byte order (big-endian):

| Function | Format | Reads |
|---|---|---|
| `parse_ethernet` | `!6s6sH` | destination MAC, source MAC, EtherType |
| `parse_ipv4` | `!BBHHHBBH4s4s` | version/length, TTL, protocol, source and destination IP |
| `parse_tcp` | `!HHIIHH` | ports, sequence and ack numbers, flags, window |
| `parse_udp` | `!HHHH` | ports and length |
| `parse_icmp` | `!BBH` | type and code |

Two details matter: the IPv4 header length is `(first_byte & 0x0F) * 4`, not always 20, and the TCP header length comes from the top 4 bits of its offset field. Using the real lengths keeps parsing correct when headers have options.

**3.3 Decode TCP flags** from the low bits (`0x02` = SYN, `0x10` = ACK, `0x01` = FIN …) into readable names like `[SYN,ACK]`.

**3.4 Add command-line options** with `argparse`: `-i` interface, `-c` count, `--proto`, `--port`, `--host`, `-p` payload preview, `-w` pcap output.

**3.5 Write pcap files by hand.** The libpcap format is a 24-byte file header followed by a 16-byte header plus the raw bytes for each packet:

```python
struct.pack("<IHHiIII", 0xA1B2C3D4, 2, 4, 0, 0, 65535, 1)   # once
struct.pack("<IIII", sec, usec, len(frame), len(frame)) + frame  # per packet
```

**3.6 Handle errors and Ctrl+C**: a clear message if not root or not on Linux, and a `finally` block so the pcap file always closes cleanly.

Details of every header: [HOW_IT_WORKS.md](HOW_IT_WORKS.md).

## 4. Test it with real traffic

I needed traffic I controlled, so I wrote [`tools/traffic.py`](../tools/traffic.py). On `127.0.0.1` it:

1. starts a small web server on port 8080
2. sends a UDP message, `hello from udp`, to port 5353
3. downloads a file from the web server over HTTP
4. pings localhost (if `ping` is installed)

Then I ran the sniffer on the loopback interface and started the traffic in a second terminal:

```bash
sudo python3 sniffer.py -i lo -c 14 -p -w demo/demo.pcap > demo/capture.txt
python3 tools/traffic.py
```

The sniffer captured all three protocols: the UDP datagram, an ICMP "port unreachable" reply (nothing was listening on 5353), and a complete TCP conversation, from the SYN / SYN,ACK / ACK handshake through the HTTP request and response to the FIN close. Packet-by-packet reading: [DEMO.md](DEMO.md).

## 5. Verify the pcap file

To make sure the saved file was valid, I read it back with a short script: it checked the magic number `0xA1B2C3D4` and walked every packet record. The packet count matched the sniffer's output. I also confirmed details used later in the docs straight from the raw bytes, such as the TCP window-scale option (2^10) in the SYN packets.

```bash
tcpdump -nn -r demo/demo.pcap      # or open it in Wireshark
```

## 6. Fix what testing found

Testing turned up two real problems:

- **Every loopback packet appeared twice.** On `lo`, a raw socket sees each packet once as sent and once as received. Fix: when listening on `lo`, skip frames marked `PACKET_OUTGOING`.
- **Stray packets from other programs** got into the first capture because the sniffer kept listening after the test. Fix: record with `-c 14` so it stops after exactly the test traffic.

## 7. Make the demo video

File: [`video/make_video.py`](../video/make_video.py) — output: [`demo/pysniff-demo.mp4`](../demo/pysniff-demo.mp4)

**7.1 Plan the scenes** (about one minute total): title → how the layers stack → three code steps → live capture → what each packet means → outro.

**7.2 Draw each slide with Pillow** at 1280×720, with a small syntax highlighter for the code slides.

**7.3 Animate the live-capture scene** from the real `demo/capture.txt`: the command types out two characters at a time, then each captured packet appears line by line, colour-coded by protocol.

**7.4 Encode with ffmpeg.** Still scenes loop one image with a fade in and out. The terminal scene uses ffmpeg's concat list with a duration per image. All scenes share the same encoder settings so they join without re-encoding:

```bash
ffmpeg -f concat -safe 0 -i list.txt -c copy -movflags +faststart pysniff-demo.mp4
```

**7.5 Check frames before finishing.** I pulled still frames out of the video and looked at them. That caught three bugs, which I fixed before the final render:

- code keywords were drawn twice (a regex capture-group mistake in the highlighter)
- the title tags weren't centred
- the first capture included unrelated packets (see step 6)

Details: [VIDEO.md](VIDEO.md).

## 8. Write the AI assistant's training data

File: [`model/intents.py`](../model/intents.py)

I chose a model that **classifies** a question into a topic and returns a prepared answer, instead of generating text. It's tiny, runs in the browser, and can't make up wrong facts.

I wrote 33 topics, each with 5–10 differently worded example questions and one answer: how it works, how to run it, root permissions, filters, pcap files, TCP/UDP/ICMP, the handshake, TCP flags, ports, legality, and so on. I also added an `other` topic of off-topic questions (weather, jokes, recipes) so the model can say "I don't know".

## 9. Train the model

File: [`model/train.py`](../model/train.py)

**9.1 Turn text into numbers.** Lowercase, light stemming, then words, word pairs and 3-letter chunks, hashed into 2,048 slots with FNV-1a.

**9.2 Build a small neural network** in NumPy: 2,048 inputs → 48 ReLU neurons → 34 outputs (softmax).

**9.3 Augment the data.** Each example is copied 6 more times with random words dropped and filler like "can you tell me" added, so the model learns that short and long versions mean the same.

**9.4 Train** with the Adam optimizer for 1,200 steps (a few seconds on a CPU).

**9.5 Test on questions it never saw** and fix the weak spots. Early results showed mistakes, so I added phrasings and topics and retrained:

| Test question | First result | Fix |
|---|---|---|
| "what's a pcap" | off-topic | added the phrasing to `pcap` |
| "how do i install it" | `run` | added install phrasings to `deps` |
| "what does FIN mean" | `struct` | added "what does … mean" phrasings to `flags` |
| "what is the meaning of life" | `flags`, 59% | 18 more off-topic examples, higher confidence threshold |
| "how do I stop it", "what is a raw socket", "what port does http use" | wrong topics | new `stop`, `raw_socket` and `ports` topics |

**9.6 Shrink the model** to int8 (one scale factor per matrix) and save it as `website/model.json`, about 140 KB.

```bash
python3 model/train.py
```

Details: [AI_ASSISTANT.md](AI_ASSISTANT.md).

## 10. Run the model in the browser

I rewrote the same feature extraction and forward pass in JavaScript inside the page (search for `tiny neural network` in [`model/template.html`](../model/template.html)). To prove the two versions agree, I ran the JavaScript in Node against the trained weights and compared its predictions with Python's on the same questions. They matched.

The chat shows each answer's topic and confidence. Below 55% confidence it says it isn't sure and offers the two closest topics as clickable suggestions.

## 11. Build the website

Files: [`model/template.html`](../model/template.html) → [`website/index.html`](../website/index.html)

Sections, top to bottom:

1. **Hero:** headline, key facts, and the demo video
2. **How it works:** the three steps and a header-layer diagram
3. **Capture:** the real demo output, colour-coded by protocol
4. **Code:** the full `sniffer.py` with a Copy button
5. **Ask:** the AI assistant

Design: black and white with one mint accent, Space Grotesk and Inter fonts, automatic light/dark mode, and a layout that stacks into one column on phones.

[`model/build_site.py`](../model/build_site.py) fills the template with the current `sniffer.py` and `demo/capture.txt`, so the page always shows the real code and capture:

```bash
python3 model/build_site.py
```

## 12. Test the website

I served the page locally and tested it in headless Chrome with Playwright: desktop and phone screenshots, checks for JavaScript errors, and real questions typed into the chat.

```bash
cd website && python3 -m http.server 8000
```

Testing led to three fixes:

- **Headings fell back to a serif font** when the web font hadn't loaded, so I added system-font fallbacks everywhere.
- **The video showed a black first frame**, so I added a poster image from the title slide.
- **Off-topic questions got confident wrong answers** (see step 9.5), so I retrained.

## 13. Organize the repository

```
sniffer.py            the tool
tools/traffic.py      test traffic
demo/                 video, capture text, pcap
website/              the finished site
model/                training data, training script, page template, build script
video/make_video.py   video renderer
docs/                 documentation
```

I removed absolute file paths from the scripts so they work from any clone, then re-ran every build script from inside the repo to confirm they still worked. I also added `.gitignore` and `requirements-dev.txt`.

## 14. Write the documentation

- **README:** what it is, quick start, options table, layout, how to rebuild, limitations.
- **docs/:** how it works, the demo, the AI assistant, the video, the website, troubleshooting, and this file.

I checked every relative link in the Markdown files resolves to a real file, and checked the capture details in [DEMO.md](DEMO.md) against the actual pcap.

## 15. Publish to GitHub

```bash
git init -b main
git add -A
git commit -m "pysniff: packet sniffer, demo video, website with in-browser AI assistant, and docs"
git remote add origin https://github.com/Ghostedmj/Packet-Sniffer.git
git push -u origin main
```

- Created the repository on GitHub as **private**, empty (no README or license), and pushed.
- Set the commit identity to my GitHub no-reply address so commits show under my account without exposing my email:

  ```bash
  git config user.name "Ghostedmj"
  git config user.email "249186684+Ghostedmj@users.noreply.github.com"
  ```

- Renamed the repository to **Packet-Sniffer** and updated the URLs in the docs to match.

## 16. Fix the GitHub Pages deploy

The repo includes a workflow ([`.github/workflows/pages.yml`](../.github/workflows/pages.yml)) that publishes `website/` to GitHub Pages. Its first run failed:

```
HttpError: Not Found — get-a-apiname-pages-site
```

**Cause:** GitHub Pages wasn't enabled, and it can't be on a free plan while the repository is private (Settings → Pages says "Upgrade or make this repository public to enable Pages").

**Fix:** I kept the repo private and changed the workflow to run only when started by hand (`workflow_dispatch`), so pushes no longer fail. To publish the site later:

1. Make the repository public (or use a paid plan).
2. Settings → Pages → Source: **GitHub Actions**.
3. Actions → **Deploy website to GitHub Pages** → **Run workflow**.

The site would then be at `https://ghostedmj.github.io/Packet-Sniffer/`.

## 17. Turn it into a live demo

Files: [`model/live_section.html`](../model/live_section.html), [`model/live.js`](../model/live.js)

A packet sniffer can't run inside a web page, because browsers don't allow raw sockets. So for the live demo I rebuilt the sniffer's pipeline in the browser: generate real packet bytes, then decode them exactly the way `sniffer.py` does.

**17.1 Build packets byte by byte.** Small JavaScript functions assemble each layer: an Ethernet header, an IPv4 header with a correct header checksum, and a TCP or UDP header with its pseudo-header checksum (or ICMP with its own). On top of those I built six traffic buttons:

| Button | What it generates |
|---|---|
| Replay the real capture | the 14 frames from `demo/demo.pcap`, at their original timing |
| Load a web page | a full TCP conversation: handshake, HTTP GET, response, FIN close |
| DNS lookup | a real DNS query and answer for `example.test` over UDP port 53 |
| Ping | three ICMP echo requests and replies |
| HTTPS request | a TCP conversation whose payload is a TLS handshake and encrypted data |
| UDP to a closed port | a UDP datagram and the ICMP "port unreachable" reply |

**17.2 Port the decoder.** I translated `parse_ethernet`, `parse_ipv4`, `parse_tcp`, `parse_udp` and `parse_icmp` to JavaScript, producing the same one-line output format, and also recording which bytes each field came from.

**17.3 Add the interface.** A streaming packet list, filters that match `--proto`/`--port`/`--host`/`-p` (with the equivalent command shown live), and an inspector with every header field and a colour-coded hex dump where hovering a field highlights its bytes.

**17.4 Prove it matches the real tool.** I generated every packet from every button in headless Chrome, decoded each one with both the JavaScript port and `sniffer.summarize()` from the actual Python file, and compared the output. All 46 packets printed identical lines, and every IPv4, TCP, UDP and ICMP checksum verified.

**17.5 Test the layout** on desktop and phone widths. That caught the top navigation links overlapping on phones; I made the nav scroll sideways instead.

**17.6 Put it online.** I made the repository public, set **Settings → Pages → Source** to **GitHub Actions**, and switched the workflow back to deploying on every push to `main` that changes `website/`. The live demo is at **<https://ghostedmj.github.io/Packet-Sniffer/>**.

## 18. Make the project video with original music

Files: [`video/project/`](../video/project/) — output: [`demo/pysniff-project-video.mp4`](../demo/pysniff-project-video.mp4)

**18.1 Plan the story** in three parts: the sniffer, the live demo, GitHub. Each part opens with a chapter card.

**18.2 Film the website in use.** [`record_site.py`](../video/project/record_site.py) uses Playwright to drive Chrome through a scripted tour while recording the screen: the real capture replaying, "Load a web page", clicking a packet, hovering fields to highlight their bytes, filtering, HTTPS, and questions to the AI assistant. I added a drawn cursor so the clicks are visible, and logged the time of each step to sync the captions.

**18.3 Check the footage and re-film.** In the first take the packet inspector sat mostly below the bottom of the frame, so the "hover a field" moment showed nothing. I changed the tour to scroll the page down for those moments and recorded it again.

**18.4 Compose the music in code.** [`music.py`](../video/project/music.py) synthesizes an original track with NumPy: pad, arpeggio, bass, lead melody and drums at 100 BPM in A minor, building in layers to match the chapters. No samples or third-party audio, so there's no copyright issue. I checked the mix with a spectrogram and loudness meter, which showed too much energy under 40 Hz; lowering the bass and adding a high-pass filter fixed it.

**18.5 Assemble it.** [`make_project_video.py`](../video/project/make_project_video.py) draws the slides, reuses the sniffer scenes from the first video, overlays timed captions on the website recording, joins all scenes without re-encoding, then renders the music to the video's exact length and mixes it in at −16 LUFS.

**18.6 Review and ship.** I checked a contact sheet of stills from every scene, then put the video on the website and in the repo, with the soundtrack on its own as [`demo/soundtrack.mp3`](../demo/soundtrack.mp3).

---

## Reproduce the whole project

```bash
git clone https://github.com/Ghostedmj/Packet-Sniffer.git && cd Packet-Sniffer
pip install -r requirements-dev.txt                  # numpy, pillow (plus ffmpeg installed)

sudo python3 sniffer.py -i lo -c 14 -p -w demo/demo.pcap > demo/capture.txt &
sleep 1; python3 tools/traffic.py                    # 1. capture real traffic

python3 video/make_video.py                          # 2. render the video
cp demo/pysniff-demo.mp4 website/demo.mp4

python3 model/train.py                               # 3. train the assistant
python3 model/build_site.py                          # 4. build the page (with the live demo)

cd website && python3 -m http.server 8000            # 5. open http://localhost:8000
```
