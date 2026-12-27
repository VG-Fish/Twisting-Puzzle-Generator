import { writeFileSync } from "node:fs";
const { openChrome, pause } = await import("../../web/tests/chrome.js");
for (const [w,h,flags] of [[1226,680,[]],[390,664,["--force-prefers-reduced-motion"]]]) {
  const page = await openChrome("http://localhost:8791/", w, h, { ready: "!document.getElementById('hero').hidden", flags });
  if (w < 500) await page.send("Emulation.setDeviceMetricsOverride", { width: w, height: h, deviceScaleFactor: 2, mobile: true });
  await pause(300);
  const { data } = await page.send("Page.captureScreenshot", { format: "png", captureBeyondViewport: w < 500 });
  writeFileSync(`${process.argv[2]}/open-${w}.png`, Buffer.from(data, "base64"));
  await pause(8000); console.log(w, await page.run("document.getElementById('hero-angle').value"));
  await page.close();
}
