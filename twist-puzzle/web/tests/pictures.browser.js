// The owner's own pictures, batches, picking and the paper proof, used the way a person would.
// Run by tests/test_viewer.py on a made-up project with a stand-in for the real batch.
import assert from "node:assert/strict";
import { existsSync, readFileSync, rmSync, writeFileSync } from "node:fs";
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
const chosen = () => (existsSync(join(PROJECT, "chosen.json")) ? JSON.parse(readFileSync(join(PROJECT, "chosen.json"))).candidate : null);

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
  assert.equal(JSON.parse(readFileSync(join(PROJECT, "config.json"))).puzzle.rows, 4);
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
  await says("fit-note", "Each view keeps about");
  const choose = (way) => page.run(`{ const own = document.getElementById("picture-own"); own.value = "${way}"; own.dispatchEvent(new Event("input", { bubbles: true })); own.dispatchEvent(new Event("change", { bubbles: true })); } 0`);
  await choose("redraw");
  await says("fit-note", "They agree");
  await choose("keep");
  await says("fit-note", "Each view keeps about");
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
  assert.equal(JSON.parse(readFileSync(join(PROJECT, "config.json"))).making.batch, 3);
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
