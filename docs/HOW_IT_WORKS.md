# How pysniff works

This document walks through [`sniffer.py`](../sniffer.py) from the socket to the printed line.

![Code step from the demo video](img/video-code-step.jpg)

## The big picture

```
 network card ──► Linux kernel ──► raw AF_PACKET socket ──► sniffer.py
                                                              │
     frame bytes ─► parse_ethernet ─► parse_ipv4 ─► parse_tcp / parse_udp / parse_icmp
                                                              │
                                         filters ─► print summary ─► PcapWriter
```

Every function that parses a header takes the bytes it was given and returns two things: a dictionary of the fields it decoded, and the **remaining bytes** for the next layer. The main loop just chains them.

## Step 1 — Opening a raw socket

```python
ETH_P_ALL = 0x0003
sock = socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.ntohs(ETH_P_ALL))
sock.bind(("eth0", 0))          # optional: one interface only
frame, addr = sock.recvfrom(65535)
```

- **`AF_PACKET`** works at the link layer (layer 2), so we get the Ethernet header too, not just the application data a normal socket returns.
- **`SOCK_RAW`** means the kernel doesn't strip any headers.
- **`ETH_P_ALL`** asks for every protocol (IPv4, IPv6, ARP …). It must be in network byte order, hence `ntohs`.
- **`recvfrom(65535)`** returns one whole frame and an address tuple. `addr[2]` is the packet type; `PACKET_OUTGOING` marks frames this machine sent.

Raw sockets can see all traffic on the machine, so Linux allows them only for root or processes with `CAP_NET_RAW`. `AF_PACKET` exists only on Linux.

## Step 2 — Parsing the headers

Python's [`struct`](https://docs.python.org/3/library/struct.html) module converts bytes into numbers using a format string. Network protocols are big-endian, which `!` selects.

| Code | Meaning | Size |
|---|---|---|
| `!` | network byte order (big-endian), no padding | — |
| `B` | unsigned char | 1 byte |
| `H` | unsigned short | 2 bytes |
| `I` | unsigned int | 4 bytes |
| `6s`, `4s` | raw bytes | 6 / 4 bytes |

### Ethernet — 14 bytes

```
| dst MAC (6) | src MAC (6) | EtherType (2) |
```

```python
dst, src, ethertype = struct.unpack("!6s6sH", frame[:14])
```

EtherType `0x0800` = IPv4, `0x86DD` = IPv6, `0x0806` = ARP. pysniff decodes IPv4 and prints a one-line `ETH` summary for anything else (hidden when a filter is active).

### IPv4 — 20 to 60 bytes

```
| ver+IHL | TOS | total length | ident | flags+frag | TTL | proto | checksum | src IP | dst IP | options… |
|   1     |  1  |      2       |   2   |     2      |  1  |   1   |    2     |   4    |   4    |          |
```

```python
ver_ihl, tos, total_len, ident, flags_frag, ttl, proto, csum, src, dst = \
    struct.unpack("!BBHHHBBH4s4s", data[:20])
ihl = (ver_ihl & 0x0F) * 4        # header length: low 4 bits × 4 bytes
version = ver_ihl >> 4            # high 4 bits
```

- **IHL** is counted in 32-bit words, so multiply by 4. It's usually 5 (20 bytes) but options can make it longer, which is why the next layer starts at `data[ihl:]`, not `data[20:]`.
- **Total length** is used to cut off Ethernet padding: `data[ihl:total_len]`.
- **TTL** is decremented by each router; packets die at 0.
- **Protocol**: 1 = ICMP, 6 = TCP, 17 = UDP.
- `socket.inet_ntoa` turns the 4 address bytes into `"127.0.0.1"`.

### TCP — 20 to 60 bytes

```
| src port | dst port | sequence # | ack # | data offset + flags | window | checksum | urgent | options… |
|    2     |    2     |     4      |   4   |         2           |   2    |    2     |   2    |          |
```

```python
sport, dport, seq, ack, off_flags, window = struct.unpack("!HHIIHH", data[:16])
offset = (off_flags >> 12) * 4     # top 4 bits: header length in 32-bit words
flags  = [name for bit, name in TCP_FLAGS if off_flags & bit]
payload = data[offset:]
```

The low bits of `off_flags` are the flags:

| Bit | Flag | Meaning |
|---|---|---|
| `0x01` | FIN | sender is finished sending |
| `0x02` | SYN | start a connection, sync sequence numbers |
| `0x04` | RST | abort the connection |
| `0x08` | PSH | deliver this data to the application now |
| `0x10` | ACK | the acknowledgement number is valid |
| `0x20` | URG | urgent pointer is valid |

### UDP — 8 bytes

```python
sport, dport, length, checksum = struct.unpack("!HHHH", data[:8])
payload = data[8:]
```

### ICMP — 4-byte common header

```python
icmp_type, code, checksum = struct.unpack("!BBH", data[:4])
```

Type 0 = echo reply, 8 = echo request (ping), 3 = destination unreachable, 11 = time exceeded.

## Step 3 — Filtering and printing

`summarize()` decodes a frame and returns a single line, or `None` if any filter rejects it:

- `--proto` compares the IP protocol name
- `--host` matches the source **or** destination address
- `--port` matches the source **or** destination port (ICMP has no ports, so it's dropped when `--port` is set)

With `-p`, the first 32 payload bytes are shown with non-printable bytes replaced by `.`:

```python
"".join(chr(b) if 32 <= b < 127 else "." for b in payload[:32])
```

### Loopback duplicates

On `lo`, every packet is both sent and received, so a raw socket sees it twice. When bound to `lo`, pysniff skips copies whose packet type is `PACKET_OUTGOING`.

## Step 4 — Writing pcap files

The classic libpcap format is simple enough to write by hand:

**Global header (24 bytes, once):**

```python
struct.pack("<IHHiIII",
            0xA1B2C3D4,  # magic number (microsecond timestamps)
            2, 4,        # format version 2.4
            0,           # timezone offset
            0,           # timestamp accuracy
            65535,       # snapshot length
            1)           # link type 1 = Ethernet
```

**Per packet (16-byte header + the raw frame):**

```python
struct.pack("<IIII", seconds, microseconds, captured_len, original_len) + frame
```

The file can be opened with Wireshark or `tcpdump -r file.pcap`.

## Main loop

```python
while not args.count or seen < args.count:
    frame, addr = sock.recvfrom(65535)
    if addr[2] == socket.PACKET_OUTGOING and args.iface == "lo":
        continue
    line = summarize(frame, args)
    if line is None:
        continue
    seen += 1
    print(f"{seen:>4} {time.time() - start:7.3f}s  {line}")
    if pcap:
        pcap.write(frame, time.time())
```

`KeyboardInterrupt` (Ctrl+C) is caught so the pcap file is always closed cleanly and a summary is printed.

## Ideas for extending it

- **IPv6**: handle EtherType `0x86DD` with a 40-byte fixed header (`!IHBB16s16s`).
- **ARP**: EtherType `0x0806`, 28-byte body with sender/target MAC and IP.
- **DNS**: parse UDP payloads on port 53 (header `!HHHHHH`, then length-prefixed labels).
- **Kernel filtering**: attach a BPF program with `SO_ATTACH_FILTER` so unwanted packets never reach Python.
- **Statistics**: count packets and bytes per protocol, host or port and print a table on exit.
