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


test("taps under a slow processor", async () => {
  const page = await openPhone(768, 1024);
  try {
    await page.tap("#example"); await page.until("!document.getElementById('make').disabled");
    await page.tap("#make"); await page.until("!document.getElementById('preview').hidden && !document.getElementById('angle').disabled", "preview", 60);
    await page.run("location.href = document.getElementById('play-link').href; 0"); await pause(1500);
    await page.until("document.querySelectorAll('.tray-slot').length === 16 && !document.getElementById('solve').disabled", "pieces", 60);
    for (const rate of [1, 6, 20]) {
      await page.send("Emulation.setCPUThrottlingRate", { rate });
      let late = 0, lost = 0, worst = 0;
      for (let n = 0; n < 12; n += 1) {
        await page.run("document.getElementById('shuffle').click(); 0"); await pause(300);
        await page.until("document.getElementById('progress').textContent.startsWith('0')", "a fresh board");
        await page.tap(".tray-slot", 8); await page.until("!document.getElementById('rotate').disabled", "selected");
        await page.tap("#rotate"); await page.until("/turned/.test(document.getElementById('status').textContent)", "turned");
        await page.tap(".board-slot", 2);
        const start = Date.now(), now = await page.text("progress");
        if (!now.startsWith("1")) { late += 1; try { await page.until("document.getElementById('progress').textContent.startsWith('1')", "placed", 8); worst = Math.max(worst, Date.now() - start); } catch { lost += 1; } }
      }
      console.log("slowed", rate, "times: late", late, "lost", lost, "worst extra wait", worst, "ms");
    }
  } finally { await page.close(); }
});
