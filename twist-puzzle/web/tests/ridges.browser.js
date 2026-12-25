// Saw-blade tiles in a real browser. Run by tests/test_viewer.py, which checks the pictures saved here.
import assert from "node:assert/strict";
import { writeFileSync } from "node:fs";
import { join } from "node:path";
import { after, before, test } from "node:test";
import { openChrome, pause } from "./chrome.js";

const { ADDRESS, OUT } = process.env;
let page;
before(async () => { page = await openChrome(ADDRESS, 1500, 1000); });
after(async () => { await page?.close(); });

const text = (id) => page.run(`document.getElementById("${id}").textContent`);
const pick = async (seed) => {
  const showing = await page.run(`document.querySelector('[data-seed="${seed}"]').getAttribute("aria-pressed") === "true"`);
  await page.run("window.old = viewer.model; 0");
  await page.click(`[data-seed="${seed}"]`);
  if (!showing) await page.until("viewer.model !== window.old && !viewer.glide", `no. ${seed} to be shown`);
};
const turned = (degrees) => page.until(`Math.abs(viewer.twist - ${degrees}) < 1e-9 && !viewer.glide`, `${degrees} degrees`);
// How many degrees above the table the camera is, looking straight up the page.
const height = () => page.run("(({ x, y, z }) => (Math.abs(x) < 1e-6 && y <= 1e-6 ? Math.round(Math.atan2(z, -y) * 1800 / Math.PI) / 10 : null))(viewer.camera.position)");

async function keep(name) {
  await pause(150);
  await page.picture(join(OUT, `${name}.png`));
  writeFileSync(join(OUT, `${name}.json`), await page.run(`JSON.stringify((({ rows, cols, tile, plate }, high) =>
    [[-1, 1], [1, 1], [1, -1], [-1, -1]].map(([x, y]) => viewer.toScreen(x * cols * tile / 2, y * rows * tile / 2, plate + high / 2)))(viewer.puzzle, viewer.model.userData.ridges.height))`));
}

test("both views are shown from a seat at the table", async () => {
  assert.equal(await height(), 90, "flat tiles are seen from straight above");
  assert.equal(await page.run("document.getElementById('seat').hidden"), true, "and need no viewing angle");
  for (const [seed, name] of [[8, "plain"], [9, "busy"], [10, "plain-3x5"]]) {
    await pick(seed);
    assert.equal(await height(), 45, "it goes to the seat by itself");
    for (const [button, degrees] of [["b", 90], ["a", 0]]) {
      await page.drag(400, 400, 120, 60);
      await page.click(`#show-${button}`);
      await turned(degrees);
      assert.equal(await height(), 45);
      await keep(`${name}-${degrees}`);
    }
  }
});

test("the viewing angle can be set, and says how clean both pictures look", async () => {
  await pick(8);
  const at = () => page.run("(({ down, aside }) => [down, aside].map((n) => Math.round(n * 10) / 10))(viewer.seat())");
  const says = (words) => page.until(`${words}.test(["seat-strays", "seat-note"].map((id) => document.getElementById(id).textContent).join(". "))`, `the note to say ${words}`);
  const shows = () => page.run("[...document.querySelectorAll('#seat input')].map((one) => Number(one.value))");
  assert.equal(await page.run("document.getElementById('seat').hidden"), false);
  await says(/2% in A, 1% in B. Both pictures look clean/);
  await page.type("seat-down", 60);
  assert.deepEqual(await at(), [60, 0]);
  await says(/1% in A, 3\d% in B. Too much of A shows in B/);
  await page.type("seat-aside", 30);
  assert.deepEqual(await at(), [60, 30]);
  await says(/mixed with the other/);
  await page.type("seat-down", 20);
  await page.type("seat-aside", 0);
  await says(/Too much of B shows in A/);
  await page.type("seat-aside", -30);
  await page.type("seat-down", 90);
  assert.equal((await at())[0], 90);
  await page.type("seat-down", 40);
  assert.deepEqual(await at(), [40, -30], "looking straight down doesn't forget the side");
  await page.until("document.getElementById('seat-aside-is').textContent === '30° left'", "the side to be shown again");

  await page.type("seat-aside", 0);
  await page.drag(400, 400, 60, 30);
  await page.until("viewer.seat().aside < -1", "the puzzle to turn");
  await pause(150);
  assert.deepEqual(await shows(), (await at()).map(Math.round), "the sliders follow when the puzzle is dragged");
  await page.click("#side");
  await page.until("!viewer.glide && document.getElementById('seat-note').textContent === 'You are looking at the back.'");
  await page.click("#seat-best");
  await page.until("!viewer.glide");
  assert.deepEqual(await at(), [45, 0]);
  await says(/Both pictures look clean/);
});

