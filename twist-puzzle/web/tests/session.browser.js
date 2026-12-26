// The hosted app in a frame on another site, as on huggingface.co, at phone size.
import assert from "node:assert/strict";
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { createServer, request } from "node:http";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";
import { openChrome, pause } from "./chrome.js";

// Another site's link must not choose the workspace.
const PLANTED = "&workspace=planted";

const port = (server) => /** @type {import("node:net").AddressInfo} */ (server.address()).port;

// localhost shows the outer page and 127.0.0.1 passes everything to the app, so the frame is on another site.
async function serve(dropCookies) {
  const seen = [];
  const server = createServer((from, to) => {
    if (from.url === "/outer") {
      to.setHeader("content-type", "text/html");
      return to.end(`<!doctype html><meta name="viewport" content="width=device-width"><body style="margin:0">
        <iframe style="border:0;display:block;width:100vw;height:100vh" src="http://127.0.0.1:${port(server)}/#create${PLANTED}"></iframe>`);
    }
    if (dropCookies) delete from.headers.cookie;
    const busy = from.url === "/api/catalog" && !seen.some((one) => one.url === from.url); // The page must ask again.
    seen.push({ method: from.method, url: from.url, headers: from.headers });
    if (busy) return to.writeHead(503, { "content-type": "application/json" }).end('{"detail":"Busy"}');
    from.pipe(request(new URL(from.url, process.env.ADDRESS), { method: from.method, headers: from.headers }, (answer) => {
      if (dropCookies) delete answer.headers["set-cookie"];
      to.writeHead(answer.statusCode, answer.headers);
      answer.pipe(to);
    }));
  });
  await new Promise((done) => server.listen(0, () => done()));
  return { server, seen, address: `http://localhost:${port(server)}/outer` };
}

async function visit({ dropCookies = false, blockEverything = false }) {
  const { server, seen, address } = await serve(dropCookies);
  const profile = mkdtempSync(join(tmpdir(), "twist-session-"));
  mkdirSync(join(profile, "Default"));
  writeFileSync(join(profile, "Default", "Preferences"),
    JSON.stringify({ profile: { default_content_setting_values: { cookies: blockEverything ? 2 : 1 } } }));
  // One process for both sites lets the test reach into the frame. Their cookies and storage stay apart.
  const page = await openChrome(address, 390, 844, { ready: "document.querySelector('iframe')",
    flags: [`--user-data-dir=${profile}`, "--disable-site-isolation-trials"] });
  const run = async (code) => {
    const { frameTree } = await page.send("Page.getFrameTree");
    const { executionContextId } = await page.send("Page.createIsolatedWorld", { frameId: frameTree.childFrames[0].frame.id });
    const { result, exceptionDetails } = await page.send("Runtime.evaluate",
      { expression: code, contextId: executionContextId, awaitPromise: true, returnByValue: true });
    if (exceptionDetails) throw new Error(exceptionDetails.exception?.description ?? exceptionDetails.text);
    return result.value;
  };
  const until = async (code, seconds = 60) => {
    for (const end = Date.now() + seconds * 1000; Date.now() < end; await pause(100)) {
      if (await run(`Boolean(${code})`).catch(() => false)) return; // The frame can be between two pages.
    }
    throw new Error(`Gave up waiting for: ${code}. ${await run("location.href + ' ' + document.body.innerText.slice(0, 600)")}`);
  };
  const click = (pick) => run(`document.querySelector(${JSON.stringify(pick)}).click()`);
  const shot = (name) => process.env.OUT && page.picture(join(process.env.OUT, `${name}.png`));
  try {
    await page.send("Emulation.setDeviceMetricsOverride", { width: 390, height: 844, deviceScaleFactor: 2, mobile: true });
    await until("document.querySelectorAll('#printer-options button').length > 0");
    assert.deepEqual(await run("[innerWidth, location.hash]"), [390, "#create"]);
    const storage = await run("(() => { try { return Boolean(sessionStorage); } catch { return false; } })()");
    await click("#example");
    await until("!document.getElementById('make').disabled");
    await click("#make");
    await until("!document.getElementById('angle').disabled && !document.getElementById('preview').hidden");
    await until("document.getElementById('preview-image').naturalWidth > 0");
    await shot("made");
    const file = await run(`fetch(document.getElementById("project-download").href, { credentials: "include" })
      .then(async (answer) => [answer.status, (await answer.text()).slice(0, 2)])`);
    assert.deepEqual(file, [200, "PK"]);
    await click("#play-link");
    await until("document.querySelectorAll('.tray-slot').length === 16");
    await click("#reference");
    await until("document.getElementById('guide-image').naturalWidth > 0");
    await shot("play");
    await run("document.querySelector('#guide form button').click()");
    assert.equal(await run("location.href.includes('workspace')"), false);
    await click("a[href='/']");
    await until("document.getElementById('preview') && !document.getElementById('preview').hidden");
    assert.equal(await run("location.href.includes('workspace')"), false);
    await until("!document.getElementById('angle').disabled");
    assert.deepEqual(page.errors, []);
    return { seen, storage };
  } finally {
    await page.close();
    server.closeAllConnections();
    server.close();
    rmSync(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 100 });
  }
}

const api = (seen) => seen.filter((one) => one.url.startsWith("/api/"));
const pages = (seen) => seen.filter((one) => !one.url.startsWith("/api/"));
const inAddress = (seen) => seen.filter((one) => one.url.includes("workspace="));
const tokens = (seen) => new Set(seen.map((one) => one.headers["x-workspace"] ?? new URL(one.url, "http://x").searchParams.get("workspace")).filter(Boolean));

test("a working cookie keeps the token out of addresses", async () => {
  const { seen } = await visit({});
  assert.equal(inAddress(seen).length, 0);
  assert.equal(seen.filter((one) => one.headers["x-workspace"]).length, 1); // the check that the cookie stuck
  assert.ok(api(seen).slice(1).every((one) => one.headers.cookie));
});

for (const { name, how, storage } of [{ name: "cookies dropped", how: { dropCookies: true }, storage: true }, { name: "all site data blocked", how: { blockEverything: true }, storage: false }]) {
  test(`create, play and return with ${name}`, async () => {
    const visited = await visit(how);
    assert.equal(visited.storage, storage);
    const { seen } = visited;
    assert.ok(seen.every((one) => !one.headers.cookie));
    assert.equal(tokens(seen).size, 1); // one workspace for the whole visit, and not the planted one
    assert.equal(api(seen).filter((one) => !tokens([one]).size).length, 1); // only the very first request has none
    assert.ok(inAddress(seen).length > 0 && inAddress(seen).every((one) => one.method === "GET"));
    assert.equal(inAddress(pages(seen)).length, 0);
    assert.ok(seen.every((one) => !one.headers.referer?.includes("workspace")));
  });
}
