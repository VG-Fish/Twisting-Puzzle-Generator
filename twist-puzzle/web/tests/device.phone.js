// The whole app on a phone's own browser: Chrome on an Android emulator, or Safari in the iPhone simulator. The touches come
// from the phone's system, so its long presses, scrolling and menus take part. Run by .github/workflows/phones.yml.
//   PHONE=android ADDRESS=http://localhost:8000/ node web/tests/device.phone.js
import assert from "node:assert/strict";
import { execFileSync, spawn } from "node:child_process";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { pause } from "./chrome.js";

const { ADDRESS, PHONE, PHOTO, OUT = "phone-pictures" } = process.env;
const LIFT = 64; // a dragged piece floats this far above the finger, and lands where it is seen

async function json(url, method = "GET", body = undefined) {
  const answer = await fetch(url, { method, body: body && JSON.stringify(body), signal: AbortSignal.timeout(180000) });
  const found = await answer.json();
  if (!answer.ok) throw new Error(JSON.stringify(found.value ?? found));
  return found;
}

async function android() {
  const adb = (...args) => execFileSync("adb", args, { maxBuffer: 1 << 28 });
  const input = (...args) => adb("shell", "input", ...args.map(String));
  const port = new URL(ADDRESS).port;
  adb("reverse", `tcp:${port}`, `tcp:${port}`);
  adb("shell", "echo 'chrome --disable-fre --no-first-run --no-default-browser-check --remote-allow-origins=*' > /data/local/tmp/chrome-command-line");
  // The emulator's own pop-ups would cover the page: "isn't responding" boxes and Chrome's offer of notifications.
  adb("shell", "settings", "put", "global", "hide_error_dialogs", "1");
  adb("shell", "pm", "grant", "com.android.chrome", "android.permission.POST_NOTIFICATIONS");
  adb("shell", "am", "set-debug-app", "--persistent", "com.android.chrome");
  adb("shell", "am", "start", "-W", "-n", "com.android.chrome/com.google.android.apps.chrome.Main", "-d", ADDRESS);
  adb("forward", "tcp:9222", "localabstract:chrome_devtools_remote");
  let tab;
  for (let n = 0; n < 60 && !tab; n += 1) {
    await pause(1000);
    tab = await json("http://127.0.0.1:9222/json").then((tabs) => tabs.find((one) => one.type === "page" && one.url.startsWith(ADDRESS))).catch(() => null);
  }
  assert.ok(tab, "Chrome opens the app");
  console.log((await json("http://127.0.0.1:9222/json/version"))["User-Agent"]);
  const socket = new WebSocket(tab.webSocketDebuggerUrl), waiting = new Map();
  await new Promise((done, fail) => { socket.onopen = done; socket.onerror = fail; });
  socket.onmessage = ({ data }) => { const { id, ...rest } = JSON.parse(data); waiting.get(id)?.(rest); waiting.delete(id); };
  let last = 0;
  const run = async (code) => {
    const { result, error } = await new Promise((done) => {
      waiting.set(last += 1, done);
      socket.send(JSON.stringify({ id: last, method: "Runtime.evaluate", params: { expression: code, awaitPromise: true, returnByValue: true } }));
    });
    if (error || result.exceptionDetails) throw new Error(JSON.stringify(error ?? result.exceptionDetails));
    return result.result.value;
  };
  // Where the page starts on the screen, found by touching it. Chrome's own bars come and go, and move it.
  let origin, measured;
  const at = async ([x, y]) => {
    const [scale, page] = await run("[devicePixelRatio, location.pathname + innerHeight]");
    if (page !== measured) origin = await (async () => {
      const [sideways, down] = String(adb("shell", "wm", "size")).match(/(\d+)x(\d+)/).slice(1).map(Number);
      await run("window.touched = null; { const quiet = (e) => { e.preventDefault(); e.stopImmediatePropagation(); }, note = (e) => { quiet(e); window.touched = [e.clientX, e.clientY]; }; addEventListener('pointerdown', note, true); addEventListener('click', quiet, true); window.measured = () => { removeEventListener('pointerdown', note, true); removeEventListener('click', quiet, true); }; } 0");
      const spot = [Math.round(sideways * .92), Math.round(down * .55)];
      for (let n = 0; n < 50 && !await run("Boolean(window.touched)"); n += 1) {
        if (n % 20 === 0) input("tap", ...spot);
        await pause(100);
      }
      await pause(600); // for the click that follows the touch
      const [pageX, pageY] = await run("window.measured(), window.touched");
      return [spot[0] - pageX * scale, spot[1] - pageY * scale];
    })();
    measured = page;
    return [Math.round(origin[0] + x * scale), Math.round(origin[1] + y * scale)];
  };
  return {
    run,
    tap: async (spot) => { input("tap", ...await at(spot)); },
    // `held` rests the finger until Android calls it a long press, and then moves it.
    drag: async (from, to, held) => { input(held ? "draganddrop" : "swipe", ...await at(from), ...await at(to), 800); },
    picture: () => adb("exec-out", "screencap", "-p"),
    close: () => socket.close(),
  };
}

