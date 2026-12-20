"""Fill template.html with the sniffer source and the demo capture -> website/index.html."""
import html, json, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
t = open(os.path.join(ROOT, "model", "template.html")).read()
code = html.escape(open(os.path.join(ROOT, "sniffer.py")).read())
run = [l for l in open(os.path.join(ROOT, "demo", "capture.txt")).read().splitlines() if l.strip()]
open(os.path.join(ROOT, "website", "index.html"), "w").write(t.replace("{{CODE}}", code).replace("{{RUN}}", json.dumps(run)))
print("wrote website/index.html")
