// The whole app on phone screens, by touch, in a browser that drops cookies like the ones Hugging Face's frame meets on iPhones.
import assert from "node:assert/strict";
import { mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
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

test("the front page opens on Summer in 3D, turns once to Winter, and can be looked around by touch", async () => {
  const page = await openPhone(390, 480);
  const picture = async () => {
    const clip = await page.run(`(() => { const stage = document.querySelector("#hero .preview-stage"); stage.scrollIntoView({ block: "center", behavior: "instant" });
      const r = stage.getBoundingClientRect(); return { x: r.x + scrollX, y: r.y + scrollY, width: r.width, height: r.height, scale: 1 }; })()`);
    await pause(200);
    return (await page.send("Page.captureScreenshot", { format: "png", clip })).data;
  };
  try {
    await page.send("Page.addScriptToEvaluateOnNewDocument", { source: `window.turns = []; const look = () => {
      if (document.getElementById("hero")?.checkVisibility()) window.turns.push(Number(document.getElementById("hero-angle").value));
      requestAnimationFrame(look); }; look();` });
    await page.send("Page.reload");
    await page.until("window.turns?.at(-1) === 90", "Winter", 120); // a server that has just started builds the model first
    assert.equal(await page.run("window.turns[0]"), 0);
    await assertFits(page, "front page with the puzzle");
    const best = await picture(), [x, y] = await page.middle("#hero-puzzle"), top = await page.run("scrollY");
    assert.ok(top > 60, "there is room to scroll back up");
    await page.swipe([x, y], [x, y + 60]);
    assert.ok(await page.run("scrollY") < top, "a finger moving down scrolls the page");
    assert.ok(await picture() === best, "and leaves the puzzle as it was");
    await page.swipe([x + 60, y], [x - 60, y]);
    assert.ok(await picture() !== best, "a sideways swipe looks around the puzzle");
    assert.equal(await page.run("window.turns.at(-1)"), 90, "without turning its squares");
    await page.tap("#winter");
    await pause(1000);
    assert.ok(await picture() === best, "the name of a picture goes back to its best view");
    await page.tap("#summer");
    await page.until("window.turns.at(-1) === 0", "Summer");
    assert.deepEqual(page.errors, []);
  } finally { await page.close(); }
});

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
  const page = await openPhone(390, 664, "document.getElementById('create-first')?.hidden === false", "/play/");
  try {
    assert.match(await page.text("loading"), /no puzzle here yet/);
    await assertFits(page, "no puzzle");
    await page.tap("#create-first");
    await page.until(READY, "the Create page");
  } finally {
    await page.close();
  }
});

// How much of the model's picture is covered, and how many clearly different colours it has.
const seen = (page) => page.run(`new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(() => {
  const from = document.getElementById("plate-view"), small = Object.assign(document.createElement("canvas"), { width: 100, height: 100 }), ctx = small.getContext("2d");
  document.getElementById("plate-home").click(); // draws on the next frame, and the picture can be copied in that same frame
  requestAnimationFrame(() => {
    ctx.drawImage(from, 0, 0, 100, 100);
    const data = ctx.getImageData(0, 0, 100, 100).data, colours = new Set();
    let covered = 0;
    for (let i = 0; i < data.length; i += 4) if (data[i + 3] > 200) { covered += 1; colours.add([data[i] >> 6, data[i + 1] >> 6, data[i + 2] >> 6].join()); }
    done({ covered: covered / 1e4, colours: colours.size });
  });
})))`);

test("small color specks can be smoothed away, and the preview shows it at once", async () => {
  const page = await openPhone(390, 664), shown = "document.querySelectorAll('#comparison-views figure figure:last-child img')[0]?.src";
  try {
    await page.tap("#example");
    await page.until("!document.getElementById('make').disabled", "both pictures");
    await page.tap("#make");
    await page.until("!document.getElementById('preview').hidden", "the puzzle", 60);
    await page.tap("#print-link");
    await page.tap("#printer-options button", 1);
    await page.tap("label:has(#smooth)");
    assert.ok(await page.run("document.getElementById('comparison').hidden"), "nothing to compare yet");
    await page.tap("label:has(#smooth)");
    await page.tap("label:has(#sample)");
    await page.tap("#print-preview");
    await page.until(`!document.getElementById("print-preview").disabled && ${shown}`, "the print preview", 60);
    const rough = await page.run(shown);
    await pause(1000); // the page glides to the preview
    await page.tap("label:has(#smooth)");
    await page.until(`!document.getElementById("print-preview").disabled && ${shown} !== ${JSON.stringify(rough)}`, "a smoother preview", 60);
    assert.ok(await page.run("document.getElementById('smooth').checked"));
    await pause(1000);
    await assertFits(page, "print preview");
    if (process.env.PICTURES) await page.picture(join(process.env.PICTURES, "390-smooth.png"));
    await page.tap("label:has(#smooth)");
    await page.until(`!document.getElementById("print-preview").disabled && ${shown} === ${JSON.stringify(rough)}`, "the first preview again", 60);
    assert.deepEqual(page.errors, []);
  } finally { await page.close(); }
});

