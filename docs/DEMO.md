# The demo capture

The demo video and website show a real capture made on the loopback interface (`lo`). This document explains how the traffic was generated and what each packet means.

![Live capture scene from the video](img/video-live-capture.jpg)

## Reproducing it

[`tools/traffic.py`](../tools/traffic.py) creates three kinds of traffic on `127.0.0.1`:

1. starts a small HTTP server on port **8080**
2. sends one **UDP** datagram, `hello from udp`, to port **5353**
3. downloads `/sniffer.py` from the HTTP server
4. pings `127.0.0.1` if `ping` is installed (it wasn't on the demo machine)

Run the sniffer, then the traffic script, from the repository root:

```bash
sudo python3 sniffer.py -i lo -c 14 -p -w demo/demo.pcap
# in a second terminal:
python3 tools/traffic.py
```

Port numbers chosen by the client (like `44904`) and sequence numbers are random, so yours will differ.

## The output

Full output: [`demo/capture.txt`](../demo/capture.txt). Raw frames: [`demo/demo.pcap`](../demo/demo.pcap).

```
   1   1.314s  UDP  127.0.0.1:34792 -> 127.0.0.1:5353 len=14
      payload: "hello from udp"
   2   1.314s  ICMP 127.0.0.1 -> 127.0.0.1 unreachable ttl=64
      payload: "....E..*.p@.@.YP...............)"
   3   1.525s  TCP  127.0.0.1:44904 -> 127.0.0.1:8080 [SYN] seq=2835667435 win=65495 len=0
   4   1.525s  TCP  127.0.0.1:8080 -> 127.0.0.1:44904 [SYN,ACK] seq=1819985814 win=65483 len=0
   5   1.525s  TCP  127.0.0.1:44904 -> 127.0.0.1:8080 [ACK] seq=2835667436 win=64 len=0
   6   1.525s  TCP  127.0.0.1:44904 -> 127.0.0.1:8080 [PSH,ACK] seq=2835667436 win=64 len=128
      payload: "GET /sniffer.py HTTP/1.1..Accept"
   7   1.525s  TCP  127.0.0.1:8080 -> 127.0.0.1:44904 [ACK] seq=1819985815 win=64 len=0
   8   1.532s  TCP  127.0.0.1:8080 -> 127.0.0.1:44904 [PSH,ACK] seq=1819985815 win=64 len=192
      payload: "HTTP/1.0 200 OK..Server: SimpleH"
   9   1.532s  TCP  127.0.0.1:44904 -> 127.0.0.1:8080 [ACK] seq=2835667564 win=64 len=0
  10   1.532s  TCP  127.0.0.1:8080 -> 127.0.0.1:44904 [PSH,ACK] seq=1819986007 win=64 len=7105
      payload: "#!/usr/bin/env python3.""".pysni"
  11   1.532s  TCP  127.0.0.1:44904 -> 127.0.0.1:8080 [ACK] seq=2835667564 win=108 len=0
  12   1.532s  TCP  127.0.0.1:8080 -> 127.0.0.1:44904 [FIN,ACK] seq=1819993112 win=64 len=0
  13   1.532s  TCP  127.0.0.1:44904 -> 127.0.0.1:8080 [FIN,ACK] seq=2835667564 win=108 len=0
  14   1.532s  TCP  127.0.0.1:8080 -> 127.0.0.1:44904 [ACK] seq=1819993113 win=64 len=0
[*] 14 packets captured, saved to demo.pcap
```

## Reading it packet by packet

| # | What happened |
|---|---|
| 1 | **UDP datagram.** 14 bytes of data go straight to port 5353. UDP has no handshake: the sender doesn't know or care whether anyone is listening. |
| 2 | **ICMP "port unreachable".** Nothing was listening on UDP 5353, so the kernel answered with an ICMP type 3 error. Its payload starts with the IP header of the packet that bounced — the `E` (`0x45`) is "IPv4, 20-byte header". |
| 3–5 | **TCP three-way handshake.** The client sends SYN with a random starting sequence number, the server answers SYN,ACK, the client confirms with ACK. Note how 5's `seq` is 3's `seq + 1`: a SYN uses up one sequence number. |
| 6 | **HTTP request** (`PSH,ACK`, 128 bytes): `GET /sniffer.py HTTP/1.1`. It's readable because plain HTTP is not encrypted. |
| 7 | Server acknowledges the request. |
| 8 | **HTTP response headers** (`HTTP/1.0 200 OK`, `Server: SimpleHTTP…`). |
| 9–11 | The file body (7,105 bytes — the sniffer's own source code) and acknowledgements. |
| 12–14 | **Connection close.** Each side sends FIN,ACK to close its direction; the final ACK completes it. |

### Why does `win` drop from 65495 to 64?

In SYN packets the window field is the raw value. After the handshake, both sides use the **window scale** option negotiated in the SYN, so the field holds a value to be multiplied (here by 2^10). pysniff prints the raw header field; it doesn't parse TCP options.

## Opening the pcap in Wireshark

```bash
wireshark demo/demo.pcap
# or
tcpdump -nn -r demo/demo.pcap
```

Wireshark will decode the same 14 frames, including TCP options and the full HTTP exchange (right-click → Follow → TCP Stream).
