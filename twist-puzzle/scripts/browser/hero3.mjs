import { writeFileSync } from "node:fs";
const { openChrome, pause } = await import("../../web/tests/chrome.js");
const page = await openChrome("http://localhost:8792/", 1280, 860, { ready: "!document.getElementById('example').disabled" });
await page.click("#example"); await page.until("!document.getElementById('make').disabled");
await page.click("#make"); await page.until("!document.getElementById('angle').disabled && !document.getElementById('preview').hidden", "p", 60); await pause(2500);
for (const d of [0,15,22,30,45,90]) { await page.run(`(() => { const s=document.getElementById("angle"); s.value=${d}; s.dispatchEvent(new Event("input")); })()`); await pause(400); const b = await page.run(`(() => { const r=document.querySelector(".preview-stage").getBoundingClientRect(); return {x:r.x,y:r.y,width:r.width,height:r.height,scale:.8}; })()`); const { data } = await page.send("Page.captureScreenshot", { format: "png", clip: b }); writeFileSync(`${process.argv[2]}/v-${d}.png`, Buffer.from(data, "base64")); }
await page.close();
