// The whole app on phone screens, by touch, in a browser that drops cookies like the ones Hugging Face's frame meets on iPhones.
import assert from "node:assert/strict";
import { test } from "node:test";
import { openChrome, pause } from "../../../web/tests/chrome.js";

const READY = "document.querySelectorAll('#printer-options button').length > 0 && !document.getElementById('example').disabled";
const LIFT = 64; // a dragged piece floats this far above the finger, and lands where it is seen

async function openPhone(width, height, ready = READY, path = "/") {
  const page = await openChrome(new URL(path, process.env.ADDRESS).href, width, height, { ready });
  await page.send("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: 2, mobile: true });
  await page.send("Emulation.setTouchEmulationEnabled", { enabled: true, maxTouchPoints: 5 });
  await pause(300);
  const touch = (type, x, y) => page.send("Input.dispatchTouchEvent", { type, touchPoints: type === "touchEnd" ? [] : [{ x, y }] });
  return Object.assign(page, {
    text: (id) => page.run(`document.getElementById(${JSON.stringify(id)}).textContent`),
    // The middle of an element, scrolled into view first if it has to be.
    middle: (pick, n = 0) => page.run(`(() => { const one = document.querySelectorAll(${JSON.stringify(pick)})[${n}]; let r = one.getBoundingClientRect();
      if (r.top < 0 || r.bottom > innerHeight) { one.scrollIntoView({ block: "center", behavior: "instant" }); r = one.getBoundingClientRect(); }
      return [r.x + r.width / 2, r.y + r.height / 2]; })()`),
    async tap(pick, n) {
      const [x, y] = await page.middle(pick, n);
      const hit = await page.run(`(() => { const one = document.querySelectorAll(${JSON.stringify(pick)})[${n ?? 0}], hit = document.elementFromPoint(${x}, ${y}); return one === hit || one.contains(hit); })()`);
      assert.ok(hit, `something covers ${pick}`);
      await touch("touchStart", x, y);
      await touch("touchEnd");
      await pause(100);
    },
    async swipe([x, y], [toX, toY]) {
      await touch("touchStart", x, y);
      for (let n = 1; n <= 12; n += 1) {
        await touch("touchMove", x + (toX - x) * n / 12, y + (toY - y) * n / 12);
        await pause(16);
      }
      await touch("touchEnd");
      await pause(400);
    },
  });
}


test("holding a piece", async () => {
  const page = await openPhone(768, 1024);
  try {
    await page.tap("#example"); await page.until("!document.getElementById('make').disabled");
    await page.tap("#make"); await page.until("!document.getElementById('preview').hidden && !document.getElementById('angle').disabled", "preview", 60);
    await page.run("location.href = document.getElementById('play-link').href; 0"); await pause(1500);
    await page.until("document.querySelectorAll('.tray-slot').length === 16 && !document.getElementById('solve').disabled", "pieces", 60);

    await page.run(`window.seen = []; for (const t of ["pointerdown", "pointercancel", "pointerup", "contextmenu", "click"]) document.addEventListener(t, (e) => seen.push(t + (e.defaultPrevented ? "!" : "")), true); 0`);
    const touch = (type, x, y) => page.send("Input.dispatchTouchEvent", { type, touchPoints: type === "touchEnd" ? [] : [{ x, y }] });
    for (const ms of [50, 300, 700, 1200]) {
      await page.run("document.getElementById('shuffle').click(); seen.length = 0; 0"); await pause(300);
      let [x, y] = await page.middle(".tray-slot", 8);
      await touch("touchStart", x, y); await pause(ms); await touch("touchEnd"); await pause(300);
      console.log("held", ms, "ms: selected", await page.run("!document.getElementById('rotate').disabled"), await page.run("seen.join(' ')"));
      await page.run("document.getElementById('shuffle').click(); seen.length = 0; 0"); await pause(300);
      [x, y] = await page.middle(".tray-slot", 3); const [bx, by] = await page.middle(".board-slot", 6);
      await touch("touchStart", x, y); await pause(ms);
      for (let n = 1; n <= 12; n += 1) { await touch("touchMove", x + (bx - x) * n / 12, y + (by + 64 - y) * n / 12); await pause(16); }
      await touch("touchEnd"); await pause(300);
      console.log("held", ms, "ms, then dragged:", await page.text("progress"), await page.run("seen.join(' ')"));
    }
  } finally { await page.close(); }
});
