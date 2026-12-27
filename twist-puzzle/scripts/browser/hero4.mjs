import { writeFileSync } from "node:fs";
const { openChrome, pause } = await import("../../web/tests/chrome.js");
for (const [w,h] of [[1226,680],[390,664],[844,390],[320,568],[768,1024],[1920,1080]]) {
  const page = await openChrome("http://localhost:8793/", w, h, { ready: "!document.getElementById('hero').hidden", flags: ["--force-prefers-reduced-motion"] });
  await page.send("Emulation.setDeviceMetricsOverride", { width: w, height: h, deviceScaleFactor: 2, mobile: w < 1000 });
  await pause(1200);
  for (const d of w === 1226 || w === 390 ? [0,45,90] : [0]) {
    await page.run(`(() => { const s=document.getElementById("hero-angle"); s.value=${d}; s.dispatchEvent(new Event("input")); })()`); await pause(300);
    const { data } = await page.send("Page.captureScreenshot", { format: "png", captureBeyondViewport: w < 500 });
    writeFileSync(`${process.argv[2]}/open-${w}-${d}.png`, Buffer.from(data, "base64"));
  }
  if (page.errors.length) console.log(w, page.errors);
  await page.close();
}
