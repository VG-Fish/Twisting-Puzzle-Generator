import { spawn } from "node:child_process"; import { mkdtempSync, writeFileSync } from "node:fs"; import { setTimeout as wait } from "node:timers/promises";
const [app, S] = process.argv.slice(2), port = 7863, data = mkdtempSync(`${S}/ui-`);
const server = spawn(`${app}/.venv/bin/python`, ["-m","server.release","--hosted","--port",port,"--data",`${data}/w`], { cwd: app, stdio: "inherit" });
const chrome = spawn("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", ["--headless=new","--remote-debugging-port=9333",`--user-data-dir=${data}/c`,"--window-size=1200,1500","--no-first-run","about:blank"], { stdio: "ignore" });
const end = setTimeout; let done = false; const guard = wait(55000, null, { ref: false }).then(() => { if (!done) { console.log("timed out"); server.kill(); chrome.kill(); process.exit(1); } });
try {
  let page; for (let i = 0; i < 60 && !page; i++) { await wait(300); try { await fetch(`http://127.0.0.1:${port}/`); page = (await (await fetch("http://127.0.0.1:9333/json")).json()).find((t) => t.type === "page"); } catch {} }
  const ws = new WebSocket(page.webSocketDebuggerUrl); await new Promise((r) => ws.onopen = r);
  let id = 0; const open = new Map(), errors = [];
  ws.onmessage = ({ data }) => { const m = JSON.parse(data); if (m.id) open.get(m.id)(m.result); else if (m.method === "Runtime.exceptionThrown") errors.push(m.params.exceptionDetails.exception?.description ?? m.params.exceptionDetails.text); else if (m.method === "Log.entryAdded" && m.params.entry.level === "error") errors.push(m.params.entry.text + " " + (m.params.entry.url ?? "")); };
  const send = (method, params = {}) => new Promise((r) => { open.set(++id, r); ws.send(JSON.stringify({ id, method, params })); });
  const js = async (expression) => (await send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true })).result?.value;
  const until = async (e, n = 100) => { for (let i = 0; i < n; i++) { if (await js(e)) return true; await wait(200); } return false; };
  const shot = async (n) => writeFileSync(`${S}/${n}.png`, Buffer.from((await send("Page.captureScreenshot")).data, "base64"));
  await send("Runtime.enable"); await send("Log.enable"); await send("Page.enable");
  await send("Page.navigate", { url: `http://127.0.0.1:${port}/` });
  console.log("privacy note shown:", await until(`document.getElementById("privacy")?.hidden === false`));
  await js(`document.getElementById("example").click()`);
  console.log("crops ready:", await until(`!document.getElementById("make").disabled`));
  await js(`document.getElementById("make").click()`);
  console.log("3D preview ready:", await until(`!document.getElementById("model").hidden && !document.getElementById("angle").disabled`), "|", await js(`document.getElementById("model-status").textContent`));
  await wait(800); await shot("ui-a"); await js(`document.getElementById("b").click()`); await wait(1200); await shot("ui-b");
  await send("Page.navigate", { url: `http://127.0.0.1:${port}/play/` }); await wait(5000); await shot("ui-play");
  console.log("play text:", (await js(`document.body.innerText`)).replace(/\s+/g, " ").slice(0, 300)); console.log("page errors:", errors);
} finally { done = true; server.kill(); chrome.kill(); }
process.exit(0);
