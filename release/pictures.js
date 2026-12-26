// Remake the README pictures from the running app: node ../release/pictures.js ADDRESS (from twist-puzzle).
// It needs Chrome and img2webp (from WebP). Use a server with an empty --data folder, because this replaces its puzzle with the bundled example.
import { execFileSync } from "node:child_process";
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { openChrome, pause } from "../twist-puzzle/web/tests/chrome.js";

const OUT = fileURLToPath(new URL("../docs/images/", import.meta.url));
const FRAMES = 30;
const frames = mkdtempSync(join(tmpdir(), "twist-frames-"));
mkdirSync(OUT, { recursive: true });

const page = await openChrome(process.argv[2], 1200, 860, {
  ready: "document.querySelectorAll('#printer-options button').length > 0",
});

// Deal the pieces in order, so that some of them can be placed correctly below. The first 16 numbers turn the pieces.
const TURNS = [1, 0, 2, 3, 0, 1, 3, 0, 2, 1, 0, 3, 2, 0, 1, 2];
await page.send("Emulation.setDeviceMetricsOverride", { width: 1200, height: 860, deviceScaleFactor: 1.5, mobile: false });

// Save one element, or the whole window. `part` keeps only the middle of the element.
async function shoot(file, pick, part = 1, scale = 1) {
  const clip = pick && await page.run(`(() => { const box = document.querySelector(${JSON.stringify(pick)});
    box.scrollIntoView({ block: "center" }); const r = box.getBoundingClientRect();
    const cut = (1 - ${part}) / 2;
    return { x: r.x + scrollX + r.width * cut, y: r.y + scrollY + r.height * cut, width: r.width * ${part}, height: r.height * ${part}, scale: ${scale} }; })()`);
  await pause(120);
  const { data } = await page.send("Page.captureScreenshot", { format: file.split(".").pop(), quality: 88, ...(clip && { clip, captureBeyondViewport: true }) });
  writeFileSync(file, Buffer.from(data, "base64"));
}

try {
  await page.click("#example");
  await page.until("!document.getElementById('make').disabled", "both sample crops");
  await pause(500);
  await shoot(join(OUT, "create.webp"), "#crop-editor");
  await page.click("#make");
  await page.until("!document.getElementById('angle').disabled && !document.getElementById('preview').hidden", "the preview", 120);
  await pause(1200);
  for (let n = 0; n <= FRAMES; n += 1) {
    const angle = Math.round(90 * (1 - Math.cos((Math.PI * n) / FRAMES)) / 2);
    await page.type("angle", angle);
    await shoot(join(frames, `${String(n).padStart(3, "0")}.png`), ".preview-stage", 1, 0.8);
  }
  await page.click("#play-link");
  await page.until("document.querySelectorAll('.tray-slot').length === 16", "the pieces");
  await page.until("!document.getElementById('solve').disabled", "the board");
  await page.run(`(() => { const random = Math.random, turns = ${JSON.stringify(TURNS)};
    Math.random = () => turns.length ? turns.shift() / 4 : 0.999;
    document.getElementById("shuffle").click(); Math.random = random; })()`);
  for (const n of [0, 1, 2, 4, 5, 6, 8, 9]) {
    await page.run(`document.querySelectorAll(".tray-slot")[${n}].click()`);
    for (let turn = TURNS[n]; turn % 4; turn += 1) await page.click("#rotate");
    await page.run(`document.querySelectorAll(".board-slot")[${n}].click()`);
  }
  await page.run("document.querySelectorAll('.board-slot')[9].click()"); // let go of the last piece
  await page.run("document.activeElement.blur()");
  await pause(800);
  await shoot(join(OUT, "play.webp"));

  await page.send("Page.navigate", { url: new URL("/#print", process.argv[2]).href });
  await page.until("document.querySelectorAll('#printer-options button').length > 0 && !document.getElementById('print-preview').disabled", "the print page");
  await page.type("search", "mk4s mmu3");
  await page.run("document.querySelectorAll('#printer-options button')[1].click()");
  await page.click("#changer");
  await page.type("capacity", 5);
  for (const color of ["#ffffff", "#000000", "#e4bd68", "#9d432c", "#0a2989"]) {
    await page.type("named", color);
    await page.click("#add-named");
  }
  await page.click("#print-preview");
  await page.until("!document.getElementById('comparison').hidden", "the print colors", 60);
  await page.until("[...document.querySelectorAll('#comparison img')].every((one) => one.complete && one.naturalWidth)", "the print pictures");
  await shoot(join(OUT, "print.webp"), "#comparison");
} finally {
  await page.close();
}

// The picture shown when somebody shares a link to the Space: the puzzle halfway through its twist.
const card = await openChrome("about:blank", 1200, 630, { ready: "true" });
try {
  const middle = readFileSync(join(frames, `${String(FRAMES / 2).padStart(3, "0")}.png`)).toString("base64");
  await card.run(`document.body.style.cssText = "margin:0;height:100vh;display:grid;grid-template-columns:1fr 1.15fr;align-items:center;background:#fff;color:#15191a;font-family:system-ui";
    document.body.innerHTML = '<h1 style="margin:0 0 0 72px;font-size:76px;line-height:1.05;letter-spacing:-.035em">Two pictures.<br>One twist.</h1><img style="width:100%" src="data:image/png;base64,${middle}">';
    document.images[0].decode().then(() => true)`);
  const { data } = await card.send("Page.captureScreenshot", { format: "jpeg", quality: 90 });
  writeFileSync(join(OUT, "social.jpg"), Buffer.from(data, "base64"));
} finally {
  await card.close();
}

// Hold each picture for a second, and play the twist there and back.
const [first, last] = [0, FRAMES].map((n) => join(frames, `${String(n).padStart(3, "0")}.png`));
const between = Array.from({ length: FRAMES - 1 }, (_, n) => join(frames, `${String(n + 1).padStart(3, "0")}.png`));
execFileSync("img2webp", ["-loop", "0", "-lossy", "-q", "72", "-m", "6", "-d", "1000", first, "-d", "50", ...between,
  "-d", "1000", last, "-d", "50", ...between.toReversed(), "-o", join(OUT, "twist.webp")]);
rmSync(frames, { recursive: true });
