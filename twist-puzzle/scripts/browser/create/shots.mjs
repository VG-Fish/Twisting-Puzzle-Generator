import { work } from "../../workdir.mjs";
import { writeFileSync } from "node:fs";
import { openChrome, pause } from "../../../web/tests/chrome.js";
const OUT = work("create/shots");
const sizes = (process.argv[2] ?? "390x780").split(",").map((s) => s.split("x").map(Number));
const page = await openChrome("http://127.0.0.1:5241/", ...sizes[0], { ready: "document.querySelectorAll('#printer-options button').length > 0" });
const shot = async (n, whole = true) => {
  await pause(500);
  for (const [w, h] of sizes) {
    await page.send("Emulation.setDeviceMetricsOverride", { width: w, height: h, deviceScaleFactor: 1, mobile: w < 900 });
    await pause(450);
    const tall = await page.run("document.documentElement.scrollHeight");
    const { data } = await page.send("Page.captureScreenshot", { format: "png", captureBeyondViewport: whole, ...(whole && { clip: { x: 0, y: 0, width: w, height: Math.max(h, tall), scale: 1 } }) });
    writeFileSync(`${OUT}/${n}-${w}.png`, Buffer.from(data, "base64"));
    const small = await page.run(`[...document.querySelectorAll("button, a, input:not(.file-input), select, summary")].filter((e) => e.checkVisibility() && e.type !== "checkbox" && e.getBoundingClientRect().height < 36 && !e.closest("p")).map((e) => e.id || e.textContent.trim())`);
    const over = await page.run(`document.documentElement.scrollWidth - ${w}`);
    console.log(n, w, "tall", tall, over ? "SIDEWAYS " + over : "", small.length ? "small " + small : "");
  }
};
try {
  await page.until("!document.getElementById('hero').hidden");
  await pause(300); await page.type("hero-angle", 0); await shot("1-start");
  await page.type("hero-angle", 45); await shot("2-half");
  await page.click("#example"); await page.until("!document.getElementById('make').disabled"); await shot("3-crop");
  await page.click("#make"); await page.until("!document.getElementById('angle').disabled && !document.getElementById('preview').hidden", "preview", 120);
  await shot("4-preview"); await page.type("angle", 45); await shot("5-preview-half");
  await page.run("location.hash='#print'"); await shot("6-print");
  await page.type("search", "mk4s mmu3"); await page.run("document.querySelectorAll('#printer-options button')[1].click()");
  await page.click("#changer"); await page.type("capacity", 5);
  for (const c of ["#ffffff", "#000000", "#e4bd68"]) { await page.type("named", c); await page.click("#add-named"); }
  await shot("7-printer");
  await page.click("#print-preview"); await page.until("!document.getElementById('comparison').hidden", "colors", 60); await shot("8-colors");
  console.log("errors", page.errors);
} finally { await page.close(); }
