import { ask } from "./api.js";

const $ = (id) => document.getElementById(id);
function el(tag, properties = {}, ...children) {
  const node = Object.assign(document.createElement(tag), properties);
  node.append(...children);
  return node;
}
const say = (id, message) => { $(id).textContent = message; };
let active, catalog, viewer, modelReady = false, previewRequest, selectedProfile;
const owned = new Map();
const locked = new Set();
const SHOWN = 12; // printers listed at once
const numeric = ["width", "depth", "height", "nozzle", "layer", "capacity"];
const booleans = ["changer", "confirmed", "sample"];

function nav() {
  const print = location.hash === "#print";
  $("print").hidden = !print;
  $("create").hidden = print;
  (print ? $("print-link") : $("create-link")).setAttribute("aria-current", "page");
  (print ? $("create-link") : $("print-link")).removeAttribute("aria-current");
  if (print && !selectedProfile && catalog) renderPrinters();
}
window.addEventListener("hashchange", nav);

function cropCard(view) {
  const canvas = el("canvas", { width: 500, height: 500 });
  const input = el("input", { type: "file", accept: "image/*", id: `upload-${view}`, className: "file-input" });
  const label = el("label", { htmlFor: input.id, className: "file-button", textContent: `Choose picture ${view.toUpperCase()}` });
  const values = Object.fromEntries([["x", "Horizontal"], ["y", "Vertical"], ["zoom", "Zoom"]].map(([key, title]) => {
    const control = el("input", { type: "range", min: key === "zoom" ? 1 : 0, max: key === "zoom" ? 3 : 1,
      step: .01, value: key === "zoom" ? 1 : .5 });
    return [key, { control, label: el("label", {}, title, control) }];
  }));
  const card = el("section", { className: "crop-pic" }, el("h3", { textContent: `Picture ${view.toUpperCase()}` }),
    canvas, label, input, ...Object.values(values).map((one) => one.label));
  const result = { card, input, img: null, source: null, load };
  $("crop-pair").append(card);

  function draw() {
    const ctx = canvas.getContext("2d");
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    if (!result.img) return;
    const { x, y, zoom } = cropValue(result);
    const { naturalWidth: width, naturalHeight: height } = result.img;
    const side = Math.min(width, height) / zoom;
    ctx.fillStyle = "white";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.drawImage(result.img, (width - side) * x, (height - side) * y, side, side, 0, 0, canvas.width, canvas.height);
  }

  async function load(url, source) {
    const image = new Image();
    image.src = url;
    await image.decode();
    result.img = image;
    result.source = source;
    for (const key of Object.keys(values)) values[key].control.value = key === "zoom" ? 1 : .5;
    draw();
    $("make").disabled = !crops.a.source || !crops.b.source;
  }

  result.values = values;
  for (const { control } of Object.values(values)) control.addEventListener("input", draw);
  input.addEventListener("change", async () => {
    const file = input.files[0];
    if (!file) return;
    label.setAttribute("aria-disabled", "true");
    input.disabled = true;
    $("make").disabled = true;
    say("status", `Reading picture ${view.toUpperCase()}…`);
    try {
      const { name } = await ask("PUT", "release/input", file);
      await load(`/api/release/input/${name}`, name);
      $("attribution").hidden = !Object.values(crops).some((crop) => crop.source?.startsWith("example-"));
      say("status", "");
    } catch (error) { say("status", error.message); }
    finally {
      label.removeAttribute("aria-disabled");
      input.disabled = false;
      input.value = "";
      $("make").disabled = !crops.a.source || !crops.b.source || Object.values(crops).some((crop) => crop.input.disabled);
    }
  });
  return result;
}

function cropValue(crop) {
  return { source: crop.source, ...Object.fromEntries(Object.entries(crop.values).map(([key, value]) => [key, Number(value.control.value)])) };
}

