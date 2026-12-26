// The whole app on phone screens, by touch, in a browser that drops cookies like the ones Hugging Face's frame meets on iPhones.
import assert from "node:assert/strict";
import { test } from "node:test";
import { openChrome, pause } from "./chrome.js";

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
    async swipe([x, y], [toX, toY], hold = 0) {
      await touch("touchStart", x, y);
      if (hold) { // Chrome on a Mac never sends what a phone does when a picture is held
        await pause(hold);
        const opens = await page.run(`document.elementFromPoint(${x}, ${y}).dispatchEvent(new PointerEvent("contextmenu", { bubbles: true, cancelable: true }))`);
        assert.equal(opens, false, "holding a piece opens no menu");
      }
      for (let n = 1; n <= 12; n += 1) {
        await touch("touchMove", x + (toX - x) * n / 12, y + (toY - y) * n / 12);
        await pause(16);
      }
      await touch("touchEnd");
      await pause(400);
    },
  });
}

// What makes a page usable with a thumb: nothing off the side, targets big enough, and no field that makes an iPhone zoom in.
async function assertFits(page, where) {
  const found = await page.run(`(() => {
    const problems = [], wide = document.documentElement.scrollWidth - document.documentElement.clientWidth;
    if (wide > 0) problems.push("the page scrolls sideways by " + wide + "px");
    for (const one of document.querySelectorAll("a, button, input, select, summary, label.button, h1, h2, img, canvas")) {
      const r = one.getBoundingClientRect(), name = one.tagName + "#" + one.id + "." + one.className + " " + one.textContent.trim().slice(0, 24);
      if (!r.width || !r.height || !one.checkVisibility({ visibilityProperty: true }) || one.closest(".file-input")) continue;
      if (r.left < -1 || r.right > innerWidth + 1) problems.push(name + " is cut off at " + Math.round(r.left) + " to " + Math.round(r.right));
      if (one.matches("input:not([type=range], [type=checkbox]), select") && parseFloat(getComputedStyle(one).fontSize) < 16) problems.push(name + " makes an iPhone zoom in");
      if (one.matches("button, .button, summary, nav a") && getComputedStyle(one).userSelect !== "none") problems.push(name + " can have its words selected by a slow press");
      const inText = one.matches("p a, li a"), least = one.matches(".tray-slot, .board-slot") ? 24 : one.matches("[type=range]") ? 36 : 44;
      const target = one.matches("[type=checkbox]") ? one.closest("label").getBoundingClientRect() : r;
      if (one.matches("a, button, input, select, summary, label.button") && !inText && (target.height < least || target.width < Math.min(least, 40)))
        problems.push(name + " is only " + Math.round(target.width) + " x " + Math.round(target.height));
    }
    return problems;
  })()`);
  assert.deepEqual(found, [], where);
}

const inView = (page, pick) => page.run(`(() => { const r = document.querySelector(${JSON.stringify(pick)}).getBoundingClientRect(); return r.top >= 0 && r.bottom <= innerHeight; })()`);

