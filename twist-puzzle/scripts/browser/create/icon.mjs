import { work } from "../../workdir.mjs";
import { openChrome, pause } from "../../../web/tests/chrome.js";
const p = await openChrome(new URL("icon.html", import.meta.url).href, 220, 180, { ready: "document.images[1]?.naturalWidth" });
for (const value of ["light", "dark"]) { await p.send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value }] }); await p.run(`document.body.style.background = "${value === "dark" ? "#333" : "#fff"}"`);
  await p.send("Page.reload"); await pause(400); await p.run(`document.body.style.background = "${value === "dark" ? "#333" : "#fff"}"`); await pause(200); await p.picture(`${work("create/shots")}/icon-${value}.png`); }
await p.close();
