"""Fill template.html with the sniffer source, the demo capture and the live demo -> website/index.html."""
import html, json, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
t = open(os.path.join(ROOT, "model", "template.html")).read()
code = html.escape(open(os.path.join(ROOT, "sniffer.py")).read())
run = [l for l in open(os.path.join(ROOT, "demo", "capture.txt")).read().splitlines() if l.strip()]
import base64
live = open(os.path.join(ROOT, "model", "live_section.html")).read()
livejs = open(os.path.join(ROOT, "model", "live.js")).read().replace(
    "{{PCAP}}", base64.b64encode(open(os.path.join(ROOT, "demo", "demo.pcap"), "rb").read()).decode())
t = t.replace("{{LIVE}}", live).replace("{{LIVEJS}}", livejs)
open(os.path.join(ROOT, "website", "index.html"), "w").write(t.replace("{{CODE}}", code).replace("{{RUN}}", json.dumps(run)))
print("wrote website/index.html")
