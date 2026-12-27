import { phone, pause, S } from "./lib.mjs";
const [,, port, tag, only] = process.argv;
const flat = tag.includes("flat");
for (const [w, h] of [[320, 568], [390, 780], [390, 620], [844, 390], [768, 1024], [1280, 860]]) {
  if (only && !only.split(",").includes(`${w}x${h}`)) continue;
  const page = await phone(`http://127.0.0.1:${port}/play/`, w, h, { touch: w < 1000, flags: flat ? ["--disable-webgl"] : [] });
  const shot = (n) => page.picture(`${S}/shots/${tag}-${w}x${h}-${n}.png`);
  await pause(400); await shot("1");
  const size = await page.run(`(() => { const b = (q) => { const r = document.querySelector(q)?.getBoundingClientRect(); return r && [r.top, r.bottom].map(Math.round); };
    return { sideways: document.documentElement.scrollWidth - innerWidth, tall: document.documentElement.scrollHeight, stage: b(".stage"), tray: b(".tray"), actions: b(".actions"), more: b(".more") }; })()`);
  console.log(w, h, JSON.stringify(size));
  await page.run(`(() => { for (const n of [0,1,2,3,4,5]) { document.querySelectorAll(".tray-slot")[n].click(); document.querySelectorAll(".board-slot")[n*2].click(); } })()`);
  await page.click("#check"); await pause(200); await page.run("document.querySelectorAll('.tray-slot')[9].click()"); await pause(200); await shot("2");
  await page.click("#solve"); await pause(400);
  if (await page.run("document.getElementById('pinned').open")) await page.run("document.getElementById('pinned').close()");
  await pause(300); await shot("3");
  if (page.errors.length) console.log("errors", page.errors);
  await page.close();
}