test("the best angle really is the cleanest, for other ridges too", async () => {
  const worst = (down, aside = 0) => page.run(`(({ a, b }) => Math.max(a, b))(viewer.seats.strays([{ down: ${down}, aside: ${aside} }])[0])`);
  const check = async () => {
    const { down, downs, asides } = await page.run("viewer.best");
    for (let other = 15; other <= 90; other += 5) assert.ok(await worst(down) <= await worst(other) + 0.015, `${down} against ${other}`);
    for (const good of [downs[0], down, downs[1]]) assert.ok(await worst(good) <= 0.051, `${good} is good`);
    for (const bad of [downs[0] - 5, downs[1] + 5]) assert.ok(await worst(bad) > 0.05, `${bad} is not`);
    for (const side of asides) assert.ok(await worst(down, side) <= 0.051 && await worst(down, side * 2) > 0.05, `${side} to the side`);
    return down;
  };
  assert.equal(await check(), 45);
  await page.run("window.old = viewer.model; 0");
  await page.type("puzzle-ridge_height", 1.3);
  await page.until("viewer.model !== window.old && !viewer.glide", "lower ridges");
  const lower = await check();
  assert.ok(lower < 45, `lower ridges need a lower seat, not ${lower}`);
  assert.equal(await height(), lower, "and the view goes there");
  await page.run("window.old = viewer.model; 0");
  await page.type("puzzle-ridge_height", 1.5);
  await page.type("puzzle-ridge_lean", 0);
  await page.until("viewer.model !== window.old && !viewer.glide", "upright walls");
  await page.until("document.getElementById('seat-note').textContent === 'No angle is clean for both.'");
  await page.run("window.old = viewer.model; 0");
  await page.type("puzzle-ridge_lean", 8);
  await page.until("viewer.model !== window.old && !viewer.glide", "the usual ridges");
});

test("the whole sheet stays in view through the twist", async () => {
  await pick(8);
  assert.equal(await page.run("viewer.puzzle.cols"), 4);
  await page.click("#show-a");
  await turned(0);
  for (const [width, tall] of [[1500, 1000], [700, 1100]]) {
    await page.size(width, tall);
    await pause(400);
    assert.equal(await page.run("document.getElementById('seat').open"), width > 1250, "the angle panel folds where it would cover the puzzle");
    await page.type("twist", 45);
    const out = await page.run(`(() => { const reach = 200 * Math.SQRT2 / 2, box = document.getElementById("view").getBoundingClientRect();
      return [-1, 1].flatMap((x) => [-1, 1].map((y) => viewer.toScreen(x * reach, y * reach, 12)))
        .some(([x, y]) => x < box.left || x > box.right || y < box.top || y > box.bottom); })()`);
    assert.equal(out, false, `at ${width} x ${tall}`);
  }
  await page.size(1500, 1000);
});

test("the size counts the ridges, and there is no paper proof", async () => {
  await page.until("document.getElementById('sizes').textContent.includes('24.3 mm thick with its ridges')");
  await page.click("#proof");
  await page.until("document.getElementById('proof-note').textContent.includes('no paper proof of saw-blade tiles')");
});

test("the layers spread apart, with the ridges on the top one", async () => {
  await page.type("spread", 60);
  await page.until("viewer.model.getObjectByName('tile_0_0_layer_3') && viewer.model.getObjectByName('tile_0_0_steep_face')", "the layers");
  await page.type("spread", 0);
  await page.until("viewer.model.getObjectByName('tile_0_0_body')", "the whole tiles");
});

test("going back to flat tiles goes back to the view from above", async () => {
  await page.click("#show-a");
  await turned(0);
  await pick(7);
  assert.equal(await height(), 90);
  assert.ok(!(await text("sizes")).includes("ridges"));
  assert.equal(await page.run("document.getElementById('seat').hidden"), true);
});

test("nothing went wrong in the background", async () => {
  assert.deepEqual(page.errors.filter((line) => !line.includes("GPU stall")), []);
});
