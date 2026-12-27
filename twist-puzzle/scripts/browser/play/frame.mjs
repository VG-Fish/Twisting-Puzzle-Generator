import assert from "node:assert/strict";
import { phone, pause, S } from "./lib.mjs";
let page = await phone("http://127.0.0.1:8942/api/release", 390, 780, { ready: "true" });
await page.run(`document.body.innerHTML = '<div style="height:60px;background:#ddd">host</div><iframe src="http://127.0.0.1:5242/play/" style="border:0;width:390px;height:620px"></iframe>'; document.body.style.margin = 0; document.head.insertAdjacentHTML("beforeend", '<meta name=viewport content="width=device-width">')`);
await pause(4000);
await page.picture(`${S}/shots/frame.png`);
await page.swipe(40, 60 + 440, 195, 60 + 250 + 64); await pause(300);
await page.picture(`${S}/shots/frame-dropped.png`); await page.close();
for (const [w, h] of [[390, 780], [1280, 860]]) {
  page = await phone("http://127.0.0.1:5262/play/", w, h, { touch: w < 1000, ready: "!document.getElementById('create-first').hidden" });
  await page.picture(`${S}/shots/empty-${w}.png`); console.log(await page.text("loading"), page.errors); await page.close();
}
