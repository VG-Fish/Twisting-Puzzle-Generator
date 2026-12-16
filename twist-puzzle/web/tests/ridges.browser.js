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
  await page.run("window.old = viewer.model; 0");
  await page.click(`[data-seed="${seed}"]`);
  await page.until("viewer.model !== window.old && !viewer.glide", `no. ${seed} to be shown`);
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

test("the whole sheet stays in view through the twist", async () => {
  await pick(8);
  assert.equal(await page.run("viewer.puzzle.cols"), 4);
  await page.click("#show-a");
  await turned(0);
  for (const [width, tall] of [[1500, 1000], [700, 1100]]) {
    await page.size(width, tall);
    await pause(400);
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
});

test("nothing went wrong in the background", async () => {
  assert.deepEqual(page.errors.filter((line) => !line.includes("GPU stall")), []);
});