const crops = { a: cropCard("a"), b: cropCard("b") };
$("example").addEventListener("click", async () => {
  $("crop-editor").hidden = false;
  try {
    await Promise.all(Object.entries(crops).map(([view, crop]) => crop.load(`/api/example/${view}`, `example-${view}`)));
    $("attribution").hidden = false;
    $("crop-title").scrollIntoView({ block: "nearest" });
  } catch (error) { say("status", error.message); }
});
$("own").addEventListener("click", () => {
  $("crop-editor").hidden = false;
  crops.a.input.click();
});

async function setProject(next) {
  active = next;
  $("preview").hidden = $("project-download").hidden = !active;
  $("print-empty").hidden = !!active;
  $("play-link").href = active ? "/play/" : "#create";
  for (const id of ["fit", "multi", "print-preview"]) $(id).disabled = !active;
  $("comparison").hidden = true;
  if (!active) return;
  $("project-download").href = `/api/release/project.zip?r=${active.revision}`;
  $("glb").href = `/api/jigsaw/${active.seed}.glb?clearance=true&r=${active.revision}`;
  if (active.print) restore(active.print);
  angle(0);
  await loadPreview();
}

function picture(view) {
  return `/api/candidates/${active.seed}/${view}.png?r=${active.revision}`;
}

function angle(value) {
  $("angle").value = value;
  say("degrees", `${value}°`);
  if (modelReady) viewer.set({ twist: value });
  if (active) {
    const view = value < 45 ? "a" : "b";
    $("preview-image").src = picture(view);
    $("preview-image").alt = `Picture ${view.toUpperCase()}`;
  }
}

async function loadPreview() {
  previewRequest?.abort();
  const request = previewRequest = new AbortController();
  modelReady = false;
  $("preview-image").hidden = false;
  $("model").hidden = $("retry").hidden = true;
  $("angle").disabled = true;
  say("model-status", "Building the 3D preview…");
  try {
    const { Viewer } = await import("./viewer.js");
    viewer ??= new Viewer($("model"));
    const bytes = await ask("POST", `model?r=${active.revision}`, {}, request.signal);
    if (request.signal.aborted) return;
    $("model").hidden = false;
    await viewer.show(bytes, () => !request.signal.aborted);
    if (request.signal.aborted) return;
    modelReady = true;
    viewer.front();
    angle(Number($("angle").value));
    $("preview-image").hidden = true;
    $("angle").disabled = false;
    say("model-status", "");
  } catch (error) {
    if (request.signal.aborted) return;
    $("model").hidden = true;
    $("preview-image").hidden = false;
    $("retry").hidden = false;
    say("model-status", `3D preview unavailable. You can still view both pictures. ${error.message}`);
  }
}
$("retry").addEventListener("click", loadPreview);
$("angle").addEventListener("input", () => angle(Number($("angle").value)));
for (const [id, value] of [["a", 0], ["b", 90]]) $(id).addEventListener("click", () => {
  angle(value);
  if (modelReady) viewer.front();
});

$("make").addEventListener("click", async () => {
  $("make").disabled = true;
  say("status", "Creating your puzzle…");
  try {
    const next = await ask("POST", "release/create", { a: cropValue(crops.a), b: cropValue(crops.b) });
    say("status", "Puzzle created");
    void setProject(next);
    $("preview").scrollIntoView({ behavior: "smooth" });
  } catch (error) { say("status", error.message); }
  finally { $("make").disabled = false; }
});
$("open").addEventListener("change", async () => {
  const file = $("open").files[0];
  if (!file) return;
  say("status", "Opening project…");
  try {
    await setProject(await ask("POST", "release/open", file));
    say("status", "Project opened");
  } catch (error) { say("status", error.message); }
  finally { $("open").value = ""; }
});

const swatch = (color) => {
  const block = el("span", { className: "swatch" });
  block.style.backgroundColor = color;
  return block;
};

function settings() {
  return {
    profile: selectedProfile.id,
    ...Object.fromEntries(numeric.map((id) => [id, $(id).valueAsNumber])),
    ...Object.fromEntries(booleans.map((id) => [id, $(id).checked])),
    owned: [...owned.keys()],
    locked: $("sample").checked ? [] : [...locked],
    override: $("override").value.split(/[\s,]+/).filter(Boolean),
  };
}

