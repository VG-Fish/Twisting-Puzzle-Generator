import assert from "node:assert/strict";
import { test } from "node:test";
import { openChrome } from "../../../web/tests/chrome.js";

test("create, rotate, and play the example with a keyboard", async () => {
  const page = await openChrome(new URL("/play/", process.env.ADDRESS).href, 1280, 860, { ready: "true" });
  try {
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
      "the adjusted hinged assembly", 120);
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