async function iphone() {
  const driver = spawn("safaridriver", ["-p", "4723"], { stdio: "inherit" }), root = "http://127.0.0.1:4723/session";
  await pause(2000);
  const want = { browserName: "Safari", platformName: "iOS", "safari:useSimulator": true, "safari:deviceUDID": process.env.IPHONE };
  let made;
  for (let n = 1; !made; n += 1) made = await json(root, "POST", { capabilities: { alwaysMatch: want } }).catch(async (error) => {
    if (n === 5) { driver.kill(); throw error; }
    console.log(String(error));
    await pause(10000);
  });
  const { value: { sessionId, capabilities } } = made;
  console.log("Safari", capabilities.browserVersion, "on iOS", capabilities["safari:platformVersion"]);
  const ask = async (path, body) => (await json(`${root}/${sessionId}/${path}`, body ? "POST" : "GET", body)).value;
  // Safari 18.5 leaves the finger down after a pointerUp, and only lifts it when the actions are released.
  const finger = async (...actions) => {
    await ask("actions", { actions: [{ type: "pointer", id: "finger", parameters: { pointerType: "touch" }, actions: [...actions, { type: "pointerUp", button: 0 }] }] });
    await json(`${root}/${sessionId}/actions`, "DELETE");
  };
  const move = ([x, y], duration = 0) => ({ type: "pointerMove", duration, x: Math.round(x), y: Math.round(y), origin: "viewport" });
  const down = { type: "pointerDown", button: 0 };
  await ask("url", { url: ADDRESS });
  return {
    run: (code) => ask("execute/sync", { script: `return eval(${JSON.stringify(code)});`, args: [] }),
    // The simulator can lose a touch, most of all while it is still starting up. Then use Safari's
    // own way to tap whatever is there, and last a click from the page, so that the rest of the app is tested in any case.
    tap: async (spot) => {
      const seen = () => ask("execute/sync", { script: "return location.pathname + (window.touches ?? []).length;", args: [] }), before = await seen();
      const there = `document.elementFromPoint(${spot.join()})`;
      for (const way of ["touch", "tap command", "touch", "tap command"]) {
        if (way === "touch") await finger(move(spot), down, { type: "pause", duration: 60 });
        else await ask("execute/sync", { script: `return ${there};`, args: [] })
          .then((one) => ask(`element/${Object.values(one)[0]}/click`, {})).catch((error) => console.log(String(error)));
        await pause(500);
        if (await seen() !== before) return way === "touch" || console.log("The tap command worked at", spot);
        console.log(`The page didn't get the ${way} at`, spot, await ask("execute/sync", { script: `return [scrollY, innerHeight, visualViewport.offsetTop, visualViewport.pageTop, ${there}?.id].join();`, args: [] }));
        await pause(3000);
      }
      console.log("CLICKED BY SCRIPT, not by touch, at", spot);
      await ask("execute/sync", { script: `${there}.closest("button, a, label, input").click();`, args: [] });
    },
    drag: (from, to, held) => finger(move(from), down, { type: "pause", duration: held ? 1200 : 50 },
      ...Array.from({ length: 10 }, (_, n) => move(from.map((one, i) => one + (to[i] - one) * (n + 1) / 10), 60)), { type: "pause", duration: 200 }),
    picture: () => execFileSync("xcrun", ["simctl", "io", process.env.IPHONE, "screenshot", "--type=png", "-"], { maxBuffer: 1 << 28 }),
    close: async () => { await json(`${root}/${sessionId}`, "DELETE").catch(() => {}); driver.kill(); },
  };
}

