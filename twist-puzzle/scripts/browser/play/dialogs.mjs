import { phone, pause, S } from "./lib.mjs";
const [,, port, tag] = process.argv;
for (const [w, h] of [[390, 780], [844, 390], [1280, 860]]) {
  const page = await phone(`http://127.0.0.1:${port}/play/`, w, h, { touch: w < 1000 });
  const shot = (n) => page.picture(`${S}/shots/${tag}-${w}x${h}-${n}.png`);
  const fits = (id) => page.run(`(() => { const d = document.getElementById("${id}"), c = d.querySelector("form button").getBoundingClientRect(); return [d.scrollHeight - d.clientHeight, Math.round(c.top), Math.round(c.bottom), innerHeight]; })()`);
  await page.click("#reference"); await pause(600); await shot("guide"); console.log(w, "guide", await fits("guide")); await page.run("document.getElementById('guide').close()");
  await page.click("#solve"); if (tag === "rel") await page.click("#show-pins");
  await page.until("!document.getElementById('pinned-controls').hidden", "pins", 120); await pause(400); await shot("pinned"); console.log("pinned", await fits("pinned"));
  await page.click("#pinned-a"); await pause(900); await shot("pinned-a");
  await page.run("document.getElementById('pinned').close()");
  if (tag !== "rel") { await page.click("#show-layers"); await page.until("!document.getElementById('layers-controls').hidden", "layers", 120); await pause(500); await shot("layers"); console.log("layers", await fits("layers")); }
  else { await page.click("#twist"); await pause(250); await shot("turning"); await pause(800); await shot("b"); console.log(await page.text("board-title"), await page.text("status"), await page.text("twist")); }
  if (page.errors.length) console.log("errors", page.errors);
  await page.close();
}
