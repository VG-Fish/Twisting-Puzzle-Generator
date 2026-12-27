import assert from "node:assert/strict";
import { phone, pause, S } from "./lib.mjs";
for (const port of [5242, 5252]) for (const [w, h] of [[390, 480], [390, 780], [844, 390], [320, 568]]) {
  const page = await phone(`http://127.0.0.1:${port}/play/`, w, h);
  const y = () => page.run("Math.round(scrollY)"), n = () => page.text("progress");
  const wide = await page.run("[document.documentElement.scrollWidth, document.querySelector('.mast nav a:last-of-type').getBoundingClientRect().right, document.querySelector('.play').getBoundingClientRect().right].map(Math.round)");
  // Drag from the tray. The piece floats 64px above the finger, so aim the finger 64px below the spot.
  const from = await page.mid(".tray-slot", 3), to = await page.mid(".board-slot", 6);
  const before = await y();
  let ghost;
  await page.swipe(...from, to[0], to[1] + 64, async () => {
    ghost = await page.run("(() => { const g = document.querySelector('.drag-ghost').getBoundingClientRect(); return [g.x + g.width / 2, g.bottom, document.querySelector('.over')?.dataset.slot]; })()");
    await page.picture(`${S}/shots/drag-${port}-${w}x${h}.png`); });
  assert.equal(await n(), "1 / 16 placed"); assert.equal(await y(), before, "dragging must not scroll"); assert.equal(ghost[2], "6");
  assert.ok(await page.run("document.querySelectorAll('.board-slot')[6].classList.contains('occupied')"));
  assert.equal(await page.run("document.querySelectorAll('.drag-ghost, .over, .lifted').length"), 0);
  // Board to another board spot.
  const p6 = await page.mid(".board-slot", 6), p9 = await page.mid(".board-slot", 9);
  await page.swipe(...p6, p9[0], p9[1] + 64);
  assert.ok(await page.run("document.querySelectorAll('.board-slot')[9].classList.contains('occupied') && !document.querySelectorAll('.board-slot')[6].classList.contains('occupied')"), "board to board");
  // Tap to let go, then tap a piece and a spot.
  await page.tap(...await page.mid(".board-slot", 9));
  await page.tap(...await page.mid(".tray-slot", 8));
  assert.match(await page.text("status"), /Piece selected/);
  await page.tap(...await page.mid("#rotate")); assert.match(await page.text("status"), /turned/);
  await page.tap(...await page.mid(".board-slot", 2)); assert.equal(await n(), "2 / 16 placed");
  // Back to the tray.
  const p2 = await page.mid(".board-slot", 2), t8 = await page.mid(".tray-slot", 8);
  if (t8[1] + 64 < h) { console.log(p2, t8, await y()); await page.swipe(...p2, t8[0], t8[1] + 64, async () => {
 console.log(await page.run(`[document.querySelector('.drag-ghost')?.getBoundingClientRect().y, document.querySelector('.over')?.outerHTML, scrollY, document.elementFromPoint(${p2}).outerHTML.slice(0,250), document.getElementById('status').textContent]`)); await page.picture(`${S}/shots/dbg.png`); }); assert.equal(await n(), "1 / 16 placed"); }
  // A swipe on an empty spot scrolls when there is something to scroll.
  const room = await page.run("document.documentElement.scrollHeight - innerHeight"), start = await y();
  const e = await page.mid(".board-slot", 13);
  await page.swipe(e[0], e[1], e[0], e[1] - 150); await pause(400);
  if (room > 5 && start < room - 5) assert.ok(await y() > start, `empty spot scrolls ${start} ${room}`);
  assert.equal(await n(), "1 / 16 placed");
  console.log(port, w, h, "ok", { wide, room, scrolled: await y() - start, ghost: ghost.map(Number), finger: to[1] + 64 }, page.errors);
  await page.close();
}
// Inside a frame on another origin, as on huggingface.co.
const page = await phone("http://localhost:8942/api/release", 390, 780, { ready: "true" });
await page.run(`document.body.innerHTML = '<div style="height:60px;background:#ddd">host</div><iframe src="http://127.0.0.1:5242/play/" style="border:0;width:390px;height:600px"></iframe>'; document.body.style.margin = 0; document.head.insertAdjacentHTML("beforeend", '<meta name=viewport content="width=device-width">')`);
await pause(4000); await page.picture(`${S}/shots/frame.png`); await page.close();
