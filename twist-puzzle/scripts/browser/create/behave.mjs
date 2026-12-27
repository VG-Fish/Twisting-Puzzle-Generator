import { work } from "../../workdir.mjs";
import assert from "node:assert/strict";
import { writeFileSync } from "node:fs";
import { openChrome, pause } from "../../../web/tests/chrome.js";
const OUT = work("create/shots"), A = "http://127.0.0.1:5241/";
const ready = "document.querySelectorAll('#printer-options button').length > 0";
const ok = (name, value, more = "") => console.log(value ? "ok  " : "FAIL", name, more);
const page = await openChrome(A, 390, 780, { ready });
const phone = async (w = 390, h = 780) => { await page.send("Emulation.setDeviceMetricsOverride", { width: w, height: h, deviceScaleFactor: 2, mobile: true });
  await page.send("Emulation.setTouchEmulationEnabled", { enabled: true, maxTouchPoints: 2 }); };
const swipe = async (x, y, dx, dy) => {
  const t = (type, a, b) => page.send("Input.dispatchTouchEvent", { type, touchPoints: type === "touchEnd" ? [] : [{ x: a, y: b }] });
  await t("touchStart", x, y); for (let n = 1; n <= 10; n++) { await t("touchMove", x + dx * n / 10, y + dy * n / 10); await pause(16); } await t("touchEnd"); await pause(300);
};
const mid = (pick) => page.run(`(() => { const r = document.querySelector("${pick}").getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; })()`);
const top = () => page.run("scrollY");
const view = async (n) => { await pause(300); await page.picture(`${OUT}/${n}.png`); };
const val = (id) => page.run(`Number(document.getElementById("${id}").value)`);
const seen = (pick) => page.run(`(() => { const e = document.querySelector("${pick}"), r = e.getBoundingClientRect(); return e.checkVisibility() && r.height > 0 && r.top >= -1 && r.bottom <= innerHeight + 1; })()`);
try {
  await phone(); await page.until("!document.getElementById('hero').hidden");
  ok("buttons without scrolling", await seen("#example") && await seen("#own") && await seen("#hero-angle"));
  await pause(4200); ok("turned once by itself", await val("hero-angle") === 90);
  await view("b-winter");
  let [x, y] = await mid("#hero-puzzle");
  await swipe(x, y, -120, 4); ok("sideways drag turns", await val("hero-angle") < 60, await val("hero-angle"));
  await phone(390, 600); const h0 = await val("hero-angle"); [x, y] = await mid("#hero-puzzle"); await swipe(x, y, 3, -150); ok("up on the squares scrolls", await top() > 60 && Math.abs(await val("hero-angle") - h0) < 3, await top());
  await page.run("document.getElementById('hero-angle').focus()"); const before = await val("hero-angle");
  for (const type of ["keyDown", "keyUp"]) await page.send("Input.dispatchKeyEvent", { type, key: "ArrowRight", code: "ArrowRight", windowsVirtualKeyCode: 39 });
  ok("arrow key turns", await val("hero-angle") > before);
  // play with nothing made
  await page.click("#play-link"); ok("play without a puzzle explains", await seen("#status"), await page.run("status.textContent ?? document.getElementById('status').textContent")); await view("b-play-empty");
  await phone(390, 780);
  // crop
  await page.click("#example"); await page.until("!document.getElementById('crop-editor').hidden"); await pause(500);
  ok("crop title in view", await seen("#crop-title")); ok("create button in view", await seen("#make"));
  ok("focus at title", await page.run("document.activeElement.id") === "crop-title");
  await page.run(`[...document.querySelectorAll('.crop-pic')][0].querySelectorAll('input[type=range]')[2].value = 2; [...document.querySelectorAll('.crop-pic')][0].querySelectorAll('input[type=range]')[2].dispatchEvent(new Event('input'))`);
  const xs = () => page.run("[...document.querySelectorAll('.crop-pic input[type=range]')].slice(0, 3).map((e) => Number(e.value))");
  [x, y] = await mid(".crop-pic canvas"); await swipe(x, y, -50, 0); ok("drag crops", (await xs())[0] > .5, await xs());
  await phone(390, 600); [x, y] = await mid(".crop-pic canvas"); const c0 = await xs(); await swipe(x, y, 2, -150); ok("up on a crop scrolls", await top() > 60 && Math.abs((await xs())[1] - c0[1]) < .05, await top());
  await page.click("#cancel"); await pause(500); ok("cancel goes back to the start", !(await page.run("document.getElementById('hero').hidden")) && await seen("h1:not(.step)"));
  await phone(); await page.click("#example"); await page.until("!document.getElementById('crop-editor').hidden");
  // an error while making
  await page.run(`window.real = fetch; window.fetch = async (a, b) => String(a).includes("release/create") ? new Response(JSON.stringify({ detail: "This session has expired. Reload to start again or reopen a project." }), { status: 404, headers: { "content-type": "application/json" } }) : real(a, b)`);
  await phone(390, 500); await page.run("scrollTo(0, 9999)"); await page.click("#make"); await pause(500); ok("lost session readable while scrolled down", await seen("#status")); await view("b-lost");
  await page.run("window.fetch = real"); await page.click("#make"); await page.until("!document.getElementById('angle').disabled && !document.getElementById('preview').hidden", "preview", 120); await pause(900);
  ok("preview title in view", await seen("#preview-title"), await top());
  [x, y] = await mid(".preview-stage"); const s0 = await top(); await swipe(x, y, 0, -160); ok("up on 3D scrolls", await top() > s0 + 60, await top());
  await phone(); await page.run("scrollTo(0,0)"); [x, y] = await mid(".preview-stage"); await page.run("document.getElementById('model').addEventListener('pointermove', () => { window.moved = (window.moved ?? 0) + 1; })"); await view("b-3d-before"); await swipe(x, y, 120, 0); await view("b-3d-after"); ok("sideways on 3D looks around", await page.run("window.moved") > 3);
  // print
  await page.run("location.hash = '#print'"); await pause(300);
  await page.click("#fit"); await pause(300); ok("fit without a printer", await seen("#print-status") && await seen("#search"), await page.run("document.getElementById('print-status').textContent")); await view("b-noprinter");
  await page.type("search", "zzzz"); ok("no match", true, await page.run("document.getElementById('printer-count').textContent"));
  await page.type("search", "ender-3 v3 se"); await page.run("document.querySelectorAll('#printer-options button')[1].click()"); await pause(300);
  ok("listed printer keeps the bed closed", !(await page.run("document.getElementById('bed').open")));
  await page.click("#fit"); await pause(300); ok("export asks to confirm, opened", await page.run("document.getElementById('bed').open && document.activeElement.id === 'confirmed'") && await seen("#confirmed")); await view("b-confirm");
  await page.run("document.getElementById('bed').open = false"); await page.type("width", ""); await page.click("#print-preview"); await pause(300);
  ok("bad hidden field opens", await page.run("document.getElementById('bed').open && document.activeElement.id === 'width'"), await page.run("document.getElementById('print-status').textContent")); await view("b-invalid");
  await page.type("width", 220); await page.type("layer", .5); await page.click("#print-preview"); ok("layer against nozzle", await page.run("document.activeElement.id === 'layer'"), await page.run("document.getElementById('print-status').textContent"));
  await page.type("layer", .2); await page.type("override", "blue"); await page.click("#print-preview"); ok("bad slots open", await page.run("document.getElementById('more-colors').open && document.activeElement.id === 'override'"), await page.run("document.getElementById('print-status').textContent"));
  await page.type("override", "#202020, #faf7e8"); await page.click("#sample"); await page.type("capacity", 4); await page.click("#print-preview"); await page.until("!document.getElementById('comparison').hidden", "colors", 60); await pause(900); await view("b-colors"); ok("colors in view", await page.run("document.getElementById('comparison').getBoundingClientRect().top < innerHeight - 200"));
  await page.type("override", ""); await page.click("#confirmed");
  await page.click("#change-printer"); ok("current printer can be kept", await seen("#keep-printer")); await page.click("#keep-printer"); ok("kept", await val("width") === 220 && await page.run("document.getElementById('confirmed').checked"));
  await page.click("#fit"); await page.until("document.getElementById('print-status').textContent === 'Plates downloaded'", "plates", 90); ok("fit plates", true);
  await page.click("#change-printer"); await page.type("search", ""); await page.run("document.querySelectorAll('#printer-options button')[0].click()"); await pause(300); ok("generic opens the bed", await page.run("document.getElementById('bed').open")); await view("b-generic");
  // reload keeps the project and shows one thing
  await page.send("Page.navigate", { url: A }); await pause(500); await page.until("!document.getElementById('preview')?.hidden && !document.getElementById('angle').disabled", "reload", 60);
  ok("reload shows the preview only", await page.run("document.getElementById('hero').hidden && document.getElementById('crop-editor').hidden && !document.getElementById('project-download').hidden")); ok("no scroll on load", await top() === 0);
  console.log("errors", page.errors);
} finally { await page.close(); }
