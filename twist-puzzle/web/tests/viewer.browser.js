// Uses the viewer the way a person would. Run by tests/test_viewer.py, which starts the server
// on a made-up project and compares the pictures saved here with core/twist.py.
import assert from "node:assert/strict";
import { readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { after, before, test } from "node:test";
import { openChrome, pause } from "./chrome.js";

const { ADDRESS, OUT, PROJECT } = process.env;
let page;
before(async () => { page = await openChrome(ADDRESS, 1500, 1000); });
after(async () => { await page?.close(); });

const text = (id) => page.run(`document.getElementById("${id}").textContent`);
const wrong = (id) => text(`${id}-wrong`);
const grid = (rows, cols) => page.until(
  `viewer.puzzle.rows === ${rows} && viewer.puzzle.cols === ${cols} && viewer.tiles.length === ${rows * cols}`, `a ${rows} x ${cols} model`);
const pick = async (seed) => {
  await page.click(`[data-seed="${seed}"]`);
  await page.until(`document.querySelector('[data-seed="${seed}"]').getAttribute("aria-pressed") === "true"`);
  await pause(700);
};
const turned = (degrees) => page.until(
  `Math.abs(viewer.twist - ${degrees}) < 1e-9 && !viewer.glide && document.getElementById("angle").textContent === "${degrees}°"`, `${degrees} degrees`);
const facing = () => page.until("viewer.camera.position.x ** 2 + viewer.camera.position.y ** 2 < 1e-6 && viewer.camera.position.z > 0 && !viewer.glide", "straight on");

// Save what is on screen, and where the four corners of the picture are on it.
async function keep(name) {
  await pause(150);
  await page.picture(join(OUT, `${name}.png`));
  writeFileSync(join(OUT, `${name}.json`), await page.run(`JSON.stringify((({ rows, cols, tile, plate }) =>
    ({ rows, cols, from: viewer.toScreen(-cols * tile / 2, rows * tile / 2, plate), to: viewer.toScreen(cols * tile / 2, -rows * tile / 2, plate) }))(viewer.puzzle))`));
}

test("both closed positions, for the test picture and a candidate", async () => {
  await grid(4, 4);
  for (const [seed, name] of [["test", "numbers"], [6, "lid"], [7, "candidate"]]) {
    await pick(seed);
    for (const [button, degrees] of [["b", 90], ["a", 0]]) {
      await page.click(`#show-${button}`);
      await turned(degrees);
      await facing();
      await keep(`${name}-4x4-${degrees}`);
    }
  }
});

test("changing the grid rebuilds the model and falls back to the test picture", async () => {
  await page.type("puzzle-rows", 3);
  await page.type("puzzle-cols", 5);
  await grid(3, 5);
  await page.until("document.getElementById('picture-note').textContent.includes('different grid')");
  for (const [button, degrees] of [["b", 90], ["a", 0]]) {
    await page.click(`#show-${button}`);
    await turned(degrees);
    await facing();
    await keep(`numbers-3x5-${degrees}`);
  }
  await page.type("puzzle-rows", 4);
  await page.type("puzzle-cols", 4);
  await grid(4, 4);
  await page.until("document.getElementById('picture-note').textContent === ''", "the candidate to come back");
});

test("a bad setting is explained beside it, blocks saving and keeps the last good model", async () => {
  await page.type("puzzle-tile", 12);
  await page.until("document.getElementById('puzzle-tile-wrong').textContent.includes('too small')");
  assert.equal(await page.run("viewer.puzzle.tile"), 50);
  assert.equal(await page.run("document.getElementById('save').disabled"), true);
  assert.match(await text("notice"), /last settings that worked/);
  for (const [typed, said] of [["", "Enter a number."], ["2.5", "Enter a whole number."], ["1", "Use at least 2 rows"], ["999999", "up to 400 tiles"]]) {
    await page.type("puzzle-rows", typed);
    await page.until(`document.getElementById('puzzle-rows-wrong').textContent.includes(${JSON.stringify(said)})`, said);
  }
  await page.type("puzzle-rows", 4);
  await page.type("puzzle-tile", 50);
  await page.until("document.getElementById('notice').textContent === '' && document.getElementById('saved').textContent === 'All settings are saved.'");
  assert.equal(await wrong("puzzle-tile"), "");
});

test("a problem in a closed section opens it", async () => {
  await page.run("document.querySelector('#settings details').open = false");
  await page.type("puzzle-head", 5.5);
  await page.until("document.querySelector('#settings details').open && document.getElementById('puzzle-head-wrong').textContent.includes('1 mm wider')");
  await page.click("#undo");
  await page.until("document.getElementById('puzzle-head-wrong').textContent === '' && document.getElementById('puzzle-head').value === '7'");
});

test("fast typing ends on the last value, not an earlier one", async () => {
  for (let size = 21; size <= 80; size += 1) {
    await page.type("puzzle-tile", size);
    if (size % 7 === 0) await pause(200);
  }
  await page.until("viewer.puzzle.tile === 80");
  await pause(1200);
  assert.equal(await page.run("viewer.puzzle.tile"), 80);
  assert.match(await text("sizes"), /^320 × 320 mm closed/);
});

test("a slow answer to an old change never replaces a newer one", async () => {
  await page.run(`window.quickFetch = window.fetch; let held = false;
    window.fetch = async (...asked) => {
      const answer = await quickFetch(...asked);
      if (asked[0] === "/api/model" && !held) { held = true; window.holding = true; await new Promise((done) => setTimeout(done, 1500)); window.holding = false; }
      return answer;
    }; 0`);
  await page.type("puzzle-tile", 33);
  await page.until("window.holding", "the old answer to be held up");
  await page.type("puzzle-tile", 80.5);
  await page.until("viewer.puzzle.tile === 80.5");
  await page.until("window.holding === false", "the old answer to arrive");
  await pause(500);
  assert.equal(await page.run("viewer.puzzle.tile"), 80.5);
  await page.run("window.fetch = window.quickFetch; 0");
  await page.type("puzzle-tile", 80);
  await page.until("viewer.puzzle.tile === 80");
});

test("settings are saved, and a change made outside the app is not overwritten", async () => {
  const file = join(PROJECT, "config.json");
  await page.click("#save");
  await page.until("document.getElementById('saved').textContent === 'All settings are saved.'");
  assert.equal(JSON.parse(readFileSync(file, "utf8")).puzzle.tile, 80);
  const byHand = JSON.parse(readFileSync(file, "utf8"));
  byHand.puzzle.tile = 65;
  writeFileSync(file, JSON.stringify(byHand));
  await page.type("puzzle-tile", 70);
  await page.until("!document.getElementById('save').disabled");
  await page.click("#save");
  await page.until("document.getElementById('saved').textContent.includes('outside the app')");
  assert.equal(JSON.parse(readFileSync(file, "utf8")).puzzle.tile, 65);
  byHand.puzzle.tile = 80;
  writeFileSync(file, JSON.stringify(byHand, null, 2));
  await page.click("#undo");
  await page.until("viewer.puzzle.tile === 80");
});

test("a prompt with awkward characters goes there and back unchanged", async () => {
  const prompt = "a “fox” <b>&amp;</b> 🦊 \\ ' \" ${x}\n日本語";
  await page.type("picture-prompt_a", prompt);
  await page.until("document.getElementById('picture-note').textContent.includes('outdated')", "the candidate to be marked outdated");
  await page.type("preset-name", "Fox test");
  await page.click("#preset-save");
  await page.until("document.getElementById('preset-note').textContent.includes('Saved the preset')");
  await page.type("preset", "default");
  await page.until("document.getElementById('picture-prompt_a').value.includes('diver')");
  await page.type("preset", "saved:Fox test");
  await page.until("document.getElementById('picture-prompt_a').value.includes('fox')");
  assert.equal(await page.run("document.getElementById('picture-prompt_a').value"), prompt);
  await page.type("preset", "default");
  await page.until("viewer.puzzle.tile === 50");
});

test("play runs back and forth until it is stopped", async () => {
  await page.click("#play");
  const seen = [];
  for (let n = 0; n < 40; n += 1) {
    seen.push(await page.run("viewer.twist"));
    await pause(120);
  }
  assert.ok(Math.max(...seen) > 85 && seen.at(-1) < 85, `went ${seen.map(Math.round)}`);
  assert.ok(seen.every((angle) => angle >= 0 && angle <= 90));
  await page.click("#play");
  const rest = await page.run("viewer.twist");
  await pause(300);
  assert.equal(await page.run("viewer.twist"), rest);
});

test("pins hide, layers spread apart, and the back can be reached by dragging", async () => {
  const pins = () => page.run("(() => { let n = 0; viewer.model.traverse((node) => { if (/^pin_/.test(node.name) && node.visible) n += 1; }); return n; })()");
  assert.equal(await pins(), 24);
  await page.click("#pins");
  assert.equal(await pins(), 0);
  await page.click("#pins");
  assert.equal(await pins(), 24);

  await page.type("spread", 60);
  await page.until("viewer.model.getObjectByName('tile_0_0_layer_3')", "the layers");
  assert.ok(await page.run("viewer.model.getObjectByName('tile_0_0_layer_3').position.z < viewer.model.getObjectByName('tile_0_0_layer_0').position.z - 10"));
  await page.type("spread", 0);
  await page.until("viewer.model.getObjectByName('tile_0_0_body')", "the whole tiles");

  await page.click("#show-a");
  await turned(0);
  await facing();
  await page.drag(300, 450, 450, 0); // nearly half a turn
  await page.until("viewer.seenFromBehind()");
  assert.equal(await text("side"), "See the front");
});

test("nothing went wrong in the background, and nothing left this Mac", async () => {
  assert.deepEqual(page.errors.filter((line) => !line.includes("GPU stall")), []);
  const hosts = new Set(page.requests.filter((url) => !/^(blob|data):/.test(url)).map((url) => new URL(url).hostname));
  assert.deepEqual([...hosts], ["127.0.0.1"]);
});
