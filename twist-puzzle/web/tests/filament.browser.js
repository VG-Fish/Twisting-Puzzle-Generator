// Filament colours in a real browser. Run by tests/test_viewer_filament.py, which checks the pictures saved here.
import assert from "node:assert/strict";
import { writeFileSync } from "node:fs";
import { join } from "node:path";
import { after, before, test } from "node:test";
import { openChrome, pause } from "./chrome.js";

const { ADDRESS, OUT } = process.env;
let page;
before(async () => { page = await openChrome(ADDRESS); });
after(async () => { await page?.close(); });

const text = (id) => page.run(`document.getElementById(${JSON.stringify(id)}).textContent`);
const turned = (degrees) => page.until(`Math.abs(viewer.twist - ${degrees}) < 1e-9 && !viewer.glide`, `${degrees} degrees`);
async function change(id, value, wanted) {
  await page.run("window.old = viewer.model; 0");
  await page.type(id, value);
  await page.until(`viewer.model !== window.old && (${wanted})`, `a new model with ${wanted}`, 60);
}

async function keep(name, degrees) {
  await pause(150);
  await page.picture(join(OUT, `${name}-${degrees}.png`));
  writeFileSync(join(OUT, `${name}-${degrees}.json`), await page.run(`JSON.stringify((({ rows, cols, tile, plate }) =>
    ({ rows, cols, from: viewer.toScreen(-cols * tile / 2, rows * tile / 2, plate), to: viewer.toScreen(cols * tile / 2, -rows * tile / 2, plate) }))(viewer.puzzle))`));
}

test("full colour until filament colours are chosen", async () => {
  await page.until("document.querySelector('[data-seed=\"7\"]')?.getAttribute('aria-pressed') === 'true'");
  assert.match(await text("filament-note"), /At 0 the puzzle shows the picture as it is/);
  assert.equal(await page.run("document.getElementById('print').disabled"), true);
});

test("three colours show on the puzzle, before and after the twist", async () => {
  await change("filament-colours", 3, "viewer.model.userData.filament?.colours.length === 3");
  assert.equal(await page.run("document.querySelectorAll('#filament-note .swatch').length"), 3);
  assert.match(await text("filament-note"), /On average a spot is \d+\.\d away/);
  await keep("three", 0);
  await page.click("#show-b");
  await turned(90);
  await keep("three", 90);
  await page.click("#show-a");
  await turned(0);
});

test("the print files are made and can be fetched", async () => {
  assert.equal(await page.run("document.getElementById('print').disabled"), false);
  await page.click("#print");
  await page.until("document.getElementById('print-note').textContent.includes('One plate')", "the print files", 60);
  const found = await page.run("Promise.all([...document.querySelectorAll('#print-note a')].map((link) => fetch(link.href).then((got) => got.status)))");
  assert.deepEqual(found, [200, 200, 200]);
});

test("a wrong hex code is pointed out, and 0 brings back full colour", async () => {
  await page.type("filament-filaments", "#123 #zz");
  await page.until("document.getElementById('filament-filaments-wrong').textContent.includes(\"isn't a colour\")");
  await page.until("document.getElementById('notice').textContent === 'Showing the last settings that worked.'");
  await page.type("filament-filaments", "");
  await change("filament-colours", 0, "!viewer.model.userData.filament");
  assert.match(await text("filament-note"), /At 0/);
  assert.equal(await page.run("document.getElementById('print').disabled"), true);
  assert.deepEqual(page.errors, []);
});

test("a common filament can be added, and the best ones found for the picture", async () => {
  await page.until("document.getElementById('common-filament').options.length > 20", "the list of common filaments");
  await page.type("common-filament", "#000000");
  assert.equal(await page.run("document.getElementById('filament-filaments').value"), "#000000");
  assert.equal(await page.run("document.getElementById('common-filament').value"), "");
  assert.match(await text("best-note"), /^Added Black to your filaments\. Set the filament colours to 2 or more/);
  await page.type("common-filament", "#000000");
  assert.match(await text("best-note"), /^Black is already in your filaments/);

  await page.run("window.old = viewer.model; 0");
  await page.click("#best-filaments");
  await page.until("document.getElementById('best-note').textContent.startsWith('The best 4 for this picture: ')", "the best filaments", 30);
  const codes = await page.run("document.getElementById('filament-filaments').value.split(' ')");
  assert.equal(codes.length, 4);
  assert.equal(await page.run("document.getElementById('filament-colours').value"), "4");
  await page.until(`viewer.model !== window.old && JSON.stringify(viewer.model.userData.filament?.colours) === ${JSON.stringify(JSON.stringify(codes))}`,
    "the puzzle in those four filaments", 60);
  const swatches = await page.run("[...document.querySelectorAll('#filament-note .swatch')].map((one) => one.textContent)");
  assert.equal(swatches.length, 4);
  for (const one of swatches) assert.match(one, /^[A-Z][a-z ]+ \d+%$/); // common filaments go by their names
  assert.deepEqual(page.errors, []);
});

test("black and white is one click, and shows on the puzzle", async () => {
  await page.run("window.old = viewer.model; 0");
  await page.click("#black-white");
  assert.equal(await page.run("document.getElementById('filament-colours').value"), "2");
  assert.equal(await page.run("document.getElementById('filament-filaments').value"), "#000000 #ffffff");
  assert.match(await text("best-note"), /^The puzzle is now shown in black and white filament\./);
  await page.until("viewer.model !== window.old && JSON.stringify(viewer.model.userData.filament?.colours) === '[\"#000000\",\"#ffffff\"]'",
    "the puzzle in black and white", 60);
  const swatches = await page.run("[...document.querySelectorAll('#filament-note .swatch')].map((one) => one.textContent)");
  assert.deepEqual(swatches.map((one) => one.replace(/ \d+%$/, "")), ["Black", "White"]);
  assert.deepEqual(page.errors, []);
});

test("V-ridges show both pictures as they would print, and get print files", async () => {
  await page.run("window.old = viewer.model; 0");
  await page.click('[data-seed="8"]');
  await page.until("viewer.model !== window.old && viewer.model.userData.filament?.ridged === true", "no. 8 in black and white", 60);
  assert.deepEqual(await page.run("viewer.model.userData.filament.colours"), ["#000000", "#ffffff"]);
  const tops = await page.run("viewer.model.userData.filament.tops");
  assert.ok(tops > 0.01 && tops < 0.5, `share of the ridges' faces on shared tops: ${tops}`);
  assert.match(await text("filament-note"), /too thin for two colours side by side/);
  assert.doesNotMatch(await text("filament-note"), /aren't made yet/);
  assert.equal(await page.run("document.getElementById('print').disabled"), false);
  await page.click("#print");
  await page.until("[...document.querySelectorAll('#print-note a')].some((link) => link.href.includes('/api/print/filament-8-2/'))",
    "the V-ridge print files", 120);
  const found = await page.run("Promise.all([...document.querySelectorAll('#print-note a')].map((link) => fetch(link.href).then((got) => got.status)))");
  assert.deepEqual(found, [200, 200, 200]);
  const notes = await page.run("fetch([...document.querySelectorAll('#print-note a')].at(-1).href).then((got) => got.text())");
  assert.match(notes, /^V-RIDGED PUZZLE IN 2 FILAMENT COLOURS/);
  await page.click("#show-b");
  await turned(90);
  await page.click("#show-a");
  await turned(0);
  assert.deepEqual(page.errors, []);
});
