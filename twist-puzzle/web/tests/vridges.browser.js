// V-ridges in a real browser. Run by tests/test_viewer.py, which checks the pictures and angles saved here.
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
const height = () => page.run("(({ x, y, z }) => (Math.abs(x) < 1e-6 && y <= 1e-6 ? Math.round(Math.atan2(z, -y) * 1800 / Math.PI) / 10 : null))(viewer.camera.position)");

async function keep(name) {
  await pause(150);
  await page.picture(join(OUT, `${name}.png`));
  writeFileSync(join(OUT, `${name}.json`), await page.run(`JSON.stringify((({ rows, cols, tile, plate }, high) =>
    [[-1, 1], [1, 1], [1, -1], [-1, -1]].map(([x, y]) => viewer.toScreen(x * cols * tile / 2, y * rows * tile / 2, plate + high / 2)))(viewer.puzzle, viewer.model.userData.ridges.height))`));
}

test("both views are shown from a seat at the table", async () => {
  for (const [seed, name] of [[8, "plain"], [9, "busy"], [10, "plain-3x5"]]) {
    await pick(seed);
    assert.equal(await page.run("viewer.model.userData.ridges.shape"), "v");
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

test("the viewing angle says both look clean, and how far either way they stay so", async () => {
  await pick(8);
  await pause(150);
  assert.equal(await page.run("document.getElementById('seat').hidden"), false);
  assert.match(`${await text("seat-strays")}. ${await text("seat-note")}`, /under 1% in A, under 1% in B. Both pictures look clean/);
  const found = await page.run(`JSON.stringify({ best: viewer.best,
    at: Object.fromEntries([[45, 0], [30, 0], [55, 0], [45, 20], [60, 0], [70, 0]].map(([down, aside]) => [\`\${down},\${aside}\`, viewer.seats.strays([{ down, aside }])[0]])) })`);
  writeFileSync(join(OUT, "seats.json"), found);
});

test("the size counts the ridges, and there is no paper proof", async () => {
  await page.until("document.getElementById('sizes').textContent.includes('24.3 mm thick with its ridges')");
  await page.click("#proof");
  await page.until("document.getElementById('proof-note').textContent.includes('V-ridges')");
});

test("rounded tips for printing lower the ridges a little and let a little of the other picture show", async () => {
  await pick(8);
  await page.run("window.old = viewer.model; 0");
  await page.type("puzzle-ridge_tip", 0.8);
  await page.until("viewer.puzzle.ridge_tip === 0.8 && viewer.model !== window.old && !viewer.glide", "the rounded tips");
  assert.equal(await page.run("viewer.model.userData.ridges.top.toFixed(2)"), "8.44");
  await page.until("document.getElementById('sizes').textContent.includes('23.4 mm thick with its ridges')");
  await page.run("viewer.front(); 0");
  await page.until("!viewer.glide");
  await pause(150);
  assert.match(`${await text("seat-strays")}. ${await text("seat-note")}`, /^Wrong picture: [34]% in A, [34]% in B\. Both pictures look clean\.$/); // graphics cards round differently
  await page.run("window.old = viewer.model; 0");
  await page.type("puzzle-ridge_tip", 0);
  await page.until("viewer.puzzle.ridge_tip === 0 && viewer.model !== window.old && !viewer.glide", "sharp tips again");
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
  assert.equal(await page.run("document.getElementById('seat').hidden"), true);
});

test("nothing went wrong in the background", async () => {
  assert.deepEqual(page.errors.filter((line) => !line.includes("GPU stall")), []);
});
