import { work } from "../../workdir.mjs";
import { openChrome, pause } from "../../../web/tests/chrome.js";
work("create/shots"); const D = work("create"), A = "http://127.0.0.1:5241/", ready = "document.querySelectorAll('#printer-options button').length > 0 && !document.getElementById('example').disabled";
const ok = (name, value, more = "") => console.log(value ? "ok  " : "FAIL", name, more);
const page = await openChrome(A, 390, 780, { ready });
const size = (w, h) => page.send("Emulation.setDeviceMetricsOverride", { width: w, height: h, deviceScaleFactor: 2, mobile: w < 900 });
const text = (id) => page.run(`document.getElementById("${id}").textContent`), shows = (pick) => page.run(`document.querySelector("${pick}").checkVisibility()`);
const parent = () => page.run("document.getElementById('privacy').previousElementSibling.id");
try {
  await size(390, 780);
  await page.send("Page.addScriptToEvaluateOnNewDocument", { source: "const f = fetch; window.fetch = async (...a) => { const r = await f(...a); if (!/api\\/release$/.test(a[0])) return r; return new Response(JSON.stringify({ ...(await r.json()), hosted: true, quit: false }), { headers: { 'content-type': 'application/json' } }); }" });
  await page.send("Page.navigate", { url: A }); await pause(400); await page.until(ready); await page.until("!document.getElementById('hero').hidden"); await pause(300);
  await page.type("hero-angle", 0); await page.picture(`${D}/shots/c-hosted.png`);
  ok("notice under the puzzle on a phone", await page.run("document.getElementById('privacy').getBoundingClientRect().top > document.getElementById('hero').getBoundingClientRect().bottom - 1"));
  await page.type("hero-angle", 45); await page.picture(`${D}/shots/c-hosted-half.png`);
  await size(1280, 860); await page.type("hero-angle", 0); await pause(300); await page.picture(`${D}/shots/c-hosted-1280.png`);
  await page.type("hero-angle", 45); await page.picture(`${D}/shots/c-half-1280.png`);
  await size(390, 780);
  await page.click("#example"); await page.until("!document.getElementById('crop-editor').hidden"); ok("no notice with the example", !(await shows("#privacy")));
  await page.click("#upload-a"); ok("notice once a picture is being chosen", await shows("#privacy") && await parent() === "crop-pair"); await page.picture(`${D}/shots/c-crop.png`);
  for (const [id, file] of [["upload-a", "big.jpg"], ["upload-b", "photo.heic"], ["upload-b", "photo.heic"]]) {
    const before = await page.run("performance.now()"); await page.file(id, `${D}/${file}`);
    ok("  busy at once", await page.run(`document.getElementById("${id}").disabled && document.getElementById('make').disabled`), await text("status"));
    await page.until(`!document.getElementById("${id}").disabled`, "upload", 60); ok(file, !(await text("status")), await text("status") + " " + Math.round(await page.run("performance.now()") - before) + " ms, value " + JSON.stringify(await page.run(`document.getElementById("${id}").value`)));
  }
  await page.click("#make"); await page.until("!document.getElementById('preview').hidden && !document.getElementById('angle').disabled", "preview", 60); ok("no notice under Make another puzzle", !(await shows("#privacy")));
  await page.run("location.hash = '#print'"); await page.type("search", "ender-3 v3 se"); await page.run("document.querySelectorAll('#printer-options button')[1].click()");
  const cap = () => page.run("document.getElementById('capacity').value");
  await page.click("#add-named"); await page.click("#print-preview"); await pause(300); ok("one filament explained", !(await shows("#comparison")) && await page.run("document.activeElement.id") === "capacity", await text("print-status")); await page.picture(`${D}/shots/c-one.png`);
  await page.click("#sample"); ok("sample raises the filaments", await cap() === "4", await text("slot-limit"));
  await page.click("#print-preview"); await page.until("!document.getElementById('comparison').hidden", "colors", 60); await pause(900); await page.picture(`${D}/shots/c-sample.png`); ok("four slots", await page.run("document.querySelectorAll('#selected li').length") === 4);
  await page.click("#sample"); ok("and puts it back", await cap() === "1", await text("slot-limit"));
  await page.type("capacity", 3); await page.run("document.getElementById('capacity').dispatchEvent(new Event('change', { bubbles: true }))"); await page.click("#sample"); await page.click("#sample"); ok("leaves a chosen number alone", await cap() === "3");
  await page.click("#print-preview"); await pause(200); ok("one color explained", await page.run("document.activeElement.id") === "named", await text("print-status"));
  console.log("errors", page.errors);
} finally { await page.close(); }