for (const [width, height] of [[320, 568], [390, 664], [844, 390], [768, 1024]]) {
  test(`create, play and print by touch at ${width} x ${height}`, async () => {
    const page = await openPhone(width, height);
    try {
      assert.equal(await page.text("status"), "");
      await assertFits(page, "start");
      assert.ok(await inView(page, "#example"), "the first button is in view");

      await page.tap("#example");
      await page.until("!document.getElementById('make').disabled", "both pictures");
      await assertFits(page, "crop");
      await page.tap("#make");
      await page.until("!document.getElementById('angle').disabled && !document.getElementById('preview').hidden", "the preview", 60);
      await assertFits(page, "preview");
      await page.tap("#b");
      assert.equal(await page.text("degrees"), "90°");
      const model = await page.middle(".preview-stage"), room = await page.run("document.documentElement.scrollHeight - innerHeight - scrollY");
      if (room > 80) {
        const before = await page.run("scrollY");
        await page.swipe(model, [model[0], model[1] - 100]);
        assert.ok(await page.run("scrollY") > before, "a swipe on the 3D model scrolls the page");
      }

      await page.tap("#print-link");
      await assertFits(page, "printer list");
      await page.tap("#printer-options button", 1);
      await assertFits(page, "print");
      await page.run("for (const one of document.querySelectorAll('#print details')) one.open = true");
      await assertFits(page, "print with everything open");

      await page.tap("#play-link");
      await page.until("document.querySelectorAll('.tray-slot').length === 16 && !document.getElementById('solve').disabled", "the pieces", 60);
      await assertFits(page, "play");
      assert.ok(await inView(page, "#slots") && await inView(page, "#tray"), "the board and every piece fit on one screen");

      const top = await page.run("scrollY"), spot = await page.middle(".board-slot", 6);
      await page.swipe(await page.middle(".tray-slot", 3), [spot[0], spot[1] + LIFT]);
      assert.equal(await page.text("progress"), "1 / 16 placed");
      assert.ok(await page.run("document.querySelectorAll('.board-slot')[6].classList.contains('occupied')"), "the piece lands where it was seen");
      assert.equal(await page.run("scrollY"), top, "dragging a piece doesn't scroll the page");
      await page.tap(".tray-slot", 8);
      await page.until("document.querySelectorAll('.tray-slot')[8].ariaPressed === 'true'", "the tapped piece to be selected");
      await page.tap("#rotate");
      await page.until("/turned/.test(document.getElementById('status').textContent)", "the piece to turn");
      await page.tap(".board-slot", 2);
      await page.until("document.getElementById('progress').textContent === '2 / 16 placed'", "the second piece");

      // Android opens a menu when a picture is held, which would end the drag.
      const held = await page.middle(".tray-slot", 10), free = await page.middle(".board-slot", 9);
      await page.swipe(held, held, 900);
      await page.until("document.querySelectorAll('.tray-slot')[10].ariaPressed === 'true'", "the held piece to be selected");
      await page.swipe(held, [free[0], free[1] + LIFT], 900);
      await page.until("document.getElementById('progress').textContent === '3 / 16 placed'", "the piece dragged after holding it");

      await page.tap("#reference");
      await page.until("document.getElementById('guide-image').naturalWidth", "the guide picture");
      await assertFits(page, "guide");
      await page.tap("#guide form button");
      await page.tap("#solve");
      await assertFits(page, "solved");
      await page.tap("#twist");
      await page.until("/picture B/.test(document.getElementById('status').textContent)", "picture B");
      assert.deepEqual(page.errors, []);
    } finally {
      await page.close();
    }
  });
}

test("a huge sideways phone photo becomes a puzzle", async () => {
  const page = await openPhone(390, 664);
  try {
    await page.run(`document.getElementById('crop-editor').hidden = false; window.tops = new Set();
      new MutationObserver(() => tops.add(document.getElementById("make").getBoundingClientRect().top + scrollY)).observe(document.getElementById("status"), { childList: true, attributes: true })`);
    for (const view of ["a", "b"]) {
      await page.file(`upload-${view}`, process.env.PHOTO);
      await page.until(`(() => { const canvas = document.querySelectorAll('#crop-pair canvas')[${view === "a" ? 0 : 1}];
        const at = (y) => canvas.getContext("2d").getImageData(canvas.width / 2, canvas.height * y, 1, 1).data;
        return at(.1)[0] > 150 && at(.1)[2] < 100 && at(.9)[2] > 150 && at(.9)[0] < 100; })()`, `picture ${view}, red above blue`, 30);
    }
    await page.until("!document.getElementById('make').disabled", "both pictures");
    assert.equal(await page.run("tops.size"), 1, "the page stays put while a photo is read");
    await page.tap("#make");
    await page.until("!document.getElementById('angle').disabled && !document.getElementById('preview').hidden", "the preview", 60);
    assert.deepEqual(page.errors, []);
  } finally {
    await page.close();
  }
});

test("Play without a puzzle explains itself and leaves a way on", async () => {
  const page = await openPhone(390, 664, "!document.getElementById('create-first').hidden", "/play/");
  try {
    assert.match(await page.text("loading"), /no puzzle here yet/);
    await assertFits(page, "no puzzle");
    await page.tap("#create-first");
    await page.until(READY, "the Create page");
  } finally {
    await page.close();
  }
});
