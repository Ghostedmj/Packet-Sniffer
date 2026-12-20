# Troubleshooting and FAQ

### `Raw sockets need root: run with sudo.`

Raw sockets can read all traffic on the machine, so Linux restricts them. Either run with `sudo`, or give your Python interpreter the capability:

```bash
sudo setcap cap_net_raw+ep "$(readlink -f "$(which python3)")"
```

This applies to **every** script run with that interpreter. A safer option is a dedicated virtual environment's Python, or just using `sudo`. Remove it with `sudo setcap -r <path>`.

### `AF_PACKET is Linux-only.`

macOS and Windows don't have `AF_PACKET`. Options there:

- **Scapy** (`pip install scapy`; needs Npcap on Windows)
- **tcpdump** (built into macOS)
- **Wireshark**

WSL2 on Windows runs a real Linux kernel, so pysniff works inside it, but it only sees the WSL virtual network, not your Windows traffic.

### I see every packet twice on `lo`

That's expected for raw sockets on loopback (each packet is both sent and received). pysniff drops the outgoing copy when you pass `-i lo`. Without `-i` (all interfaces), you may still see doubles for loopback traffic.

### I see nothing

- Check the interface name with `ip link` (`eth0` may be `enp3s0`, Wi-Fi may be `wlp2s0`).
- Your filters may be too narrow — try without `--port`/`--host`.
- Generate traffic: `curl http://example.com` or `ping 1.1.1.1`.

### I can't see other devices' traffic

On a switched network, other devices' traffic never reaches your network card. pysniff doesn't enable promiscuous or Wi-Fi monitor mode. Only monitor networks you're authorized to.

### Can it read HTTPS or passwords?

No. With TLS the payload is encrypted; you'll see addresses, ports, sizes and timing only. pysniff doesn't decrypt anything.

### Wireshark says the pcap is cut short

The file is finalized when pysniff exits. Stop it with Ctrl+C (handled cleanly) rather than killing the process.

### The website's assistant says "the model file could not load"

Serve the folder through a web server (`python3 -m http.server`) instead of opening `index.html` directly.

### Is this legal?

Capturing traffic on your own devices and networks, or where you have explicit permission, is fine. Intercepting other people's communications without consent is illegal in many jurisdictions (for example, under wiretapping laws in the US). When in doubt, don't.
