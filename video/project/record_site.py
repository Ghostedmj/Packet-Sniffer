"""Film the website in use with Playwright's screen recorder; log when each action happens.

First serve a copy of website/ that also holds the site's fonts in f/ (see docs/VIDEO.md):
    python3 -m http.server 8771   # from that folder
"""
import json, time, glob, os, shutil
from playwright.sync_api import sync_playwright

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rec")
shutil.rmtree(OUT, ignore_errors=True); os.makedirs(OUT)
FONTS = """
@font-face{font-family:"Space Grotesk";font-weight:500;src:url(/f/space-grotesk-latin-500-normal.woff2)}
@font-face{font-family:"Space Grotesk";font-weight:700;src:url(/f/space-grotesk-latin-700-normal.woff2)}
@font-face{font-family:"JetBrains Mono";font-weight:400;src:url(/f/jetbrains-mono-latin-400-normal.woff2)}
@font-face{font-family:"JetBrains Mono";font-weight:600;src:url(/f/jetbrains-mono-latin-600-normal.woff2)}
#fakecur{position:fixed;z-index:99999;width:22px;height:22px;margin:-4px 0 0 -4px;pointer-events:none;transition:transform .12s}
#fakecur.down{transform:scale(.8)}
"""
CURSOR = """
const c=document.createElement('div');c.id='fakecur';
c.innerHTML='<svg viewBox="0 0 24 24" width="22" height="22"><path d="M3 2l7.5 19 2.6-7.9L21 10.5z" fill="#fff" stroke="#000" stroke-width="1.6" stroke-linejoin="round"/></svg>';
document.body.appendChild(c);c.style.left='-50px';
addEventListener('mousemove',e=>{c.style.left=e.clientX+'px';c.style.top=e.clientY+'px'},true);
addEventListener('mousedown',()=>c.classList.add('down'),true);addEventListener('mouseup',()=>c.classList.remove('down'),true);
"""
marks = {}
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=os.environ.get("CHROME", "/usr/bin/google-chrome"))
    ctx = b.new_context(viewport={"width": 1280, "height": 720}, record_video_dir=OUT, record_video_size={"width": 1280, "height": 720})
    pg = ctx.new_page(); T0 = time.time()
    mark = lambda k: marks.__setitem__(k, round(time.time() - T0, 2))
    pg.goto("http://127.0.0.1:8771/")
    pg.add_style_tag(content=FONTS); pg.evaluate(CURSOR)
    pg.evaluate("document.fonts.ready"); pg.wait_for_timeout(600)
    pg.mouse.move(900, 500)
    mark("hero"); pg.wait_for_timeout(4200)

    def glide(sel, dur=700, dx=0, dy=0):
        box = pg.locator(sel).first.bounding_box()
        pg.mouse.move(box["x"] + box["width"] / 2 + dx, box["y"] + box["height"] / 2 + dy, steps=max(8, dur // 30))
    def click(sel):
        glide(sel); pg.wait_for_timeout(150); pg.locator(sel).first.click(); pg.wait_for_timeout(100)

    # scroll to live demo
    pg.evaluate("window.scrollTo({top:document.getElementById('live').offsetTop-62,behavior:'smooth'})")
    mark("live"); pg.wait_for_timeout(7000)            # real capture replays on its own
    click("button[data-s=http]"); mark("http"); pg.wait_for_timeout(2600)
    down = "window.scrollTo({top:document.querySelector('#live .lgrid').getBoundingClientRect().top+scrollY-74,behavior:'smooth'})"
    up = "window.scrollTo({top:document.getElementById('live').offsetTop-62,behavior:'smooth'})"
    pg.evaluate(down); pg.wait_for_timeout(1300)
    row = "#plist div[data-i]:has-text('GET / HTTP')"
    click(row); mark("inspect"); pg.wait_for_timeout(900)
    for fld in ["Destination port", "Header length / flags"]:
        glide(f"#insp .lay span:has-text('{fld}')", 600); pg.wait_for_timeout(1300)
    pg.locator("#insp").evaluate("e=>e.scrollTo({top:e.scrollHeight,behavior:'smooth'})"); pg.wait_for_timeout(700)
    glide("#insp .lay span:has-text('bytes')", 600); mark("hex"); pg.wait_for_timeout(1700)
    glide("#insp .lay span:has-text('Source IP')", 500); pg.wait_for_timeout(1300)
    # filters
    pg.evaluate(up); pg.wait_for_timeout(1100)
    glide("#fproto"); pg.wait_for_timeout(200); pg.select_option("#fproto", "udp")
    mark("filter"); pg.wait_for_timeout(800)
    click("button[data-s=dns]"); pg.wait_for_timeout(2600)
    pg.select_option("#fproto", ""); click("button[data-s=https]"); mark("https"); pg.wait_for_timeout(2600)
    pg.evaluate(down); pg.wait_for_timeout(1500)
    click("#plist div[data-i]:has-text('[PSH,ACK]') >> nth=-1"); pg.wait_for_timeout(500)
    pg.locator("#insp").evaluate("e=>e.scrollTo({top:e.scrollHeight,behavior:'smooth'})"); pg.wait_for_timeout(600)
    glide("#insp .lay span:has-text('bytes')", 600); pg.wait_for_timeout(2400)
    # AI assistant
    pg.evaluate("window.scrollTo({top:document.getElementById('ask').offsetTop-62,behavior:'smooth'})")
    pg.wait_for_timeout(1300); mark("ask")
    click("#q"); pg.keyboard.type("Can it read my HTTPS traffic?", delay=55); pg.wait_for_timeout(300); pg.keyboard.press("Enter")
    pg.wait_for_timeout(3600)
    click("#chips button >> nth=0"); pg.wait_for_timeout(3400)
    click("#q"); pg.keyboard.type("tell me a joke", delay=55); pg.keyboard.press("Enter"); mark("other"); pg.wait_for_timeout(3200)
    mark("end")
    vid = pg.video.path(); ctx.close(); b.close()
shutil.move(vid, OUT + "/site.webm")
json.dump(marks, open(OUT + "/marks.json", "w"), indent=1)
print(marks)
