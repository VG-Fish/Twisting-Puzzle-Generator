const { openChrome, pause } = await import("../../web/tests/chrome.js");
const page = await openChrome("http://localhost:8793/", 390, 664, { ready: "!document.getElementById('hero').hidden" });
await page.send("Emulation.setCPUThrottlingRate", { rate: 6 });
await page.send("Page.addScriptToEvaluateOnNewDocument", { source: `window.long=[]; new PerformanceObserver(l=>l.getEntries().forEach(e=>long.push([Math.round(e.startTime),Math.round(e.duration)]))).observe({type:"longtask",buffered:true}); window.frames=0; window.shownAt=0; (function f(){ if(!document.getElementById("hero")?.hidden && document.getElementById("hero")){ shownAt ||= performance.now(); if (+document.getElementById("hero-angle").value>0 && +document.getElementById("hero-angle").value<90) frames++; } requestAnimationFrame(f)})();` });
await page.send("Page.reload"); await pause(7000);
console.log("6x slower phone:", await page.run("JSON.stringify({shownAt:Math.round(shownAt),frames,long})")); await page.close();
