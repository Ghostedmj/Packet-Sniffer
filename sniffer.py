#!/usr/bin/env python3
"""
pysniff — a small packet sniffer written with nothing but the Python standard library.

How it works
  1. Open a raw AF_PACKET socket (Linux). The kernel hands us every Ethernet
     frame that crosses the chosen interface, headers included.
  2. Peel the layers off each frame with struct.unpack:
        Ethernet (14 bytes) -> IPv4 (20+ bytes) -> TCP / UDP / ICMP
  3. Apply optional filters (protocol, port, host), print a one-line summary,
     and optionally save every frame to a .pcap file Wireshark can open.

Run it as root (raw sockets need CAP_NET_RAW):
    sudo python3 sniffer.py -i lo -c 20
    sudo python3 sniffer.py --proto tcp --port 80 -w capture.pcap

Only capture traffic on networks you own or are allowed to monitor.
"""
import argparse
import socket
import struct
import sys
import time

ETH_P_ALL = 0x0003          # "give me every protocol"
ETH_HDR = struct.Struct("!6s6sH")
IP_PROTOS = {1: "ICMP", 6: "TCP", 17: "UDP"}
TCP_FLAGS = [(0x01, "FIN"), (0x02, "SYN"), (0x04, "RST"), (0x08, "PSH"),
             (0x10, "ACK"), (0x20, "URG")]


# ---------------------------------------------------------------- parsers
def mac(b: bytes) -> str:
    return ":".join(f"{x:02x}" for x in b)


def parse_ethernet(frame: bytes):
    dst, src, ethertype = ETH_HDR.unpack(frame[:14])
    return {"src": mac(src), "dst": mac(dst), "type": ethertype}, frame[14:]


def parse_ipv4(data: bytes):
    ver_ihl, tos, total_len, ident, flags_frag, ttl, proto, csum, src, dst = \
        struct.unpack("!BBHHHBBH4s4s", data[:20])
    ihl = (ver_ihl & 0x0F) * 4                      # header length in bytes
    return {
        "version": ver_ihl >> 4, "ihl": ihl, "len": total_len, "ttl": ttl,
        "proto": proto, "src": socket.inet_ntoa(src), "dst": socket.inet_ntoa(dst),
    }, data[ihl:total_len]


def parse_tcp(data: bytes):
    sport, dport, seq, ack, off_flags, window = struct.unpack("!HHIIHH", data[:16])
    offset = (off_flags >> 12) * 4
    flags = [name for bit, name in TCP_FLAGS if off_flags & bit]
    return {"sport": sport, "dport": dport, "seq": seq, "ack": ack,
            "flags": flags, "window": window}, data[offset:]


def parse_udp(data: bytes):
    sport, dport, length, _ = struct.unpack("!HHHH", data[:8])
    return {"sport": sport, "dport": dport, "len": length}, data[8:]


def parse_icmp(data: bytes):
    icmp_type, code, _ = struct.unpack("!BBH", data[:4])
    names = {0: "echo-reply", 8: "echo-request", 3: "unreachable", 11: "time-exceeded"}
    return {"type": icmp_type, "code": code, "name": names.get(icmp_type, str(icmp_type))}, data[4:]


def preview(payload: bytes, n: int = 32) -> str:
    """Printable preview of the first bytes of a payload."""
    return "".join(chr(b) if 32 <= b < 127 else "." for b in payload[:n])


# ---------------------------------------------------------------- pcap writer
class PcapWriter:
    """Writes the classic libpcap format (readable by Wireshark / tcpdump -r)."""

    def __init__(self, path: str):
        self.f = open(path, "wb")
        # magic, v2.4, tz, sigfigs, snaplen, linktype 1 = Ethernet
        self.f.write(struct.pack("<IHHiIII", 0xA1B2C3D4, 2, 4, 0, 0, 65535, 1))

    def write(self, frame: bytes, ts: float):
        sec, usec = int(ts), int((ts % 1) * 1_000_000)
        self.f.write(struct.pack("<IIII", sec, usec, len(frame), len(frame)))
        self.f.write(frame)

    def close(self):
        self.f.close()