for (const [width, height] of [[320, 568], [390, 664], [844, 390], [768, 1024]]) {
  test(`look at the models before and after downloading them at ${width} x ${height}`, async () => {
    const page = await openPhone(width, height), folder = mkdtempSync(join(tmpdir(), "twist-models-"));
    const picture = (name) => process.env.PICTURES && page.picture(join(process.env.PICTURES, `${width}-${name}.png`));
    const opened = (what) => page.until("document.getElementById('model-window').open && document.getElementById('plate-size').textContent", what, 400); // GitHub's machines are slow
    try {
      await page.send("Browser.setDownloadBehavior", { behavior: "allow", downloadPath: folder });
      await page.tap("#example");
      await page.until("!document.getElementById('make').disabled", "both pictures");
      await page.tap("#make");
      await page.until("!document.getElementById('angle').disabled && !document.getElementById('preview').hidden", "the preview", 60);
      await page.tap("#print-link");
      await page.tap("#see-multi");
      assert.match(await page.text("print-status"), /Choose a printer/);
      await page.tap("#printer-options button", 1);
      for (const color of ["#101010", "#f4f4f4", "#a8442b"]) {
        await page.type("hex", color);
        await page.click("#add-hex");
      }
      await page.type("capacity", 3);
      await page.click("#confirmed");
      await assertFits(page, "print with downloads");
      await page.middle("#see-glb");
      await picture("downloads");

      await page.tap("#see-multi");
      await opened("the square tiles");
      await assertFits(page, "the model window");
      await picture("tiles");
      const tiles = await seen(page);
      assert.ok(tiles.covered > .1 && tiles.colours >= 3, `the tiles show in their colours: ${JSON.stringify(tiles)}`);
      assert.match(await page.text("plate-size"), /^\d+ × \d+ × \d+(\.\d)? mm$/);
      const plates = await page.run("[...document.getElementById('plate').options].map((one) => one.textContent)");
      assert.equal(plates[0], "Tiles, plate 1");
      assert.equal(plates.at(-1), "Pins");
      const size = await page.text("plate-size");
      await page.run(`(() => { const box = document.getElementById("plate"); box.value = "Pins"; box.dispatchEvent(new Event("change")); })()`);
      await page.until(`document.getElementById('plate-size').textContent && document.getElementById('plate-size').textContent !== ${JSON.stringify(size)}`, "the pins");
      await picture("pins");
      const middle = await page.middle(".model-stage"), top = await page.run("scrollY");
      await page.swipe(middle, [middle[0] + 60, middle[1] - 80]);
      assert.equal(await page.run("scrollY"), top, "turning the model doesn't scroll the page");

      const before = page.requests.length;
      await page.tap("#plate-download");
      const zip = join(folder, "twisting-squares-multicolor.zip");
      for (let n = 0; n < 100 && !readdirSync(folder).includes("twisting-squares-multicolor.zip"); n += 1) await pause(100);
      assert.equal(readFileSync(zip).subarray(0, 2).toString(), "PK");
      assert.equal(page.requests.slice(before).filter((one) => one.startsWith("http")).length, 0, "it isn't built a second time");
      await page.tap("#model-window form button");
      assert.equal(await page.run("document.getElementById('model-window').open"), false);

      const quiet = page.requests.length;
      await page.file("open-model", zip);
      await opened("the downloaded ZIP");
      assert.equal(await page.text("model-title"), "twisting-squares-multicolor.zip");
      assert.equal(await page.run("document.getElementById('plate').options.length"), plates.length);
      assert.ok((await seen(page)).covered > .1);
      assert.equal(await page.run("document.getElementById('plate-download').hidden"), true, "a file that is already downloaded isn't offered again");
      assert.equal(page.requests.slice(quiet).filter((one) => one.startsWith("http")).length, 0, "the file stays on the device");
      await page.tap("#model-window form button");

      const junk = join(folder, "holiday.txt");
      writeFileSync(junk, "not a model");
      await page.file("open-model", junk);
      await page.until("/isn't a model from this page/.test(document.getElementById('print-status').textContent)", "an explanation");
      assert.equal(await page.run("document.getElementById('model-window').open"), false);

      if (width === 390) {
        await page.tap("#create-link");
        const project = await page.run("document.getElementById('project-download').href"), beforeOpen = page.requests.length;
        await page.file("open", zip);
        await page.until("document.getElementById('model-window').open || document.getElementById('status').classList.contains('wrong')", "the result of opening the ZIP from Create");
        assert.equal(await page.run("document.getElementById('model-window').open"), true, await page.text("status"));
        await opened("the ZIP opened from Create");
        assert.deepEqual(await page.run("[...document.getElementById('plate').options].map((one) => one.textContent)"), plates);
        assert.equal(page.requests.slice(beforeOpen).some((url) => url.includes("/api/release/open")), false);
        assert.equal(await page.run("document.getElementById('project-download').href"), project);
        await page.tap("#model-window form button");
        await page.tap("#print-link");

        await page.tap("#see-glb");
        await opened("the 3D model");
        assert.equal(await page.run("document.getElementById('plate').closest('label').hidden"), true);
        await picture("glb");
        const glb = await seen(page);
        assert.ok(glb.covered > .1 && glb.colours > 6, `the GLB shows its pictures: ${JSON.stringify(glb)}`);
        await page.tap("#model-window form button");
        await page.tap("#see-fit");
        await opened("the hinged fit test");
        await picture("fit");
        assert.ok((await seen(page)).covered > .1);
      }
      assert.deepEqual(page.errors, []);
    } finally {
      await page.close();
      rmSync(folder, { recursive: true, force: true });
    }
  });
}
