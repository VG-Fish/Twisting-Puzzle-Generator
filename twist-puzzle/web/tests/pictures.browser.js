// The owner's own pictures, batches, picking and the paper proof, used the way a person would.
// Run by tests/test_viewer.py on a made-up project with a stand-in for the real batch.
import assert from "node:assert/strict";
import { cpSync, existsSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { after, before, test } from "node:test";
import { openChrome, pause } from "./chrome.js";

const { ADDRESS, PROJECT, PICTURES } = process.env;
let page;
before(async () => { page = await openChrome(ADDRESS, 1500, 1000); });
after(async () => { await page?.close(); });

const text = (id) => page.run(`document.getElementById("${id}").textContent`);
const says = (id, words) => page.until(`document.getElementById("${id}").textContent.includes(${JSON.stringify(words)})`, `${id} to say "${words}"`);
const add = (view, name) => page.file(`picture-image_${view}`, join(PICTURES, name));
const pressed = (seed) => page.until(`document.querySelector('[data-seed="${seed}"]')?.getAttribute("aria-pressed") === "true"`, `${seed} to be shown`);
const order = () => page.run("JSON.stringify([...document.querySelectorAll('#candidates [data-seed]')].map((one) => one.dataset.seed))");
const slots = () => page.run("JSON.stringify([...document.querySelectorAll('.slot')].map((one) => Boolean(one.querySelector('img'))))");
const chosen = () => (existsSync(join(PROJECT, "chosen.json")) ? JSON.parse(readFileSync(join(PROJECT, "chosen.json"), "utf8")).candidate : null);

test("pictures come best first, and looking at one doesn't choose it", async () => {
  assert.equal(await order(), '["test","3","2","4","71","70"]'); // newest run first, then by score, with the unfinished one left out
  await pressed(3);
  await page.click('[data-seed="2"]');
  await pressed(2);
  await pause(400);
  assert.equal(chosen(), null);
  assert.equal(await text("choose"), "Use no. 2");
  await page.click("#choose");
  await says("choose", "Using no. 2");
  assert.equal(chosen(), 2);
  assert.ok(await page.run("document.getElementById('choose').disabled"));
  await page.click('[data-seed="3"]');
  await says("choose", "Use no. 3");
  assert.equal(chosen(), 2);
  assert.match(await page.run("document.querySelector('[data-seed=\"2\"]').textContent"), /In use/);
});

const run = (first) => `#candidates [data-run="${first}"]`;
const look = (first, what) => page.run(`document.querySelector('${run(first)}')${what}`);
const grid = (rows, cols) => page.until(`viewer.puzzle.rows === ${rows} && viewer.puzzle.cols === ${cols} && viewer.tiles.length === ${rows * cols}`, `a ${rows} x ${cols} model`);

test("past runs are listed with their date and characters, and open when clicked", async () => {
  const kind = "#candidates [data-kind=\"invented\"]"; // every run here invents both pictures, so they share one kind
  assert.match(await page.run(`document.querySelector('${kind} > summary').textContent`), /^Both pictures invented with Stable Diffusion2 runs, 6 pictures, /);
  assert.equal(await page.run(`document.querySelectorAll('${kind} > .run').length`), 2);
  assert.equal(await page.run(`document.querySelector('${kind}').open`), true);
  assert.match(await look(2, ".querySelector('summary').textContent"), /^Today, .*3 of 4 finished$/);
  assert.equal(await look(2, ".open"), true); // the newest
  assert.equal(await look(2, ".querySelector('.back')"), null, "nothing to go back to");
  const old = await look(70, ".querySelector('summary').textContent");
  assert.ok(!/Today|Yesterday/.test(old) && old.endsWith("2 pictures"), old);
  assert.equal(await look(70, ".open"), false);
  await page.click(`${run(70)} summary`);
  assert.equal(await look(70, ".open"), true);
  assert.match(await look(70, ".textContent"), /a fox in a red scarf.*Different from your settings now: rows, columns, character A, at 0°\./);
  await page.type("puzzle-tile", 51); // the list is rebuilt, and what was opened stays open
  await page.until("viewer.puzzle.tile === 51");
  assert.equal(await look(70, ".open"), true);
  await page.click("#undo");
  await page.until("viewer.puzzle.tile === 50");
});

test("an old picture is shown on the grid it was made for, and no setting changes", async () => {
  await grid(4, 4);
  await page.click('[data-seed="71"]');
  await pressed(71);
  await grid(3, 5);
  await says("picture-note", "shown on the 3 × 5 grid it was made for");
  assert.equal(await page.run("document.getElementById('puzzle-rows').value"), "4");
  assert.equal(await text("saved"), "All settings are saved.");
  assert.ok(await page.run("document.getElementById('choose').disabled"), "it doesn't fit the puzzle set here");
  assert.ok(await page.run("document.querySelector('#show-a img').src.endsWith('/71/a.png')"));
  await page.click("#proof");
  await says("proof-note", "Open paper-proof-71.pdf");
  // Changing the puzzle shows the change.
  await page.type("puzzle-cols", 6);
  await grid(4, 6);
  await says("picture-note", "different grid");
  await page.type("puzzle-cols", 4);
  await grid(4, 4);
});

test("going back to a run's settings can be undone", async () => {
  await page.click(`${run(70)} .back`);
  await grid(3, 5);
  assert.equal(await page.run("document.getElementById('picture-prompt_a').value"), "a fox in a red scarf");
  await says("choose", "Use no. 71");
  assert.equal(await page.run("document.getElementById('choose').disabled"), false);
  assert.equal(await look(70, ".querySelector('.back')"), null);
  assert.equal(await text("saved"), "You have changes that aren't saved.");
  assert.equal(JSON.parse(readFileSync(join(PROJECT, "config.json"), "utf8")).puzzle.rows, 4);
  await page.click("#undo");
  await grid(4, 4);
  await page.click('[data-seed="3"]');
  await pressed(3);
  await says("saved", "All settings are saved.");
});

test("two pictures go on the puzzle straight away, with a word on how well they fit", async () => {
  await add("a", "one.png");
  await says("fit-note", "from its description alone");
  assert.equal(await page.run("document.querySelector('[data-seed=mine]')"), null);
  await add("b", "two.jpg");
  await pressed("mine");
  await says("fit-note", "The large picture keeps about");
  await says("picture-note", "One of your pictures large and the other small, with no repainting.");
  await page.type("picture-own", "redraw");
  await says("fit-note", "They agree");
  await says("picture-note", "laid over each other");
  await page.type("picture-own", "keep");
  await says("fit-note", "Each view keeps about");
  await says("picture-note", "Your two pictures side by side, with no repainting.");
  await page.until("document.getElementById('notice').textContent === ''");
  assert.equal(await slots(), "[true,true]");
  assert.ok(await page.run("document.getElementById('choose').disabled"), "the mix isn't a finished picture");
  assert.equal(await text("saved"), "You have changes that aren't saved.");
});

test("a file that isn't a picture is explained, and the old picture stays", async () => {
  const before = await page.run("document.querySelector('.slot img').src");
  await add("a", "letter.txt");
  await says("picture-image_a-wrong", "isn't a picture");
  assert.equal(await page.run("document.querySelector('.slot img').src"), before);
  assert.equal(await page.run("document.getElementById('save').disabled"), false); // nothing about the settings is wrong
  await add("a", "two.jpg");
  await page.until(`document.querySelector('.slot img').src !== ${JSON.stringify(before)}`);
  assert.equal(await text("picture-image_a-wrong"), "");
});

test("a slow picture never replaces a newer one", async () => {
  await page.run(`window.quickFetch = window.fetch; let first = true;
    window.fetch = async (...asked) => {
      const answer = await quickFetch(...asked);
      if (asked[0] === "/api/inputs" && first) { first = false; window.holding = true; await new Promise((done) => setTimeout(done, 1200)); window.holding = false; }
      return answer;
    }; 0`);
  await add("a", "one.png");
  await page.until("window.holding");
  await add("a", "three.png");
  await page.until("window.holding === false");
  await pause(300);
  const kept = await page.run("document.querySelector('.slot img').src");
  await page.run("window.fetch = window.quickFetch; 0");
  await add("a", "three.png");
  await pause(500);
  assert.equal(await page.run("document.querySelector('.slot img').src"), kept);
});

test("dropping a file beside the slots doesn't replace the page", async () => {
  const stopped = await page.run(`["dragover", "drop"].every((kind) => !document.querySelector(".stage").dispatchEvent(new DragEvent(kind, { bubbles: true, cancelable: true, dataTransfer: new DataTransfer() })))`);
  assert.ok(stopped);
});

test("dropping a file on a slot adds it", async () => {
  const bytes = readFileSync(join(PICTURES, "one.png")).toString("base64");
  const before = await page.run("document.querySelectorAll('.slot img')[1].src");
  await page.run(`(() => { const data = new DataTransfer();
    data.items.add(new File([Uint8Array.from(atob("${bytes}"), (c) => c.charCodeAt(0))], "one.png", { type: "image/png" }));
    document.querySelectorAll(".picture")[1].dispatchEvent(new DragEvent("drop", { bubbles: true, cancelable: true, dataTransfer: data })); })()`);
  await page.until(`document.querySelectorAll('.slot img')[1].src !== ${JSON.stringify(before)}`);
});

test("half-typed settings survive adding a picture, and undo takes the pictures out again", async () => {
  await page.type("puzzle-rows", "2.5");
  await add("b", "two.jpg");
  await pause(700);
  assert.equal(await page.run("document.getElementById('puzzle-rows').value"), "2.5");
  await says("puzzle-rows-wrong", "whole number");
  assert.ok(await page.run("document.getElementById('make').disabled"));
  await page.click("#undo");
  await page.until("document.querySelectorAll('.slot img').length === 0");
  assert.equal(await page.run("document.querySelector('[data-seed=mine]')"), null);
  await pressed(3); // what was on show before the pictures were added
  await says("saved", "All settings are saved.");
});

// What is on the model: how much of it is navy (picture one) and maroon (picture two), and how far the middle of
// the maroon is from the middle of the puzzle, where 1 is the edge.
const seen = async () => JSON.parse(await page.run(`(() => {
  let map;
  viewer.model.traverse((node) => { if (/^tile_.*_face$/.test(node.name)) map ??= node.material.map; });
  const n = 240, paint = Object.assign(document.createElement("canvas"), { width: n, height: n }).getContext("2d");
  paint.drawImage(map.image, 0, 0, n, n);
  const { data } = paint.getImageData(0, 0, n, n), near = (at, colour) => colour.every((v, c) => Math.abs(data[at + c] - v) < 45);
  let navy = 0, maroon = 0, x = 0, y = 0;
  for (let at = 0; at < data.length; at += 4) {
    if (near(at, [0, 0, 128])) navy += 1;
    if (near(at, [128, 0, 0])) { maroon += 1; x += (at / 4) % n; y += Math.floor(at / 4 / n); }
  }
  return JSON.stringify({ navy: navy / n / n, maroon: maroon / n / n, off: Math.max(Math.abs(x / maroon / n - 0.5), Math.abs(y / maroon / n - 0.5)) * 2 });
})()`));
const built = async (change) => { // make a change, and wait for the model built from it. The note follows it.
  await page.run("window.old = viewer.model; document.getElementById('fit-note').textContent = ''; 0");
  await change();
  await page.until("viewer.model !== window.old", "a new model");
  return seen();
};
const WHOLE = (110 * 130) / 260 ** 2; // how much of a square sheet the shape in these pictures covers when nothing hides it
const picks = (id) => page.run(`[...document.getElementById("${id}").options].map((one) => one.textContent).join(" / ")`);
const across = async () => Number(/The small one is (\d+) tiles? across/.exec(await text("fit-note"))?.[1]);

test("one picture fills the puzzle and the other is small, and either can be the small one", async () => {
  assert.equal(await picks("picture-own"), "One large, one small / Both whole, on saw-blade tiles / Both whole, on diagonal V-ridges / Both whole, in two inks with a blue lamp / Both the same size, side by side / Paint a new picture like them");
  assert.equal(await picks("picture-smaller"), "Character A / Character B");
  await add("a", "one.png");
  await says("fit-note", "from its description alone");
  const small = await built(async () => { await add("b", "two.jpg"); await pressed("mine"); });
  await says("fit-note", "The small one is 2 tiles across.");
  assert.equal(await page.run("document.getElementById('picture-own').value + document.getElementById('picture-smaller').value"), "insetb");
  assert.ok(small.navy > 0.85 * WHOLE && small.navy > 1.3 * small.maroon && small.maroon > 0, JSON.stringify(small));

  const swapped = await built(() => page.type("picture-smaller", "a"));
  await page.until("document.getElementById('notice').textContent === ''");
  assert.ok(swapped.maroon > 0.85 * WHOLE && swapped.maroon > 1.3 * swapped.navy && swapped.navy > 0, JSON.stringify(swapped));
  const back = await built(() => page.type("picture-smaller", "b"));
  assert.deepEqual(back, small);
});

test("the size of the small picture can be changed", async () => {
  const before = await seen();
  const bigger = await built(() => page.type("picture-inset_size", 0.7));
  await says("fit-note", "The small one is 3 tiles across.");
  assert.ok(bigger.maroon > 1.5 * before.maroon, `${before.maroon} to ${bigger.maroon}`);
  await built(() => page.type("picture-inset_size", 0.25));
  await says("fit-note", "The small one is 1 tile across.");
  await page.type("picture-inset_size", 0.9);
  await says("picture-inset_size-wrong", "from 0.1 to 0.7");
  await built(() => page.type("picture-inset_size", 0.5));
  await says("fit-note", "The small one is 2 tiles across.");
  assert.equal(await text("picture-inset_size-wrong"), "");
});

test("the small picture can be pulled to the middle, and the note says what that costs", async () => {
  // A large picture with fine detail all over its middle, so that covering it shows.
  const busy = await page.run(`(() => {
    const paint = Object.assign(document.createElement("canvas"), { width: 300, height: 300 }).getContext("2d");
    paint.fillStyle = "ivory";
    paint.fillRect(0, 0, 300, 300);
    for (let n = 0; n < 25 * 43; n += 1) {
      paint.fillStyle = \`rgb(\${(n * 37) % 90}, \${120 + ((n * 61) % 130)}, \${(n * 97) % 255})\`;
      paint.fillRect(75 + (n % 25) * 6, 42 + Math.floor(n / 25) * 6, 6, 6);
    }
    return paint.canvas.toDataURL("image/png").split(",")[1];
  })()`);
  writeFileSync(join(PICTURES, "busy.png"), Buffer.from(busy, "base64"));
  const kept = async () => {
    await says("fit-note", "The large picture keeps about");
    return Number(/keeps about (\d+)%/.exec(await text("fit-note"))[1]);
  };
  await built(() => add("a", "busy.png"));
  const loose = await built(() => page.type("picture-centred", 0)), most = await kept();
  const middle = await built(() => page.type("picture-centred", 5)), least = await kept();
  assert.ok(middle.off < 0.25 && loose.off > middle.off + 0.2, `${loose.off} to ${middle.off}`);
  assert.ok(least < 85 && most > least, `${most}% to ${least}%`);
  await says("fit-note", "To cover less of the large one, lower the pull to the middle or the size of the small picture, under Making the picture.");
  await built(() => page.type("picture-centred", 0)); // with no pull left, only the size can help
  await built(() => page.type("picture-inset_size", 0.7));
  assert.ok((await kept()) < 85);
  await says("fit-note", "To cover less of the large one, lower the size of the small picture, under");
  await page.type("picture-inset_size", 0.5);
  await says("fit-note", "The small one is 2 tiles across.");
});

test("the note suggests more tiles on a small grid only", async () => {
  const more = "With more tiles, such as 8 × 8";
  await says("fit-note", more);
  await page.type("puzzle-rows", 8);
  await page.type("puzzle-cols", 8);
  await grid(8, 8);
  await page.until(`!document.getElementById("fit-note").textContent.includes("${more}")`);
  await says("fit-note", "The large picture keeps about");
  assert.equal(await across(), 4); // half of 8
  await page.type("puzzle-rows", 4);
  await page.type("puzzle-cols", 4);
  await grid(4, 4);
  await says("fit-note", more);
});

test("a lid covers the leftover pieces in both views, and comes off to twist", async () => {
  const shows = () => page.run("JSON.stringify(Object.fromEntries(viewer.lids.map(({ node, view }) => [view, node.visible])))").then(JSON.parse);
  const at = (degrees) => page.run(`(() => { const box = document.getElementById("twist"); box.value = ${degrees}; box.dispatchEvent(new Event("input")); })()`);
  assert.equal(await picks("picture-lid"), "No lid / Centre plug and pattern frame");
  assert.equal(await page.run("viewer.lids.length + ' ' + document.getElementById('lid-box').hidden"), "0 true");
  await at(0);
  await built(() => page.type("picture-lid", "frame"));
  await says("fit-note", "The plug covers the middle 2 × 2 tiles before the twist, and the frame covers all the others after it.");
  await says("sizes", "211 × 211 mm with its frame");
  assert.ok(!(await page.run("document.getElementById('lid-box').hidden")));
  assert.deepEqual(await shows(), { a: true, b: false });
  for (const [degrees, a, b] of [[4, true, false], [8, false, false], [45, false, false], [86, false, true], [90, false, true], [0, true, false]]) {
    await at(degrees);
    assert.deepEqual(await shows(), { a, b }, `${degrees} degrees`);
  }
  await page.click("#lid");
  assert.deepEqual(await shows(), { a: false, b: false });
  await page.click("#lid");
  assert.deepEqual(await shows(), { a: true, b: false });
  await built(() => page.type("picture-smaller", "a"));
  await says("fit-note", "The plug covers the middle 2 × 2 tiles after the twist, and the frame covers all the others before it.");
  await page.type("picture-touch_up", 0.2);
  await says("picture-touch_up-wrong", "Set the touch-up to 0");
  await page.type("picture-touch_up", 0);
  await built(() => page.type("picture-smaller", "b"));
  await built(() => page.type("picture-lid", "none"));
  assert.equal(await page.run("viewer.lids.length + ' ' + document.getElementById('lid-box').hidden"), "0 true");
  await says("fit-note", "The large picture keeps about");
});

test("saw-blade tiles show both pictures whole, from a seat at the table", async () => {
  const lean = () => page.run("Math.round((180 / Math.PI) * Math.atan2(viewer.camera.position.z, -viewer.camera.position.y))");
  const ridged = () => page.run("Boolean(viewer.model.userData.ridges)");
  assert.deepEqual([await ridged(), await lean()], [false, 90]);
  await page.type("picture-own", "ridges");
  await says("fit-note", "Both pictures show whole");
  await page.until("viewer.model.userData.ridges && !viewer.glide");
  assert.equal(await lean(), 45);
  await says("picture-note", "A is on the slopes of the tiles");
  await says("sizes", "24.3 mm thick with its ridges");
  await page.type("puzzle-ridge_width", 12.5); // wider ridges are higher too
  await says("sizes", "33.6 mm thick with its ridges");
  await page.type("puzzle-ridge_height", 1);
  await says("puzzle-ridge_height-wrong", "too low to hide character A");
  await page.type("puzzle-ridge_height", 1.5);
  await page.type("puzzle-ridge_width", 6.25);
  await says("sizes", "24.3 mm thick with its ridges");
  await page.click('[data-seed="test"]'); // the test picture stays on flat tiles
  await page.until("!viewer.model.userData.ridges && !viewer.glide");
  assert.equal(await lean(), 90);
  await page.click('[data-seed="mine"]');
  await page.until("viewer.model.userData.ridges");
  await page.type("picture-own", "inset");
  await page.until("!viewer.model.userData.ridges && !viewer.glide");
  await says("fit-note", "The large picture keeps about");
});

test("two-ink tiles show both pictures whole, B under the blue lamp", async () => {
  const lamp = () => page.run("!document.getElementById('lamp-box').hidden && document.getElementById('lamp').checked");
  assert.ok(await page.run("document.getElementById('lamp-box').hidden"));
  await page.type("picture-own", "inks");
  await says("fit-note", "lose their own colours");
  await page.until("viewer.model.userData.lamp && !document.getElementById('lamp-box').hidden");
  await says("picture-note", "B shows after the twist under a blue lamp");
  assert.equal(await lamp(), false);
  await page.click("#show-b");
  await page.until("viewer.twist === 90 && document.getElementById('lamp').checked");
  await page.click("#show-a");
  await page.until("viewer.twist === 0");
  assert.equal(await lamp(), false);
  await built(() => page.type("picture-yellow", 0.5));
  await page.type("picture-yellow", 2);
  await says("picture-yellow-wrong", "from 0.2 to 1");
  await built(() => page.type("picture-yellow", 0.75));
  await page.type("picture-own", "inset");
  await page.until("!viewer.model.userData.lamp && document.getElementById('lamp-box').hidden");
  await says("fit-note", "The large picture keeps about");
});

test("a run with one large and one small picture is listed, and its settings come back", async () => {
  const [image_a, image_b] = JSON.parse(await page.run("JSON.stringify([...document.querySelectorAll('.slot img')].map((one) => one.src.split('/').pop()))"));
  const folder = join(PROJECT, "candidates", "90"), saved = JSON.parse(readFileSync(join(PROJECT, "config.json"), "utf8"));
  cpSync(join(PROJECT, "candidates", "2"), folder, { recursive: true });
  writeFileSync(join(folder, "config.json"), JSON.stringify({ ...saved, picture: { ...saved.picture, image_a, image_b, own: "inset", smaller: "a", inset_size: 0.6, centred: 5 } }));
  await page.type("picture-own", "keep");
  await page.until(`document.querySelector('${run(90)}')`);
  assert.match(await look(90, ".textContent"), /1 picture.*Different from your settings now: how your two pictures are used, which picture is small, size of the small picture, as a share of the puzzle, pull of the small picture to the middle\./);
  await page.click(`${run(90)} .back`);
  await pressed(90);
  await page.until(`!document.querySelector('${run(90)} .back')`);
  assert.equal(await page.run("['own', 'smaller', 'inset_size'].map((name) => document.getElementById(`picture-${name}`).value).join()"), "inset,a,0.6");
  await says("choose", "Use no. 90");
  await says("fit-note", "The small one is 2 tiles across.");
  rmSync(folder, { recursive: true });
  await page.click("#undo");
  await page.until(`!document.querySelector('${run(90)}')`);
  await page.click('[data-seed="3"]');
  await pressed(3);
  await says("saved", "All settings are saved.");
});

test("the proof opens as a PDF", async () => {
  await page.click('[data-seed="3"]');
  await says("proof", "no. 3");
  await page.type("making-paper", "a4");
  await page.click("#proof");
  await says("proof-note", "Open paper-proof-3.pdf");
  const start = await page.run("fetch(document.querySelector('#proof-note a').href).then((found) => found.text()).then((all) => all.slice(0, 5))");
  assert.equal(start, "%PDF-");
  await page.type("making-paper", "letter");
});

test("a batch can be started, watched, stopped and carried on", async () => {
  await page.type("making-batch", 3);
  await says("make", "Save and make 3 pictures");
  writeFileSync(join(PROJECT, "unplugged"), "");
  await page.click("#make");
  await says("make-note", "of 3 finished");
  await says("make-note", "running on battery");
  assert.equal(JSON.parse(readFileSync(join(PROJECT, "config.json"), "utf8")).making.batch, 3);
  assert.ok(await page.run("document.getElementById('make').disabled && !document.getElementById('make-stop').hidden"));
  await page.until(`document.querySelector('[data-seed="40"]')`, "the first new picture to appear by itself");
  await page.click("#make-stop");
  await says("make-note", "Stopped with");
  assert.ok(await page.run("document.getElementById('make-stop').hidden && !document.getElementById('make-go-on').hidden"));
  rmSync(join(PROJECT, "unplugged"));
  await page.click("#make-go-on");
  await says("make-note", "keep the Mac plugged in");
  await says("make-note", "The last batch finished 3 of 3.");
  assert.ok(await page.run("document.getElementById('make-go-on').hidden && !document.getElementById('make').disabled"));
  await page.until(`document.querySelector('[data-seed="42"]')`);
  assert.ok((await order()).startsWith('["test","42","41","40"'), await order()); // the stand-in gives each a higher score
});

test("a batch that can't start says why", async () => {
  writeFileSync(join(PROJECT, "refuse"), "");
  await page.click("#make");
  await says("make-note", "no such model");
  assert.ok(!(await page.run("document.getElementById('make').disabled")));
});

test("nothing went wrong in the background, and nothing left this Mac", async () => {
  assert.deepEqual(page.errors.filter((line) => !line.includes("GPU stall")), []);
  const hosts = new Set(page.requests.filter((url) => !/^(blob|data):/.test(url)).map((url) => new URL(url).hostname));
  assert.deepEqual([...hosts], ["127.0.0.1"]);
});
