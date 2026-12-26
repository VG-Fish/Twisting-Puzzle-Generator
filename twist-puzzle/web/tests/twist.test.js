import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { pose, sizes } from "../src/twist.js";

const cases = JSON.parse(readFileSync(new URL("./poses.json", import.meta.url), "utf8"));

for (const { rows, cols, tile, angles } of cases) {
  test(`every tile of ${rows} x ${cols} is where core/twist.py puts it`, () => {
    let checked = 0;
    for (const [degrees, tiles] of Object.entries(angles)) {
      for (const [name, want] of Object.entries(tiles)) {
        const [, row, col] = name.split("_").map(Number);
        pose(row, col, Number(degrees), { rows, cols, tile }).forEach((value, n) =>
          assert.ok(Math.abs(value - want[n]) < 1e-9, `${name} at ${degrees}`));
        checked += 1;
      }
    }
    assert.equal(checked, 4 * rows * cols);
  });
}

test("sizes match the ones in the spec", () => {
  const found = sizes({ rows: 4, cols: 4, tile: 50, lug_radius: 5, plate: 3, layer: 3 });
  assert.deepEqual(found.closed, [200, 200]);
  assert.equal(Math.round(found.open[0]), 293);
  assert.equal(found.thick, 15);
  assert.equal(found.pins, 24);
});
