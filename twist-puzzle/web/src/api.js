import { target } from "./dom.js";

// The hosted app keeps each visitor's workspace in a cookie that scripts can't read. Inside the frame on huggingface.co,
// browsers can drop it. Only then is its token kept here and sent with every request. It is empty while the cookie works.
const HEADER = "x-workspace", KEY = "workspace", MARK = `&${KEY}=`;
let token = "", stored = true;

function keep(next) {
  token = next;
  try {
    if (token) sessionStorage.setItem(KEY, token);
    else sessionStorage.removeItem(KEY);
    stored = true;
  } catch { stored = false; }
}

// With storage blocked too, links between our pages carry the token after the #, which browsers never send.
document.addEventListener("click", (event) => {
  const link = target(event).closest("a");
  if (!link || !token || stored || link.origin !== location.origin || link.pathname.startsWith("/api/")) return;
  if (link.hash && link.pathname === location.pathname) return; // stays on this page
  link.hash = link.hash.split(MARK)[0] + MARK + token;
});

function takeFromAddress() {
  const [hash, found = ""] = location.hash.split(MARK);
  if (found) history.replaceState(history.state, "", location.pathname + location.search + (hash.length > 1 ? hash : ""));
  return found;
}
window.addEventListener("hashchange", takeFromAddress);

const linked = takeFromAddress();
// Believe only our own pages: a link from elsewhere could send the visitor's pictures to somebody else's workspace.
if (linked && document.referrer.startsWith(`${location.origin}/`)) keep(linked);
else try { token = sessionStorage.getItem(KEY) ?? ""; } catch { stored = false; }

// The server names the token only when the cookie didn't bring it. The first time, ask again to see if the cookie stuck.
async function settle(told) {
  if (told && !token) {
    const again = await fetch("/api/release", { headers: { [HEADER]: told } }).catch(() => null);
    if (again?.ok && !again.headers.has(HEADER)) told = "";
  }
  keep(told);
}

// The address of a picture or download, for `src` and `href`. They can't send a header, so the token goes in the address.
export function url(path) {
  return `/api/${path}${token && `${path.includes("?") ? "&" : "?"}${KEY}=${token}`}`;
}

// Ask the local server for something. Errors carry its plain-language explanation. A file is sent as it is.
export async function ask(method, path, body, signal) {
  let answer;
  const file = body instanceof Blob;
  try {
    for (let tries = 1; ; tries += 1) {
      answer = await fetch(`/api/${path}`, {
        method, signal, headers: { ...(body && { "content-type": file ? "application/octet-stream" : "application/json" }), ...(token && { [HEADER]: token }) },
        body: file ? body : body && JSON.stringify(body),
      });
      if (answer.status !== 503 || tries === 3) break;
      await new Promise((done) => setTimeout(done, 1000 + 2000 * Math.random())); // Busy with other visitors, who wait too.
    }
  } catch (error) {
    if (error.name === "AbortError") throw error;
    throw new Error("The server has stopped. Start it again, then reload this page.");
  }
  if (!answer.ok) {
    const { detail } = await answer.json().catch(() => ({}));
    throw new Error(typeof detail === "string" ? detail : `The server couldn't do that (error ${answer.status}).`);
  }
  if (path === "release") await settle(answer.headers.get(HEADER) ?? "");
  return answer.headers.get("content-type").includes("json") ? answer.json() : answer.arrayBuffer();
}
