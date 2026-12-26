import assert from "node:assert/strict";
import { test } from "node:test";
import { openChrome } from "./chrome.js";

test("create, rotate, and play the example with a keyboard", async () => {
  const page = await openChrome(process.env.ADDRESS, 1280, 860, {
    ready: "document.querySelectorAll('#printer-options button').length > 0",
  });
  try {
    await page.run("location.hash = '#print'");
    await page.run("(() => { const box = document.getElementById('search'); box.value = 'ender-3 v3 se'; box.dispatchEvent(new Event('input')); })()");
    assert.deepEqual(await page.run("[...document.querySelectorAll('#printer-options button')].map((one) => one.textContent)"),
      ["Generic / I'm not sure", "Creality Ender-3 V3 SE"]);
    await page.run("document.querySelectorAll('#printer-options button')[1].click()");
    assert.deepEqual(await page.run("['width', 'depth', 'height'].map((id) => document.getElementById(id).valueAsNumber)"), [220, 220, 250]);
    assert.match(await page.run("document.querySelector('#profile-note a').href"), /OrcaSlicer/);
    await page.run("location.hash = '#create'");
    await page.click("#example");
    await page.until("!document.getElementById('make').disabled", "both sample crops");
    await page.click("#make");
    await page.until("!document.getElementById('angle').disabled && !document.getElementById('preview').hidden", "the preview");
    await page.click("#b");
    assert.equal(await page.run("document.getElementById('degrees').value"), "90°");
    await page.click("#play-link");
    await page.until("document.querySelectorAll('.tray-slot').length === 16", "the pieces");
    await page.run("document.querySelector('.tray-slot').focus()");
    await page.key("Enter");
    await page.until("document.querySelector('.tray-slot').getAttribute('aria-pressed') === 'true'", "keyboard piece selection");
    await page.key("r");
    assert.match(await page.run("document.getElementById('status').textContent"), /turned/);
    await page.run("document.querySelector('.board-slot').focus()");
    await page.key("Enter");
    assert.match(await page.run("document.getElementById('progress').textContent"), /1 \/ 16/);
    await page.click("#solve");
    await page.click("#show-pins");
    await page.until("!document.getElementById('pinned-controls').hidden || !document.getElementById('pinned-loading').textContent.startsWith('Loading')",
      "the adjusted hinged assembly", 400); // the clearance check runs first, which is slow on small machines
    assert.equal(await page.run("document.getElementById('pinned-controls').hidden && document.getElementById('pinned-loading').textContent"), false);
    await page.click("#pinned-b");
    assert.equal(await page.run("document.getElementById('pinned-degrees').textContent"), "90°");
  } finally {
    await page.close();
  }

  const fallback = await openChrome(new URL("/play/", process.env.ADDRESS).href, 1280, 860, {
    flags: ["--disable-webgl"],
    ready: "document.querySelectorAll('.tray-slot').length === 16",
  });
  try {
    assert.match(await fallback.run("document.getElementById('hint').textContent"), /Playing in 2D/);
    await fallback.click("#solve");
    await fallback.click("#twist");
    assert.match(await fallback.run("document.getElementById('status').textContent"), /picture B/);
  } finally {
    await fallback.close();
  }
});
