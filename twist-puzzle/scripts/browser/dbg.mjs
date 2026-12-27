const { openChrome, pause } = await import("../../web/tests/chrome.js");
const p = await openChrome("http://localhost:8793/", 390, 664, { ready: "!document.getElementById('example').disabled" });
await p.click("#example"); await p.until("!document.getElementById('make').disabled"); await p.click("#make"); await p.until("!document.getElementById('preview').hidden");
await p.click("#print-link"); await p.run("document.querySelectorAll('#printer-options button')[1].click()"); await p.click("#sample"); await p.click("#print-preview");
await p.until("!document.getElementById('comparison').hidden"); await pause(500);
const st=()=>p.run("JSON.stringify([document.getElementById('smooth').checked, document.getElementById('comparison').hidden, document.getElementById('print-status').textContent, document.getElementById('print-preview').disabled, document.getElementById('comparison-views').querySelectorAll('img')[1]?.src.length])");
console.log(await st()); await p.click("#smooth"); await pause(100); console.log(await st()); await pause(4000); console.log(await st(), p.errors); await p.close();
