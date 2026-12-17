// Two-ink tiles and the blue lamp in a real browser. Run by tests/test_viewer.py, which checks the pictures saved here.
import assert from "node:assert/strict";
import { writeFileSync } from "node:fs";
import { join } from "node:path";
import { after, before, test } from "node:test";
import { openChrome, pause } from "./chrome.js";

const { ADDRESS, OUT } = process.env;
let page;
before(async () => { page = await openChrome(ADDRESS); });
after(async () => { await page?.close(); });

const pick = async (seed) => {
  await page.run("window.old = viewer.model; 0");
  await page.click(`[data-seed="${seed}"]`);
  await page.until("viewer.model !== window.old && !viewer.glide", `no. ${seed} to be shown`);
};
const turned = (degrees) => page.until(`Math.abs(viewer.twist - ${degrees}) < 1e-9 && !viewer.glide`, `${degrees} degrees`);
const lit = (on) => page.until(`viewer.lamp.value === ${+on} && document.getElementById("lamp").checked === ${on}`, `the lamp to be ${on ? "on" : "off"}`);
const offered = () => page.run("!document.getElementById('lamp-box').hidden");
const room = () => page.run("viewer.scene.background.getHexString()");

async function keep(name, degrees) {
  await pause(150);
  await page.picture(join(OUT, `${name}-${degrees}.png`));
  writeFileSync(join(OUT, `${name}-${degrees}.json`), await page.run(`JSON.stringify((({ rows, cols, tile, plate }) =>
    ({ rows, cols, from: viewer.toScreen(-cols * tile / 2, rows * tile / 2, plate), to: viewer.toScreen(cols * tile / 2, -rows * tile / 2, plate) }))(viewer.puzzle))`));
}

test("A is shown in daylight and B under the lamp", async () => {
  await pick(8);
  assert.equal(await offered(), true);
  await lit(false);
  const day = await room();
  await keep("daylight", 0);
  await page.click("#show-b");
  await turned(90);
  await lit(true);
  assert.notEqual(await room(), day, "the room goes dark");
  await keep("lamp", 90);
  await page.click("#show-a");
  await lit(false);
  await turned(0);
  assert.equal(await room(), day);
});

test("the lamp can be switched by hand at any angle", async () => {
  await page.click("#lamp");
  await lit(true);
  await keep("lamp", 0);
  await page.click("#lamp");
  await page.type("twist", 90);
  await turned(90);
  await lit(false); // turning by hand leaves the lamp alone
  await keep("daylight", 90);
});

test("playing switches the lamp on for B and off again", async () => {
  await page.type("twist", 60);
  await page.click("#play");
  await lit(true);
  assert.equal(await page.run("viewer.twist"), 90);
  await page.until("viewer.twist < 80");
  await lit(false);
  await page.click("#play");
});

test("pictures in ordinary inks have no lamp", async () => {
  await page.click("#show-b");
  await turned(90);
  await lit(true);
  const dark = await room();
  await pick(7);
  assert.equal(await offered(), false);
  await lit(false);
  assert.notEqual(await room(), dark);
  await pick(8); // still showing B, so the lamp comes back on
  await lit(true);
  assert.deepEqual(page.errors, []);
});
