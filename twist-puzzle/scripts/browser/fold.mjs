const { openChrome, pause } = await import("../../web/tests/chrome.js");
for (const [w,h] of [[390,664],[320,568],[1226,680],[844,390],[768,1024],[412,730]]) {
  const page = await openChrome("http://localhost:8793/", w, h, { ready: "!document.getElementById('hero').hidden", flags: ["--force-prefers-reduced-motion"] });
  await page.send("Emulation.setDeviceMetricsOverride", { width: w, height: h, deviceScaleFactor: 2, mobile: w < 1000 }); await pause(500);
  console.log(w,h, await page.run(`JSON.stringify(["#hero .preview-stage","#hero-angle","#summer","#files"].map(q=>{const r=document.querySelector(q).getBoundingClientRect();return [q,Math.round(r.top),Math.round(r.bottom)]}))`));
  await page.close(); }