function remember() {
  if (!selectedProfile) return;
  try { localStorage.setItem("twisting-printer", JSON.stringify(settings())); }
  catch { /* Browser storage can be unavailable. */ }
}

function restore(saved) {
  const printer = catalog?.printers.find((row) => row.id === saved.profile);
  if (!printer) return;
  choose(printer, saved);
  owned.clear();
  locked.clear();
  for (const code of saved.owned ?? []) owned.set(code, catalog.swatches.find((row) => row.color === code)?.name ?? code);
  for (const code of saved.locked ?? []) locked.add(code);
  $("override").value = (saved.override ?? []).join(", ");
  renderSpools();
}

function renderPrinters() {
  const query = $("search").value.trim().toLowerCase();
  const [generic, ...rest] = catalog.printers;
  const matches = rest.filter((row) => query.split(/\s+/).every((word) => row.name.toLowerCase().includes(word)));
  const more = matches.length - SHOWN;
  say("printer-count", more > 0 ? `${more} more. Type a maker or model to narrow the list.` :
    matches.length ? "" : "No match. Choose the generic setup and enter your printer's usable size.");
  $("printer-options").replaceChildren(...[generic, ...matches.slice(0, SHOWN)].map((printer) => el("button", {
    type: "button", className: printer.id === "generic" ? "primary" : "", textContent: printer.name,
    onclick: () => { choose(printer); edited(); },
  })));
}

function choose(printer, saved) {
  selectedProfile = printer;
  const defaults = { width: printer.width, depth: printer.depth, height: printer.height, nozzle: .4, layer: .2,
    capacity: 1, changer: false, confirmed: false, sample: false };
  for (const id of numeric) $(id).value = saved?.[id] ?? defaults[id];
  for (const id of booleans) $(id).checked = saved?.[id] ?? defaults[id];
  $("printer-fields").hidden = false;
  $("printer-picker").hidden = true;
  say("profile-name", printer.name);
  const note = $("profile-note");
  note.replaceChildren(printer.source ? el("a", { href: printer.source, textContent: printer.revision }) :
    "Estimated setup. Confirm your usable bed and build height before exporting.");
  showCapacity();
}

function showCapacity() {
  const count = Math.min(8, $("capacity").valueAsNumber || 1);
  say("slot-limit", `${owned.size} owned ${owned.size === 1 ? "color" : "colors"} · ${count} usable ${count === 1 ? "slot" : "slots"}`);
}

function renderSpools() {
  $("owned").replaceChildren(...[...owned].map(([code, name]) => el("li", {}, swatch(code), name,
    el("button", { type: "button", textContent: locked.has(code) ? "Unlock" : "Lock", ariaLabel: `Toggle lock for ${name}`,
      ariaPressed: String(locked.has(code)), onclick: () => { if (locked.has(code)) locked.delete(code); else locked.add(code); renderSpools(); edited(); } }),
    el("button", { type: "button", textContent: "×", ariaLabel: `Remove ${name}`,
      onclick: () => { owned.delete(code); locked.delete(code); renderSpools(); edited(); } }),
  )));
  showCapacity();
}

