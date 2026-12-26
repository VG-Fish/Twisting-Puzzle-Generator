// Drives a real, invisible Chrome with a throwaway profile, using nothing but Node.
import { spawn } from "node:child_process";
import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const CHROME = process.env.CHROME ?? "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";

export async function openChrome(address, width = 1280, height = 860, options = {}) {
  const profile = mkdtempSync(join(tmpdir(), "twist-chrome-"));
  const graphics = process.platform === "linux" ? ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"] : [];
  const chrome = spawn(CHROME, ["--headless=new", ...graphics, `--user-data-dir=${profile}`, "--remote-debugging-port=0", "--no-first-run",
    "--no-default-browser-check", "--disable-background-networking", ...(options.flags ?? []), "--hide-scrollbars", `--window-size=${width},${height}`, "about:blank"],
    { stdio: ["ignore", "ignore", "pipe"] });
  const port = await new Promise((done, fail) => {
    let text = "";
    chrome.stderr.on("data", (more) => {
      text += more;
      const found = /DevTools listening on ws:\/\/[^:]+:(\d+)/.exec(text);
      if (found) done(found[1]);
    });
    chrome.on("exit", () => fail(new Error(`Chrome didn't start: ${text.slice(0, 400)}`)));
  });
  const pages = await (await fetch(`http://127.0.0.1:${port}/json`)).json();
  const socket = new WebSocket(pages.find((page) => page.type === "page").webSocketDebuggerUrl);
  await new Promise((done) => { socket.onopen = done; });

  let count = 0;
  const waiting = new Map(), errors = [], requests = [];
  socket.onmessage = ({ data }) => {
    const { id, method, params, result, error } = JSON.parse(data);
    if (id) {
      const { done, fail } = waiting.get(id);
      waiting.delete(id);
      if (error) fail(new Error(error.message));
      else done(result);
    } else if (method === "Runtime.exceptionThrown") {
      errors.push(params.exceptionDetails.exception?.description ?? params.exceptionDetails.text);
    } else if (method === "Runtime.consoleAPICalled" && ["error", "warning"].includes(params.type)) {
      errors.push(params.args.map((arg) => arg.value ?? arg.description).join(" "));
    } else if (method === "Network.requestWillBeSent") {
      requests.push(params.request.url);
    }
  };
  const send = (method, params = {}) => new Promise((done, fail) => {
    waiting.set(++count, { done, fail });
    socket.send(JSON.stringify({ id: count, method, params }));
  });

  const page = {
    errors, requests, send,
    async run(code) {
      const { result, exceptionDetails } = await send("Runtime.evaluate", { expression: code, awaitPromise: true, returnByValue: true });
      if (exceptionDetails) throw new Error(exceptionDetails.exception?.description ?? exceptionDetails.text);
      return result.value;
    },
    async until(code, what = code, seconds = 20) {
      const end = Date.now() + seconds * 1000;
      while (Date.now() < end) {
        if (await page.run(`Boolean(${code})`)) return;
        await pause(50);
      }
      throw new Error(`Gave up waiting for: ${what}. Notice: ${await page.run("(document.getElementById('notice') ?? document.getElementById('status'))?.textContent")}`);
    },
    // Type into a box the way a person would, so the page hears about it.
    type: (id, value) => page.run(`(() => { const box = document.getElementById(${JSON.stringify(id)});
      box.value = ${JSON.stringify(String(value))};
      for (const kind of box.tagName === "SELECT" ? ["input", "change"] : ["input"]) box.dispatchEvent(new Event(kind, { bubbles: true })); })()`),
    // Pick a file, as the person would in the file window.
    async file(id, path) {
      const { result } = await send("Runtime.evaluate", { expression: `document.getElementById(${JSON.stringify(id)})` });
      await send("DOM.setFileInputFiles", { files: [path], objectId: result.objectId });
    },
    async key(key) {
      const code = key === "Enter" ? "Enter" : "Key" + key.toUpperCase();
      const windowsVirtualKeyCode = key === "Enter" ? 13 : key.toUpperCase().charCodeAt(0);
      const text = key === "Enter" ? "\r" : key;
      await send("Input.dispatchKeyEvent", { type: "keyDown", key, code, windowsVirtualKeyCode, text, unmodifiedText: text });
      await send("Input.dispatchKeyEvent", { type: "keyUp", key, code, windowsVirtualKeyCode });
    },
    click: (pick) => page.run(`document.querySelector(${JSON.stringify(pick)}).click()`),
    async picture(file) {
      const { data } = await send("Page.captureScreenshot", { format: "png" });
      writeFileSync(file, Buffer.from(data, "base64"));
    },
    async drag(x, y, dx, dy) {
      const mouse = (type, px, py, buttons) => send("Input.dispatchMouseEvent", { type, x: px, y: py, button: "left", buttons, clickCount: 1 });
      await mouse("mousePressed", x, y, 1);
      for (let n = 1; n <= 8; n += 1) await mouse("mouseMoved", x + (dx * n) / 8, y + (dy * n) / 8, 1);
      await mouse("mouseReleased", x + dx, y + dy, 0);
    },
    async size(w, h) {
      await send("Emulation.setDeviceMetricsOverride", { width: w, height: h, deviceScaleFactor: 1, mobile: false });
    },
    async close() {
      const gone = new Promise((done) => chrome.once("exit", done));
      socket.close();
      chrome.stderr.destroy(); // a helper process can hold this open long after Chrome has gone
      chrome.kill();
      await gone;
      rmSync(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 100 });
    },
  };
  try {
    await send("Runtime.enable");
    await send("Page.enable");
    await send("Network.enable");
    await page.size(width, height);
    await send("Page.navigate", { url: address });
    await page.until(options.ready ?? "window.viewer?.puzzle && document.getElementById('notice').textContent === ''", "the page to load");
  } catch (error) {
    await page.close(); // or this Chrome would keep running, and the test with it
    throw error;
  }
  return page;
}

export const pause = (ms) => new Promise((done) => setTimeout(done, ms));
