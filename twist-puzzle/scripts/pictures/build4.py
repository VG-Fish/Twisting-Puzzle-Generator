import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
from workdir import WORK

import json, re

S = WORK
d = json.load(open(S + "/page4.json"))
old = open(Path(__file__).with_name("page3.html")).read()
css = re.search(r"<style>(.*?)</style>", old, re.S)[1]
css += """
.top{display:grid;grid-template-columns:minmax(0,1.25fr) minmax(0,1fr);gap:clamp(24px,4vw,56px);align-items:center}
.wipe{position:relative;aspect-ratio:1;max-width:680px}.wipe img{position:absolute;inset:0}.wipe i{position:absolute;top:0;bottom:0;width:2px;background:var(--wipe);transform:translateX(-1px);pointer-events:none}
:root{--wipe:#ff8240}.wipe input{position:absolute;inset:0;height:100%;opacity:0;cursor:ew-resize;touch-action:pan-y}.wipe:has(input:focus-visible){outline:3px solid var(--wipe);outline-offset:3px}
.ends{display:flex;justify-content:space-between;gap:12px;font-size:14px;padding-top:6px;max-width:680px}
.field button{border-color:#fff7}.field button[aria-pressed=true]{background:#ff8240;border-color:#ff8240;color:#1b1310}
.three{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin-top:20px}th:first-child,td:first-child{text-align:left}td{white-space:normal}
@media(max-width:820px){.top{grid-template-columns:minmax(0,1fr)}}@media(max-width:560px){th{white-space:normal;vertical-align:bottom}th,td{padding:7px 6px}.three{grid-template-columns:minmax(0,1fr)}}
"""
R = d["R"]
pc = lambda x: f"{round(100 * x)}%"
n = lambda x: f"{x:,}"
cols = [("off", "No redraw"), ("fig", "Sol redrawn"), ("all", "Sol and wall redrawn")]
rows = [
    ("Face lines away from hair kept", lambda r: pc(r["free"][0])),
    ("All face lines kept", lambda r: pc(r["kept"][0])),
    ("Hand lines kept", lambda r: pc(r["kept"][1])),
    ("Jaw, shirt and collar lines kept", lambda r: pc(r["kept"][2])),
    ("Score", lambda r: f"{r['score']:.2f}"),
    ("Score if bits under 0.6 mm drop out", lambda r: f"{r['harsh']:.2f}"),
    ("Color error, lower is better", lambda r: f"{r['sol']:.2f}"),
    ("Pieces to print, whole puzzle", lambda r: n(r["pieces"])),
    ("Filament changes", lambda r: str(r["ch"])),
]
table = (
    "<table><thead><tr><th></th>"
    + "".join(f"<th>{t}</th>" for _, t in cols)
    + "</tr></thead><tbody>"
    + "".join(f"<tr><td>{t}</td>" + "".join(f"<td>{f(R[k])}</td>" for k, _ in cols) + "</tr>" for t, f in rows)
    + "</tbody></table>"
)
wt = (
    "<table><thead><tr><th>Line width</th><th>Score</th><th>Score if bits under 0.6 mm drop out</th></tr></thead><tbody>"
    + "".join(f"<tr><td>{w} mm</td><td>{a:.2f}</td><td>{b:.2f}</td></tr>" for w, a, b, _ in d["W"])
    + "</tbody></table>"
)
crop = (
    lambda f,
    x,
    y,
    w,
    t: f'<figure><div class="crop" role="img" aria-label="{t}"><img src="img/{f}.webp" alt="" style="width:{80000 / w:.2f}%;left:{-100 * x / w:.2f}%;top:{-115 * y / w:.2f}%"></div><figcaption>{"No redraw" if f == "sol-off" else "Redrawn"}</figcaption></figure>'
)
zoom = "".join(
    f'<div><h3>{t}</h3><div class="pair">{crop("sol-off", x, y, w, t + ", no redraw")}{crop("sol-fig", x, y, w, t + ", redrawn")}</div></div>'
    for t, x, y, w in (
        ("Right eye and nose", 405, 400, 195),
        ("Ear", 80, 440, 135),
        ("Left eye and eyebrow", 255, 335, 150),
        ("Collar and jaw", 180, 630, 190),
    )
)
add = R["fig"]["pieces"] - R["off"]["pieces"]
fig = lambda f, a, c: f'<figure><img src="img/{f}.webp" alt="{a}"><figcaption>{c}</figcaption></figure>'
html = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Sol with and without redrawn lines</title>
<meta name="claude:search" content="Comparison of a simulated three-filament print of Sol with no line redraw and with ink lines redrawn 0.45 mm wide. Drag a divider across the picture, see close-ups of the eyes, ear, nose and collar, and compare scores, pieces and filament changes. Chocolate brown and white layout with orange highlights.">
<meta name="viewport" content="width=device-width,initial-scale=1">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Archivo:wght@400;500;700&display=swap">
<style>{css}</style></head><body>
<header class="band field"><div class="in top"><div>
<div class="wipe"><img src="img/sol-off.webp" alt="Sol in the simulated print with no line redraw"><img id="over" src="img/sol-fig.webp" alt="Sol in the simulated print with redrawn lines"><i id="bar"></i><input id="cut" type="range" min="0" max="100" value="50" aria-label="Move the divider between no redraw and the other version"></div>
<div class="ends"><span>No redraw</span><span id="name">Sol redrawn</span></div></div>
<div><h1>Redrawing makes Sol’s lines solid</h1>
<p>Drag across the picture to compare. Without a redraw, the eye outlines fade to grey, one nostril is missing and the ear is in pieces. With Ayeon’s settings, those lines come back in chocolate.</p>
<div class="btns" role="group" aria-label="Version on the right"><button type="button" data-v="sol-fig" aria-pressed="true">Sol redrawn</button><button type="button" data-v="sol-all" aria-pressed="false">Sol and wall redrawn</button><button type="button" data-v="original" aria-pressed="false">Original art</button></div>
<p style="margin:0">With only Sol redrawn:</p><ul class="facts" style="margin-top:8px"><li><span>Face lines away from hair kept</span><b>{pc(R["off"]["free"][0])} → {pc(R["fig"]["free"][0])}</b></li><li><span>All face lines kept</span><b>{pc(R["off"]["kept"][0])} → {pc(R["fig"]["kept"][0])}</b></li><li><span>Hand lines kept</span><b>{pc(R["off"]["kept"][1])} → {pc(R["fig"]["kept"][1])}</b></li><li><span>Jaw, shirt and collar lines kept</span><b>{pc(R["off"]["kept"][2])} → {pc(R["fig"]["kept"][2])}</b></li><li><span>Extra pieces to print</span><b>{n(add)}</b></li><li><span>Filament changes</span><b>Still {R["fig"]["ch"]}</b></li></ul></div></div></header>
<section class="band"><div class="in"><h2>Up close, grey and broken lines turn solid</h2><p>Crops of the simulated print. The faint diagonal dots are ridge tips, where Ayeon’s picture shows through. They’re there either way.</p><div class="zoom">{zoom}</div></div></section>
<section class="band flush"><div class="in"><h2>Leave the wall as it is</h2><p>Redrawing the wall too adds a loose strand of hair on the left and a few cleaner waves. It costs {n(R["all"]["pieces"] - R["fig"]["pieces"])} more pieces and does almost nothing for Sol.</p>
<div class="three">{fig("sol-off", "Whole picture with no redraw", "No redraw")}{fig("sol-fig", "Whole picture with only Sol redrawn", "Sol redrawn")}{fig("sol-all", "Whole picture with Sol and the wall redrawn", "Sol and wall redrawn")}</div>
<div class="scroll" tabindex="0" style="max-height:none;margin-top:22px">{table}</div></div></section>
<section class="band flush"><div class="in sol"><div><h2>Both pictures, both redrawn</h2><p>These are the two sides of one puzzle. Sol’s new lines change about 1 in 5,000 dots of Ayeon’s picture, so that side looks the same as before.</p></div><div class="pair">{fig("sol-fig", "Sol with redrawn lines", "Sol")}{fig("ayeon-fig", "Ayeon with redrawn lines", "Ayeon")}</div></div></section>
<section class="band flush"><div class="in"><h2>Ayeon’s settings also suit Sol</h2><p>I tested 121 combinations on Sol. The best scored 0.85, against 0.84 for line strength 4 and width 0.45 mm, and I couldn’t see a real difference. Using the same settings keeps both sides matching.</p>
<details><summary>Scores for each line width</summary><div class="scroll" tabindex="0">{wt}</div></details></div></section>
<footer class="band field"><div class="in"><h2>Before you print</h2><div class="notes">
<div><h3>What the other quarter is</h3><p>About a quarter of the face lines still don’t count as kept. Nearly all of them run along the hair, where the outline and the hair are the same chocolate. You still see that edge.</p></div>
<div><h3>How lines were counted</h3><p>A separate method found Sol’s lines in the original art, then I checked which ones show in chocolate in the simulated print. Grey lines count as lost.</p></div>
<div><h3>Still a simulation</h3><p>Nothing has been printed. Spool colors are estimates, and the hinges are untested at 0.28 mm layers. Print two tiles first.</p></div></div></div></footer>
<script>{{
const $=i=>document.getElementById(i),cut=$('cut');
const move=()=>{{$('over').style.clipPath=`inset(0 0 0 ${{cut.value}}%)`;$('bar').style.left=cut.value+'%';cut.setAttribute('aria-valuetext',cut.value+'% no redraw')}};cut.oninput=move;move();
const b=[...document.querySelectorAll('[data-v]')];b.forEach(x=>x.onclick=()=>{{b.forEach(y=>y.setAttribute('aria-pressed',y===x));$('over').src=`img/${{x.dataset.v}}.webp`;$('over').alt=x.textContent;$('name').textContent=x.textContent}});
}}</script></body></html>"""
open(S + "/page4/index.html", "w").write(html)