# ---------------------------------------------------------------- main loop
def summarize(frame: bytes, args):
    """Return a summary line for the frame, or None if a filter rejects it."""
    eth, rest = parse_ethernet(frame)
    if eth["type"] != 0x0800:                 # only IPv4 in this sniffer
        return None if (args.proto or args.port or args.host) else \
            f"ETH  {eth['src']} -> {eth['dst']} type=0x{eth['type']:04x}"

    ip, rest = parse_ipv4(rest)
    proto = IP_PROTOS.get(ip["proto"], str(ip["proto"]))
    if args.proto and proto.lower() != args.proto:
        return None
    if args.host and args.host not in (ip["src"], ip["dst"]):
        return None

    if proto == "TCP":
        seg, payload = parse_tcp(rest)
        if args.port and args.port not in (seg["sport"], seg["dport"]):
            return None
        detail = (f"{ip['src']}:{seg['sport']} -> {ip['dst']}:{seg['dport']} "
                  f"[{','.join(seg['flags'])}] seq={seg['seq']} win={seg['window']} len={len(payload)}")
    elif proto == "UDP":
        seg, payload = parse_udp(rest)
        if args.port and args.port not in (seg["sport"], seg["dport"]):
            return None
        detail = f"{ip['src']}:{seg['sport']} -> {ip['dst']}:{seg['dport']} len={len(payload)}"
    elif proto == "ICMP":
        if args.port:
            return None
        seg, payload = parse_icmp(rest)
        detail = f"{ip['src']} -> {ip['dst']} {seg['name']} ttl={ip['ttl']}"
    else:
        payload = rest
        detail = f"{ip['src']} -> {ip['dst']} proto={proto}"

    line = f"{proto:<4} {detail}"
    if args.payload and payload:
        line += f'\n      payload: "{preview(payload)}"'
    return line


def main():
    ap = argparse.ArgumentParser(description="Tiny raw-socket packet sniffer")
    ap.add_argument("-i", "--iface", help="interface to bind (default: all)")
    ap.add_argument("-c", "--count", type=int, default=0, help="stop after N packets")
    ap.add_argument("--proto", choices=["tcp", "udp", "icmp"], help="protocol filter")
    ap.add_argument("--port", type=int, help="port filter (tcp/udp)")
    ap.add_argument("--host", help="only packets to/from this IPv4 address")
    ap.add_argument("-p", "--payload", action="store_true", help="show payload preview")
    ap.add_argument("-w", "--write", help="save matching frames to a .pcap file")
    args = ap.parse_args()

    try:
        sock = socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.ntohs(ETH_P_ALL))
    except PermissionError:
        sys.exit("Raw sockets need root: run with sudo.")
    except AttributeError:
        sys.exit("AF_PACKET is Linux-only.")
    if args.iface:
        sock.bind((args.iface, 0))

    pcap = PcapWriter(args.write) if args.write else None
    seen, start = 0, time.time()
    print(f"[*] sniffing on {args.iface or 'all interfaces'} — Ctrl+C to stop")
    try:
        while not args.count or seen < args.count:
            frame, addr = sock.recvfrom(65535)
            if addr[2] == socket.PACKET_OUTGOING and args.iface == "lo":
                continue                      # loopback shows each packet twice
            line = summarize(frame, args)
            if line is None:
                continue
            seen += 1
            print(f"{seen:>4} {time.time() - start:7.3f}s  {line}", flush=True)
            if pcap:
                pcap.write(frame, time.time())
    except KeyboardInterrupt:
        pass
    finally:
        if pcap:
            pcap.close()
        print(f"[*] {seen} packets captured" + (f", saved to {args.write}" if pcap else ""))


if __name__ == "__main__":
    main()