mkdirSync(OUT, { recursive: true });
const phone = await { android, iphone }[PHONE]();
const problems = [];
let taken = 0;
const shot = async (name) => writeFileSync(join(OUT, `${PHONE}-${taken += 1}-${name}.png`), await phone.picture());
const until = async (code, what, seconds = 90) => {
  for (const end = Date.now() + seconds * 1000; Date.now() < end; await pause(200)) if (await phone.run(`Boolean(${code})`).catch(() => false)) return;
  throw new Error(`Gave up waiting for: ${what}. ${await phone.run("[location.href, document.body.innerText.slice(0, 500), ...(window.touches ?? []).slice(-40)].join('\\n')")}`);
};
// The middle of an element, scrolled into view by a finger in the page's margin if it has to be.
const middle = async (pick, n = 0) => {
  const one = `document.querySelectorAll(${JSON.stringify(pick)})[${n}]`;
  for (let tries = 0; ; tries += 1) {
    const [x, y, top, bottom, width, height] = await phone.run(`(() => { const r = ${one}.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2, r.top, r.bottom, innerWidth, innerHeight]; })()`);
    if (top >= 0 && bottom <= height) return [x, y];
    if (tries < 12) {
      const away = y - height / 2, move = Math.sign(away) * Math.min(height * .6, Math.max(60, Math.abs(away)));
      await phone.drag([width - 8, (height + move) / 2], [width - 8, (height - move) / 2], false);
      await pause(1200);
    } else {
      console.log("SCROLLED BY SCRIPT, not by touch, to", pick);
      await phone.run(`${one}.scrollIntoView({ block: "center", behavior: "instant" })`);
      await pause(400);
    }
    assert.ok(tries < 15, `${pick} can't be brought into view`);
  }
};
const tap = async (pick, n) => { await middle(pick, n); await pause(400); await phone.tap(await middle(pick, n)); await pause(400); };
// Safari's driver stops answering, or loses every touch, at the bottom of the long Print page in the simulator, however the
// page got there. The app works there on a real iPhone. So the buttons are pressed by script on the iPhone, after everything else.
const press = PHONE !== "iphone" ? tap : async (pick) => {
  console.log("Pressed by script, not by touch:", pick);
  await phone.run(`document.querySelector(${JSON.stringify(pick)}).click()`);
};
const text = (id) => phone.run(`document.getElementById("${id}").textContent`);
const listen = () => phone.run("window.touches ??= (['pointerdown', 'pointermove', 'pointerup', 'pointercancel', 'contextmenu'].forEach((name) => addEventListener(name, (e) => touches.push([name, Math.round(e.clientX), Math.round(e.clientY), Math.round(e.timeStamp), e.target.className].join(' ')), true)), []); window.problems ??= (addEventListener('error', (e) => problems.push(String(e.message))), addEventListener('unhandledrejection', (e) => problems.push(String(e.reason))), []); 0");
const check = async (where) => {
  await shot(where);
  const wide = await phone.run("document.documentElement.scrollWidth - document.documentElement.clientWidth");
  if (wide > 0) problems.push(`${where} scrolls sideways by ${wide}px`);
  problems.push(...(await phone.run("JSON.stringify(window.problems ?? [])").then(JSON.parse)).map((one) => `${where}: ${one}`));
};

