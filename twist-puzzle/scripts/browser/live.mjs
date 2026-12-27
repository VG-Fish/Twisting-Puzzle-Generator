const { openChrome, pause } = await import("../../web/tests/chrome.js");
const p = await openChrome("https://vg-fishy-twisting-squares.hf.space/", 390, 664, { ready: "!document.getElementById('hero').hidden" });
await pause(4000);
console.log(await p.run(`(() => { const n=performance.getEntriesByType("navigation")[0], r=performance.getEntriesByType("resource"); return JSON.stringify({ttfb:n.responseStart|0,dom:n.domContentLoadedEventEnd|0,fcp:performance.getEntriesByName("first-contentful-paint")[0]?.startTime|0,total:(r.reduce((a,x)=>a+x.transferSize,n.transferSize)/1024|0)+" kB",big:r.map(x=>[x.name.split("/").pop().slice(0,40),x.transferSize/1024|0,x.startTime|0,x.responseEnd|0]).sort((a,b)=>b[1]-a[1]).slice(0,9)},null,1)})()`)); console.log(p.errors); await p.close();
