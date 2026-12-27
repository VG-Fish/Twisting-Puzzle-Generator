import { openChrome, pause } from "../../web/tests/chrome.js";
const [,, address, out, w, h, mobile] = process.argv;
const page = await openChrome(address, +w, +h, { ready: "document.querySelectorAll('#printer-options button').length > 0" });
await page.send("Emulation.setDeviceMetricsOverride", { width:+w, height:+h, deviceScaleFactor: mobile?2:1, mobile: !!mobile });
const full = async (n) => { await pause(700); const height = await page.run("document.documentElement.scrollHeight");
  const { data } = await page.send("Page.captureScreenshot", { format:"png", captureBeyondViewport:true, clip:{x:0,y:0,width:+w,height,scale:1} });
  (await import("node:fs")).writeFileSync(`${out}/${n}-${w}.png`, Buffer.from(data,"base64"));
  console.log(n, w, "height", height, "overflowX", await page.run("document.documentElement.scrollWidth - innerWidth")); };
try {
  await full("1-home");
  await page.click("#example"); await page.until("!document.getElementById('make').disabled"); await full("2-crop");
  await page.click("#make"); await page.until("!document.getElementById('angle').disabled && !document.getElementById('preview').hidden","preview",120);
  await page.type("angle", 40); await full("3-preview");
  await page.run("location.hash='#print'"); await full("4-print");
  await page.run("document.querySelectorAll('#printer-options button')[1].click()"); await page.click("#sample"); await page.click("#print-preview");
  await page.until("!document.getElementById('comparison').hidden","colors",60); await full("5-print-set");
  await page.click("#play-link"); await page.until("document.querySelectorAll('.tray-slot').length === 16"); await full("6-play");
  await page.click("#solve"); await full("7-solved");
  console.log("errors", page.errors);
} finally { await page.close(); }
