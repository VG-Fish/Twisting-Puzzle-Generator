import { writeFileSync } from "node:fs";
const { openChrome, pause } = await import("../../web/tests/chrome.js");
const S = process.argv[2];
for (const [w,h] of [[390,664],[1226,680],[844,390]]) {
  const page = await openChrome("http://localhost:8793/", w, h, { ready: "!document.getElementById('hero').hidden", flags: ["--force-prefers-reduced-motion"] });
  await pause(1000);
  const shot = async (n) => writeFileSync(`${S}/rot-${w}-${n}.png`, Buffer.from((await page.send("Page.captureScreenshot", { format: "png" })).data, "base64"));
  await shot("best");
  const r = await page.run(`(() => { const r=document.querySelector("#hero .preview-stage").getBoundingClientRect(); return [r.x+r.width/2, r.y+r.height/2, r.width]; })()`);
  const drag = async (dx, dy) => { const m=(type,x,y)=>page.send("Input.dispatchMouseEvent",{type,x,y,button:"left",buttons:1,clickCount:1});
    await m("mousePressed",r[0],r[1]); for(let i=1;i<=10;i++) await m("mouseMoved",r[0]+dx*i/10,r[1]+dy*i/10); await m("mouseReleased",r[0]+dx,r[1]+dy); await pause(200); };
  await drag(-r[2]*.4, 0); await shot("side");
  await page.run(`(() => { const s=document.getElementById("hero-angle"); s.value=40; s.dispatchEvent(new Event("input")); })()`); await drag(0,-r[2]*.25); await shot("half");
  await drag(-r[2]*.45, 0); await drag(-r[2]*.45, 0); await shot("behind");
  if (page.errors.length) console.log(w, page.errors);
  await page.close();
}
