import { writeFileSync } from "node:fs";
const { openChrome, pause } = await import("../../web/tests/chrome.js");
const page = await openChrome("http://localhost:8791/", 1280, 760, { ready: "!document.getElementById('hero').hidden" });
const urls = await page.run(`(() => { const s = document.getElementById("hero-angle"), c = document.getElementById("hero-puzzle"); return [15,22,25,30,35,40,45,60].map(d => { s.value = d; s.dispatchEvent(new Event("input")); const o = document.createElement("canvas"); o.width=o.height=420; const x=o.getContext("2d"); x.fillStyle="white"; x.fillRect(0,0,420,420); x.drawImage(c,0,0,420,420); x.fillStyle="red"; x.font="24px sans-serif"; x.fillText(d,4,24); return o.toDataURL("image/jpeg",.9); }); })()`);
urls.forEach((u, i) => writeFileSync(`${process.argv[2]}/hero-${i}.jpg`, Buffer.from(u.split(",")[1], "base64")));
await page.close();
