import { work } from "../../workdir.mjs";
import { openChrome, pause } from "../../../web/tests/chrome.js";
export { pause };
export const S = work("play"); work("play/shots");
export async function phone(address, w, h, { touch = true, flags, ready = "document.querySelectorAll('.tray-slot').length === 16", dpr = 2 } = {}) {
  const page = await openChrome(address, w, h, { flags, ready });
  await page.send("Emulation.setDeviceMetricsOverride", { width: w, height: h, deviceScaleFactor: dpr, mobile: touch });
  if (touch) await page.send("Emulation.setTouchEmulationEnabled", { enabled: true, maxTouchPoints: 5 });
  if (touch) await page.send("Emulation.setEmitTouchEventsForMouse", { enabled: false });
  await pause(500);
  const at = (type, x, y) => page.send("Input.dispatchTouchEvent", { type, touchPoints: type === "touchEnd" ? [] : [{ x, y }] });
  page.tap = async (x, y) => { await at("touchStart", x, y); await at("touchEnd"); await pause(80); };
  page.swipe = async (x, y, x2, y2, hold) => { await at("touchStart", x, y);
    for (let n = 1; n <= 12; n++) { await at("touchMove", x + (x2 - x) * n / 12, y + (y2 - y) * n / 12); await pause(16); }
    if (hold) await hold(); await at("touchEnd"); await pause(120); };
  page.mid = (pick, n = 0) => page.run(`(() => { const r = document.querySelectorAll(${JSON.stringify(pick)})[${n}].getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; })()`);
  page.text = (id) => page.run(`document.getElementById(${JSON.stringify(id)}).textContent`);
  return page;
}