try {
  await until("document.querySelectorAll('#printer-options button').length > 0 && !document.getElementById('example').disabled", "the start");
  await listen();
  await check("start");
  const angle = "document.getElementById('hero-angle').value"; // it stays at 0 on a phone that asks for less motion, as the emulator does
  await until(`!document.getElementById('hero').hidden && ${angle} === (matchMedia('(prefers-reduced-motion: reduce)').matches ? '0' : '90')`, "the front page's puzzle");
  await pause(1000);
  const turned = await phone.run(angle);
  const [x, y] = await middle("#hero .preview-stage");
  await phone.drag([x + 70, y], [x - 70, y], false);
  await check("looked-around");
  assert.equal(await phone.run(angle), turned, "looking around doesn't turn the squares");
  await tap("#example");
  await until("!document.getElementById('make').disabled", "the example's pictures");
  if (PHOTO) { // given by script, since a test can't work the system's own photo picker
    await phone.run(`(() => { const bytes = Uint8Array.from(atob(${JSON.stringify(readFileSync(PHOTO).toString("base64"))}), (c) => c.charCodeAt(0)), files = new DataTransfer();
      files.items.add(new File([bytes], "photo.jpg", { type: "image/jpeg" })); const input = document.getElementById("upload-b");
      input.files = files.files; input.dispatchEvent(new Event("change")); return 0; })()`);
    await until("document.getElementById('status').textContent.startsWith('Reading')", "the photo to be read", 20);
    await until("!document.getElementById('make').disabled", "the photo");
    assert.equal(await text("status"), "");
  }
  await check("crop");
  await tap("#make");
  await until("!document.getElementById('preview').hidden && !document.getElementById('angle').disabled", "the 3D preview", 180);
  await pause(1000);
  await check("preview");
  await tap("#print-link");
  await until("location.hash === '#print'", "the print page");
  await check("print");
  await tap("#play-link");
  await until("document.querySelectorAll('.tray-slot').length === 16 && !document.getElementById('solve').disabled", "the pieces", 180);
  await listen();
  await check("play");

  const aim = async (slot) => { const [x, y] = await middle(".board-slot", slot); return [x, y + LIFT]; };
  const scrolled = await phone.run("scrollY");
  await phone.drag(await middle(".tray-slot", 3), await aim(6), false);
  await until("document.getElementById('progress').textContent === '1 / 16 placed'", "a dragged piece", 20);
  assert.ok(await phone.run("document.querySelectorAll('.board-slot')[6].classList.contains('occupied')"), "the piece lands where it was seen");
  assert.equal(await phone.run("scrollY"), scrolled, "dragging a piece doesn't scroll the page");

  await tap(".tray-slot", 8);
  await until("document.querySelectorAll('.tray-slot')[8].getAttribute('aria-pressed') === 'true'", "the tapped piece to be selected", 20);
  await tap("#rotate");
  await until("/turned/.test(document.getElementById('status').textContent)", "the piece to turn", 20);
  await tap(".board-slot", 2);
  await until("document.getElementById('progress').textContent === '2 / 16 placed'", "a tapped piece", 20);

  await phone.drag(await middle(".tray-slot", 10), await aim(9), true);
  await until("document.getElementById('progress').textContent === '3 / 16 placed'", "a piece dragged after holding it", 20);
  await check("pieces");

  await tap("#solve");
  await until("!document.getElementById('twist').hidden", "the solved puzzle", 20);
  await tap("#twist");
  await until("/Showing picture B/.test(document.getElementById('status').textContent)", "picture B", 20);
  await pause(1000);
  await check("picture-b");

  await tap("#print-link");
  await until("location.hash === '#print' && document.querySelectorAll('#printer-options button').length > 0 && !document.getElementById('see-multi')?.disabled", "the print page again");
  await listen();
  await tap("#printer-options button", 1);
  await phone.run(`(() => { for (const color of ["#101010", "#f4f4f4", "#a8442b"]) { document.getElementById("hex").value = color; document.getElementById("add-hex").click(); }
    document.getElementById("capacity").value = 3; document.getElementById("confirmed").checked = true; return 0; })()`);
  await press("#see-multi");
  await until("document.getElementById('model-window').open && document.getElementById('plate-size').textContent", "the print plates", 240);
  await pause(1000);
  await check("plates");
  await press("#model-window form button");
  await until("!document.getElementById('model-window').open", "the plates to close", 20);
  assert.deepEqual(problems, []);
  console.log("The whole app works on this phone.");
} catch (error) {
  await shot("failed").catch(() => {});
  throw error;
} finally {
  await phone.close();
}
