import { ROOT, work } from "../../workdir.mjs";
import { writeFileSync } from "node:fs";
import { openChrome, pause } from "../../../web/tests/chrome.js";
work("create/shots"); const D = work("create"), A = "http://127.0.0.1:5241/", ready = "document.querySelectorAll('#printer-options button').length > 0";
const ok = (name, value, more = "") => console.log(value ? "ok  " : "FAIL", name, more);
const page = await openChrome(A, 390, 780, { ready, flags: ["--disable-webgl"] });
const again = async (script, features = []) => {
  const { identifier } = await page.send("Page.addScriptToEvaluateOnNewDocument", { source: script });
  await page.send("Emulation.setEmulatedMedia", { features });
  await page.send("Page.navigate", { url: A }); await pause(400); await page.until(ready); await pause(1500);
  await page.send("Page.removeScriptToEvaluateOnNewDocument", { identifier });
};
try {
  await page.send("Emulation.setDeviceMetricsOverride", { width: 390, height: 780, deviceScaleFactor: 2, mobile: true });
  await again("HTMLImageElement.prototype.decode = () => Promise.reject(new Error('no'))");
  ok("hero hides quietly", await page.run("document.getElementById('hero').hidden && !document.getElementById('status').textContent && !document.getElementById('example').disabled"));
  await again("", [{ name: "prefers-reduced-motion", value: "reduce" }]); await pause(2500);
  ok("still with reduced motion", await page.run("!document.getElementById('hero').hidden && document.getElementById('hero-angle').value === '0'"));
  await again("const f = fetch; window.fetch = async (...a) => { const r = await f(...a); if (!/api\\/release$/.test(a[0])) return r; return new Response(JSON.stringify({ ...(await r.json()), hosted: true, quit: false }), { headers: { 'content-type': 'application/json' } }); }");
  await page.picture(`${D}/shots/b-hosted.png`);
  ok("hosted notice shown, buttons in view", await page.run("document.getElementById('privacy').checkVisibility() && document.getElementById('own').getBoundingClientRect().bottom < innerHeight"));
  await page.click("#own"); await pause(300); await page.picture(`${D}/shots/b-hosted-crop.png`); ok("notice beside the upload", await page.run("document.getElementById('privacy').checkVisibility() && document.getElementById('make').disabled"));
  await page.file("upload-a", ROOT + "/examples/winter.jpg"); await page.until("document.querySelector('.crop-pic canvas').classList.contains('loaded')");
  ok("one picture isn't enough", await page.run("document.getElementById('make').disabled"));
  writeFileSync(`${D}/bad.zip`, "not a zip");
  await page.file("upload-b", `${D}/bad.zip`); await page.until("document.getElementById('status').classList.contains('wrong')"); ok("bad picture explained", true, await page.run("document.getElementById('status').textContent"));
  await page.file("upload-b", ROOT + "/examples/summer.jpg"); await page.until("!document.getElementById('make').disabled");
  await page.click("#make"); await page.until("!document.getElementById('preview').hidden && !document.getElementById('retry').hidden", "fallback", 60); await pause(600); await page.picture(`${D}/shots/b-nowebgl.png`);
  await page.click("#b"); ok("both pictures without 3D", await page.run("document.getElementById('preview-image').src.includes('/b.png')"), await page.run("document.getElementById('model-status').textContent"));
  const zip = await page.run("fetch(document.getElementById('project-download').href).then((r) => r.arrayBuffer()).then((b) => btoa(String.fromCharCode(...new Uint8Array(b).slice(0, 0))) + b.byteLength)"); ok("project downloads", Number(zip) > 1000, zip);
  const b64 = await page.run("fetch(document.getElementById('project-download').href).then((r) => r.blob()).then((b) => new Promise((done) => { const f = new FileReader(); f.onload = () => done(f.result.split(',')[1]); f.readAsDataURL(b); }))");
  writeFileSync(`${D}/p.zip`, Buffer.from(b64, "base64")); await page.file("open", `${D}/p.zip`); await page.until("document.getElementById('status').textContent === 'Project opened'", "open", 60); ok("project opens", true);
  await page.file("open", `${D}/bad.zip`); await page.until("document.getElementById('status').classList.contains('wrong')"); ok("bad project explained", true, await page.run("document.getElementById('status').textContent"));
  console.log("errors", page.errors.map((e) => e.slice(0, 120)));
} finally { await page.close(); }