function addColor(code, name = code) {
  code = code.trim().toLowerCase();
  if (!/^#[a-f0-9]{6}$/.test(code)) return say("print-status", "Enter a color such as #a8442b.");
  if (owned.size >= 32 && !owned.has(code)) return say("print-status", "The inventory can hold up to 32 colors.");
  owned.set(code, name);
  renderSpools();
  edited();
}

function edited() {
  $("comparison").hidden = true;
  say("print-status", "");
  remember();
}

$("search").addEventListener("input", renderPrinters);
$("change-printer").addEventListener("click", () => {
  $("printer-picker").hidden = false;
  $("search").focus();
});
$("add-named").addEventListener("click", () => addColor($("named").value, $("named").selectedOptions[0].textContent));
$("add-hex").addEventListener("click", () => addColor($("hex").value));
$("print-form").addEventListener("change", (event) => {
  if (["width", "depth", "height"].includes(event.target.id)) $("confirmed").checked = false;
  if (selectedProfile && event.target.id === "changer") {
    if ($("changer").checked && $("capacity").valueAsNumber === 1) $("capacity").value = selectedProfile.changer;
    else if (!$("changer").checked && $("capacity").valueAsNumber === selectedProfile.changer) $("capacity").value = 1;
  }
  showCapacity();
  edited();
});

function showPrint(result) {
  $("selected").replaceChildren(...result.slots.map((color, i) => el("li", {}, swatch(color), `Slot ${i + 1} · ${owned.get(color) ?? color}`)));
  say("print-errors", result.errors.length ? `Average color difference (ΔE): A ${result.errors[0].toFixed(1)}, B ${result.errors[1].toFixed(1)}.` : "");
  $("comparison-views").replaceChildren(...result.views.map((url, i) => {
    const view = i === 0 ? "A" : "B";
    return el("figure", {}, el("figcaption", { textContent: `Picture ${view}` }), el("div", { className: "pair" },
      el("figure", {}, el("img", { src: picture(view.toLowerCase()), alt: `Original picture ${view}` }), el("figcaption", { textContent: "Original" })),
      el("figure", {}, el("img", { src: url, alt: `Printed picture ${view}` }), el("figcaption", { textContent: "Print preview" }))));
  }));
  $("comparison").hidden = !result.views.length;
}

function download(bytes, name, type) {
  const url = URL.createObjectURL(new Blob([bytes], { type }));
  el("a", { href: url, download: name }).click();
  setTimeout(() => URL.revokeObjectURL(url), 30000);
}

$("glb").addEventListener("click", async (event) => {
  event.preventDefault();
  if (!active || $("glb").ariaBusy === "true") return;
  $("glb").ariaBusy = "true";
  say("print-status", "Building the textured model…");
  try {
    const bytes = await ask("GET", `jigsaw/${active.seed}.glb?clearance=true&r=${active.revision}`);
    download(bytes, "twisting-squares.glb", "model/gltf-binary");
    say("print-status", "Textured model downloaded");
  } catch (error) { say("print-status", error.message); }
  finally { $("glb").ariaBusy = "false"; }
});

async function printAction(action) {
  if (!active) return;
  if (!selectedProfile) return say("print-status", "Choose a printer first.");
  if (!$("print-form").reportValidity()) return;
  const buttons = ["fit", "multi", "print-preview"].map($);
  for (const button of buttons) button.disabled = true;
  say("print-status", action === "preview" ? "Evaluating printable colors…" : "Building the plates…");
  try {
    const result = await ask("POST", `release/print/${action}?r=${active.revision}`, settings());
    if (action === "preview") {
      showPrint(result);
      say("print-status", result.views.length ? "" : "Add spool colors or try the sample palette.");
    } else {
      download(result, `twisting-squares-${action}.zip`, "application/zip");
      say("print-status", "Plates downloaded");
    }
    remember();
  } catch (error) { say("print-status", error.message); }
  finally { for (const button of buttons) button.disabled = false; }
}
$("print-form").addEventListener("submit", (event) => { event.preventDefault(); void printAction("preview"); });
$("fit").addEventListener("click", () => printAction("fit"));
$("multi").addEventListener("click", () => printAction("multicolor"));
$("quit").addEventListener("click", async () => {
  try {
    await ask("POST", "release/quit", {});
    document.querySelector("main").replaceChildren(el("p", { textContent: "Twisting Squares has quit. You can close this tab." }));
    $("quit").hidden = true;
  } catch (error) { say("status", error.message); }
});

async function init() {
  nav();
  try {
    const state = await ask("GET", "release");
    $("privacy").hidden = !state.hosted;
    $("example").disabled = $("own").disabled = $("open").disabled = false;
    $("quit").hidden = !state.quit;
    catalog = await ask("GET", "catalog");
    $("named").replaceChildren(...catalog.swatches.map(({ name, color }) => el("option", { value: color, textContent: name })));
    renderPrinters();
    try { restore(JSON.parse(localStorage.getItem("twisting-printer")) ?? {}); }
    catch { /* Continue with the printer picker if browser storage is unavailable. */ }
    await setProject(state.project);
  } catch (error) { say("status", error.message); }
}
init();
