import { writeFileSync } from "node:fs";
const { openChrome, pause } = await import("../../web/tests/chrome.js");
const p = await openChrome("http://localhost:8793/", 900, 1500, { ready: "!document.getElementById('example').disabled" });
await p.click("#example"); await p.until("!document.getElementById('make').disabled"); await p.click("#make"); await p.until("!document.getElementById('preview').hidden");
await p.click("#print-link"); await p.run("document.querySelectorAll('#printer-options button')[1].click()"); await p.click("#sample"); await p.click("#smooth"); await p.click("#print-preview");
await p.until("!document.getElementById('comparison').hidden"); await pause(1500);
writeFileSync(process.argv[2], Buffer.from((await p.send("Page.captureScreenshot", { format: "png" })).data, "base64")); await p.close();
