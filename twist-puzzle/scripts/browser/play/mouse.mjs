import assert from "node:assert/strict";
import { phone, pause, S } from "./lib.mjs";
for (const port of [5242, 5252]) {
  const page = await phone(`http://127.0.0.1:${port}/play/`, 1280, 860, { touch: false });
  await page.run(`(() => { const random = Math.random, turns = [1, 0, 2, 3, 0, 1, 3, 0, 2, 1, 0, 3, 2, 0, 1, 2];
    Math.random = () => turns.length ? turns.shift() / 4 : 0.999; document.getElementById("shuffle").click(); Math.random = random; })()`);
  const TURNS = [1, 0, 2, 3, 0, 1, 3, 0, 2, 1, 0, 3, 2, 0, 1, 2];
  for (let n = 0; n < 15; n++) { await page.run(`document.querySelectorAll(".tray-slot")[${n}].click()`);
    for (let t = TURNS[n]; t % 4; t++) await page.click("#rotate");
    await page.run(`document.querySelectorAll(".board-slot")[${n}].click()`); }
  await page.click("#check"); await pause(300); await page.picture(`${S}/shots/mouse-${port}.png`);
  assert.match(await page.text("status"), /15 of 15/);
  // The last piece by mouse: it is dropped where the pointer is. Then turn it with R to solve the puzzle.
  const a = await page.mid(".tray-slot", 15), b = await page.mid(".board-slot", 15);
  await page.drag(...a, b[0] - a[0], b[1] - a[1]); assert.equal(await page.text("progress"), "16 / 16 placed");
  await page.key("r"); await page.key("r"); await pause(300);
  assert.equal(await page.text("board-title"), "Picture A"); assert.equal(await page.run("document.activeElement.id"), "twist");
  await page.click("#shuffle"); assert.equal(await page.text("board-title"), "Build picture A");
  console.log(port, "ok", await page.run("[...document.querySelectorAll('.mast nav a')].map((a) => a.textContent)"), page.errors); await page.close();
}
