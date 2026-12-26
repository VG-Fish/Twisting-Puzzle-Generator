import assert from "node:assert/strict";
import test from "node:test";
import { deflateRawSync } from "node:zlib";
import { models, solids } from "../src/model-file.js";

// A ZIP like the ones the server makes. Checksums are left out, as the reader doesn't look at them.
function zip(files, comment = "") {
  const parts = [], list = [];
  let at = 0;
  for (const [name, text, packed = true] of files) {
    const title = Buffer.from(name), raw = Buffer.from(text), data = packed ? deflateRawSync(raw) : raw, head = Buffer.alloc(30), entry = Buffer.alloc(46);
    head.writeUInt32LE(0x04034b50);
    head.writeUInt16LE(title.length, 26);
    head.writeUInt16LE(4, 28); // four extra bytes, which only this header has
    entry.writeUInt32LE(0x02014b50);
    entry.writeUInt16LE(packed ? 8 : 0, 10);
    entry.writeUInt32LE(data.length, 20);
    entry.writeUInt16LE(title.length, 28);
    entry.writeUInt32LE(at, 42);
    parts.push(head, title, Buffer.alloc(4), data);
    list.push(entry, title);
    at += 34 + title.length + data.length;
  }
  const end = Buffer.alloc(22), names = Buffer.concat(list);
  end.writeUInt32LE(0x06054b50);
  end.writeUInt32LE(names.length, 12);
  end.writeUInt32LE(at, 16);
  end.writeUInt16LE(comment.length, 20);
  return Buffer.concat([...parts, names, end, Buffer.from(comment)]);
}
const file = (bytes, name = "file") => new File([bytes], name);
const triangle = '<mesh><vertices><vertex x="0" y="0" z="0"/><vertex x="1e1" y="0" z="0"/><vertex z="-2.5" x="0" y="10"/></vertices><triangles><triangle v1="0" v2="1" v3="2"/></triangles></mesh>';
const plate = (inside, unit = "") => zip([["[Content_Types].xml", "<Types/>"], ["3D/3dmodel.model", `<?xml version="1.0"?><model ${unit}>${inside}</model>`]]);
const colours = '<basematerials id="1"><base name="Slot 1" displaycolor="#112233FF"/><base name="Slot 2" displaycolor="#AABBCCFF"/></basematerials>';

test("a plate in two colours keeps its corners, colours and places", async () => {
  const found = await solids(file(plate(`<resources>${colours}<object id="2" pid="1" pindex="0">${triangle}</object><object id="3" pid="1" pindex="1">${triangle}</object>
    <object id="4"><components><component objectid="2"/><component objectid="3" transform="1 0 0 0 1 0 0 0 1 5 6 7"/></components></object></resources>
    <build><item objectid="4" transform="1 0 0 0 1 0 0 0 1 100 0 0"/></build>`)));
  assert.deepEqual(found.map((one) => one.colour), ["#112233", "#AABBCC"]);
  assert.deepEqual([...found[0].corners], [0, 0, 0, 10, 0, 0, 0, 10, -2.5]);
  assert.deepEqual([...found[0].triangles], [0, 1, 2]);
  assert.deepEqual(found.map((one) => one.places.map((moves) => moves.map((move) => move.slice(9)))), [[[[100, 0, 0]]], [[[5, 6, 7], [100, 0, 0]]]]);
});

test("a shape used twice is kept once, and inches become millimetres", async () => {
  const [one, ...more] = await solids(file(plate(`<resources><object id="7">${triangle}</object></resources>
    <build><item objectid="7"/><item objectid="7" transform="1 0 0 0 1 0 0 0 1 2 0 0"/></build>`, 'unit="inch"')));
  assert.equal(more.length, 0);
  assert.equal(one.colour, undefined);
  assert.equal(one.corners[3], 254);
  assert.equal(one.places.length, 2);
  assert.equal(one.places[1][0][9], 50.8);
});

test("a big plate is read across the edges of its pieces", async () => {
  const count = 60000, vertices = Array.from({ length: count }, (_, n) => `<vertex x="${n / 8}" y="${n % 7}" z="${n % 5}"/>`).join("");
  const triangles = Array.from({ length: count - 2 }, (_, n) => `<triangle v1="${n}" v2="${n + 1}" v3="${n + 2}"/>`).join("");
  const [one] = await solids(file(plate(`<resources><object id="1"><mesh><vertices>${vertices}</vertices><triangles>${triangles}</triangles></mesh></object></resources><build><item objectid="1"/></build>`)));
  assert.equal(one.corners.length, count * 3);
  assert.equal(one.triangles.length, (count - 2) * 3);
  assert.ok(one.corners.every((value, i) => value === [Math.floor(i / 3) / 8, Math.floor(i / 3) % 7, Math.floor(i / 3) % 5][i % 3]));
});

test("a download lists its plates in order, tiles before pins", async () => {
  const inner = plate(`<resources><object id="1">${triangle}</object></resources><build><item objectid="1"/></build>`);
  const found = await models(file(zip([["pins.3mf", inner, false], ["tiles-10.3mf", inner], ["tiles-2.3mf", inner], ["print-notes.txt", "notes"]], "a comment")));
  assert.deepEqual(found.map((one) => one.name), ["tiles-2.3mf", "tiles-10.3mf", "pins.3mf"]);
  for (const one of found) assert.equal((await solids(await one.open())).length, 1);
  assert.deepEqual((await models(file(inner, "tiles-1.3mf"))).map((one) => one.name), ["tiles-1.3mf"]);
  assert.deepEqual((await models(file("glTF....", "puzzle.glb"))).map((one) => one.name), ["puzzle.glb"]);
});

test("other files are explained", async () => {
  const whole = plate(`<resources><object id="1">${triangle}</object></resources><build><item objectid="1"/></build>`);
  await assert.rejects(models(file("solid cube")), /isn't a model from this page/);
  await assert.rejects(models(file("")), /isn't a model from this page/);
  await assert.rejects(models(file(zip([["holiday.jpg", "x"]]))), /isn't a model from this page/);
  await assert.rejects(models(file(zip([["config.json", "{}"], ["a.png", "x"]]))), /Open it with Open project/);
  await assert.rejects(models(file(whole.subarray(0, whole.length - 40))), /damaged/);
  await assert.rejects(solids(file(plate("<resources/><build/>"))), /nothing to show/);
});

test("a stopped read ends early", async () => {
  await assert.rejects(solids(file(plate("<build/>")), AbortSignal.abort()), { name: "AbortError" });
});
