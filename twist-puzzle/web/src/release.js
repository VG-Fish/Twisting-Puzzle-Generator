import { ask, url } from "./api.js";
import { $, all, find, target } from "./dom.js";
import { showModel } from "./model-window.js";
import { shrink } from "./photo.js";
import { pose } from "./twist.js";

function el(tag, properties = {}, ...children) {
  const node = Object.assign(document.createElement(tag), properties);
  node.append(...children);
  return node;
}
// Show a message. Something wrong is also brought into view, because a phone may be scrolled away from it.
function say(id, message, wrong = false) {
  $(id).textContent = message;
  $(id).classList.toggle("wrong", wrong);
  $(id).classList.remove("unseen");
  if (wrong) $(id).scrollIntoView({ block: "nearest" });
}
// Good news needs no action, so it leaves by itself. On Create the new view shows it already, so it is only read out.
function done(id, message) {
  say(id, message);
  $(id).classList.toggle("unseen", id === "status");
  setTimeout(() => { if ($(id).textContent === message) say(id, ""); }, 4000);
}
const calm = window.matchMedia("(prefers-reduced-motion: reduce)");
let active, catalog, hosted = false, raised = false, viewer, modelReady = false, previewRequest, selectedProfile;
const owned = new Map();
const locked = new Set();
const SHOWN = 8; // printers listed at once
const numeric = ["width", "depth", "height", "nozzle", "layer", "capacity"];
const booleans = ["changer", "confirmed", "sample"];
const builders = ["fit", "see-fit", "multi", "see-multi", "print-preview"]; // the buttons that make the server work on a print

function nav() {
  const print = location.hash === "#print";
  $("print").hidden = !print;
  $("create").hidden = print;
  (print ? $("print-link") : $("create-link")).setAttribute("aria-current", "page");
  (print ? $("create-link") : $("print-link")).removeAttribute("aria-current");
  if (print && !selectedProfile && catalog) renderPrinters();
}
window.addEventListener("hashchange", () => { nav(); window.scrollTo(0, 0); });
$("play-link").addEventListener("click", () => { if (!active) say("status", "Create or open a puzzle first, then you can play it.", true); });

// Create shows one thing at a time: the start, the crop editor or the preview.
function step(name, focus = true) {
  $("crop-editor").hidden = name !== "crop";
  $("preview").hidden = name !== "preview";
  $("start").hidden = name === "crop";
  const first = name === "start";
  $("hero").hidden = !first || !hero.ready;
  for (const one of all("#start h1, #start h1 + p")) one.hidden = !first;
  find("#start h2").hidden = first;
  $("example").classList.toggle("primary", first);
  if (first) hero.show();
  else hero.stop();
  $("start").append($("privacy"));
  $("privacy").hidden = !hosted || !first; // choosing a picture brings it to the crop editor
  // The button that was pressed may have gone, so start the keyboard and screen readers from the new heading.
  const title = { crop: "crop-title", preview: "preview-title" }[name];
  if (!focus || !title) return;
  $(title).focus({ preventScroll: true });
  $(title).scrollIntoView({ block: "nearest" });
}

// The first thing to see: sixteen squares that turn the example's Summer into its Winter. They move as the puzzle does,
// but the second picture is only painted in here, in stripes, instead of standing on ridges.
const hero = (() => {
  const canvas = $("hero-puzzle"), slider = $("hero-angle"), N = 4, STRIPES = 7;
  // Part of the way round, where the squares are plainly turning and Summer can still be recognised.
  const BEST = Number(slider.defaultValue);
  let pictures, loading, glide = 0, turned = false;

  function draw() {
    const side = canvas.clientWidth;
    if (!pictures || !side) return;
    const size = Math.round(side * Math.min(devicePixelRatio, 2)), degrees = Number(slider.value), angle = degrees * Math.PI / 180;
    // The turning squares need up to 1.41 times the room. Step back a little as they do, so that they are big when closed.
    const tile = size / N / Math.sqrt(Math.SQRT2 * (Math.cos(angle) + Math.sin(angle)));
    if (canvas.width !== size) canvas.width = canvas.height = size;
    const ctx = canvas.getContext("2d");
    ctx.clearRect(0, 0, size, size);
    const shown = tile - Math.max(1.5, tile * .015); // a thin gap, so that they look like separate squares
    const part = (degrees / 90) ** 2 * (3 - degrees / 45);
    for (let n = 0; n < N * N; n += 1) {
      const row = Math.floor(n / N), col = n % N;
      const [x, y, turn] = pose(row, col, degrees, { rows: N, cols: N, tile });
      const paint = (image) => {
        const cut = Math.min(image.naturalWidth, image.naturalHeight) / N;
        ctx.drawImage(image, (image.naturalWidth - cut * N) / 2 + col * cut, (image.naturalHeight - cut * N) / 2 + row * cut, cut, cut,
          -shown / 2, -shown / 2, shown, shown);
      };
      ctx.save();
      ctx.translate(size / 2 + x, size / 2 - y);
      ctx.rotate(-turn * Math.PI / 180);
      if (part < 1) paint(pictures[0]);
      if (part > 0) {
        ctx.beginPath();
        for (let i = 0; i < STRIPES; i += 1) ctx.rect(-tile / 2, (i / STRIPES - .5) * tile, tile, tile / STRIPES * part);
        ctx.clip();
        ctx.rotate(Math.sign(turn) * Math.PI / 2); // so that it is upright once the tile has turned
        paint(pictures[1]);
      }
      ctx.restore();
    }
  }

  function turn(degrees) {
    slider.value = degrees;
    slider.ariaValueText = degrees < 1 ? "Summer" : degrees > 89 ? "Winter" : `Turned ${Math.round(degrees)} degrees`;
    draw();
  }
  const stop = () => cancelAnimationFrame(glide);

  // Turn once to Winter and back, to show that it can.
  function play() {
    const start = performance.now() + 1400, OUT = 2200, WAIT = 1100;
    const frame = (now) => {
      const past = Math.max(0, now - start), back = past - OUT - WAIT;
      const part = Math.min(1, Math.max(0, back > 0 ? 1 - back / OUT : past / OUT));
      turn(BEST + (90 - BEST) * part * part * (3 - 2 * part));
      if (back < OUT) glide = requestAnimationFrame(frame);
    };
    glide = requestAnimationFrame(frame);
  }

  async function show() {
    if (pictures) return draw();
    try {
      loading ??= Promise.all(["a", "b"].map(async (view) => {
        const image = new Image();
        image.src = url(`example/${view}`);
        await image.decode();
        return image;
      }));
      pictures = await loading;
    } catch { return; } // the page works without it
    if ($("start").hidden || !$("preview").hidden) return;
    $("hero").hidden = false;
    if (turned) return draw();
    turn(BEST); // a browser may bring back the slider's place from the last visit
    if (!calm.matches) play();
    turned = true;
  }

  slider.addEventListener("input", () => { stop(); turn(Number(slider.value)); });
  for (const kind of ["pointerdown", "keydown"]) $("hero").addEventListener(kind, stop);
  let from;
  canvas.addEventListener("pointerdown", (event) => {
    from = { x: event.clientX, angle: Number(slider.value) };
    canvas.setPointerCapture(event.pointerId);
  });
  canvas.addEventListener("pointermove", (event) => {
    if (from) turn(Math.min(90, Math.max(0, from.angle + (event.clientX - from.x) / canvas.clientWidth * 130)));
  });
  canvas.addEventListener("pointerup", () => { from = null; });
  canvas.addEventListener("pointercancel", () => { if (from) turn(from.angle); from = null; }); // the page scrolls instead
  new ResizeObserver(draw).observe(canvas);
  return { show, stop, get ready() { return Boolean(pictures); } };
})();

function cropCard(view) {
  const canvas = el("canvas", { width: 500, height: 500 });
  const input = el("input", { type: "file", accept: "image/*", id: `upload-${view}`, className: "file-input" });
  const label = el("label", { htmlFor: input.id, className: "button", textContent: `Choose picture ${view.toUpperCase()}` });
  const slide = (title, min, max, step, value) => {
    const control = el("input", { type: "range", min, max, step, value });
    return { control, label: el("label", { className: "slide" }, title, control) };
  };
  const values = { x: slide("Horizontal", 0, 1, .001, .5), y: slide("Vertical", 0, 1, .001, .5), zoom: slide("Zoom", 1, 3, .01, 1) };
  const card = el("section", { className: "crop-pic" }, el("h3", { textContent: `Picture ${view.toUpperCase()}` }),
    canvas, label, input, ...Object.values(values).map((one) => one.label));
  const result = { input, values, img: null, source: null, load };
  $("crop-pair").append(card);

  // How many of the picture's own pixels it can still move each way.
  const spare = () => {
    const { naturalWidth: width, naturalHeight: height } = result.img, side = Math.min(width, height) / values.zoom.control.value;
    return { x: width - side, y: height - side, side };
  };

  function draw() {
    const ctx = canvas.getContext("2d");
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    canvas.classList.toggle("loaded", Boolean(result.img));
    for (const { control } of Object.values(values)) control.disabled = !result.img;
    if (!result.img) return;
    const { x, y } = cropValue(result), room = spare();
    for (const key of ["x", "y"]) values[key].control.disabled = room[key] < 1; // a slider that can't move anything
    ctx.fillStyle = "white";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.drawImage(result.img, room.x * x, room.y * y, room.side, room.side, 0, 0, canvas.width, canvas.height);
  }

  async function load(address, source) {
    const image = new Image();
    image.src = address;
    await image.decode();
    result.img = image;
    result.source = source;
    for (const key of Object.keys(values)) values[key].control.value = key === "zoom" ? 1 : .5;
    draw();
    $("make").disabled = !crops.a.source || !crops.b.source;
  }

  input.addEventListener("click", () => {
    $("crop-pair").after($("privacy"));
    $("privacy").hidden = !hosted;
  });
  for (const { control } of Object.values(values)) control.addEventListener("input", draw);
  draw();

  // Drag the picture itself. A finger that starts up or down scrolls the page instead (touch-action in release.css).
  let last, before;
  canvas.addEventListener("pointerdown", (event) => {
    if (!result.img || !event.isPrimary) return;
    last = event;
    before = cropValue(result);
    canvas.setPointerCapture(event.pointerId);
  });
  canvas.addEventListener("pointermove", (event) => {
    if (!last || !event.isPrimary) return;
    const room = spare(), scale = room.side / canvas.clientWidth;
    for (const [key, moved] of /** @type {const} */ ([["x", event.clientX - last.clientX], ["y", event.clientY - last.clientY]])) {
      const { control } = values[key];
      if (room[key] >= 1) control.valueAsNumber -= moved * scale / room[key];
    }
    last = event;
    draw();
  });
  canvas.addEventListener("pointerup", () => { last = null; });
  canvas.addEventListener("pointercancel", () => { // the page scrolls after all, so undo the little that moved
    if (last) for (const key of ["x", "y"]) values[key].control.value = before[key];
    last = null;
    draw();
  });
  input.addEventListener("change", async () => {
    const file = input.files[0];
    if (!file) return;
    label.setAttribute("aria-disabled", "true");
    input.disabled = true;
    $("make").disabled = true;
    say("status", `Reading picture ${view.toUpperCase()}…`);
    try {
      const { name } = await ask("PUT", "release/input", await shrink(file));
      await load(url(`release/input/${name}`), name);
      $("attribution").hidden = !Object.values(crops).some((crop) => crop.source?.startsWith("example-"));
      say("status", "");
    } catch (error) { say("status", error.message, true); }
    finally {
      label.removeAttribute("aria-disabled");
      input.disabled = false;
      input.value = "";
      $("make").disabled = !crops.a.source || !crops.b.source || Object.values(crops).some((crop) => crop.input.disabled);
    }
  });
  return result;
}

function cropValue({ source, values: { x, y, zoom } }) {
  return { source, x: x.control.valueAsNumber, y: y.control.valueAsNumber, zoom: zoom.control.valueAsNumber };
}

const crops = { a: cropCard("a"), b: cropCard("b") };
$("example").addEventListener("click", async () => {
  say("status", "");
  try {
    await Promise.all(Object.entries(crops).map(([view, crop]) => crop.load(url(`example/${view}`), `example-${view}`)));
    $("attribution").hidden = false;
    step("crop");
  } catch (error) { say("status", error.message, true); }
});
$("own").addEventListener("click", () => {
  say("status", "");
  step("crop");
  crops.a.input.click();
});
$("cancel").addEventListener("click", () => {
  say("status", "");
  step(active ? "preview" : "start");
  if (!active) $("example").focus({ preventScroll: true });
  window.scrollTo(0, 0);
});

async function setProject(next, focus = true) {
  active = next;
  step(active ? "preview" : "start", focus);
  $("project-download").hidden = $("downloads").hidden = !active;
  $("print-empty").hidden = !!active;
  $("play-link").href = active ? "/play/" : "#create";
  for (const id of builders) $(id).disabled = !active;
  $("comparison").hidden = true;
  if (!active) return;
  $("project-download").href = url(`release/project.zip?r=${active.revision}`);
  $("glb").href = url(`jigsaw/${active.seed}.glb?clearance=true&r=${active.revision}`);
  if (active.print) restore(active.print);
  angle(0);
  await loadPreview();
}

function picture(view) {
  return url(`candidates/${active.seed}/${view}.png?r=${active.revision}`);
}

function angle(value) {
  $("angle").value = value;
  say("degrees", `${value}°`);
  if (modelReady) viewer.set({ twist: value });
  if (active) {
    const view = value < 45 ? "a" : "b", src = picture(view);
    if ($("preview-image").getAttribute("src") !== src) $("preview-image").src = src;
    $("preview-image").alt = `Picture ${view.toUpperCase()}`;
  }
}

// On this page the puzzle lies on plain paper, and never takes the page's scrolling: a finger moving up or down, two
// fingers and the mouse wheel all belong to the page. Moving sideways looks around the puzzle.
function quietViewer(one) {
  one.scene.background = one.scene.background.clone().set("#ffffff");
  one.mat.visible = one.controls.enableZoom = one.controls.enablePan = false;
  one.controls.rotateSpeed = .5; // so that one swipe doesn't end up behind it
  one.canvas.style.touchAction = "pan-y pinch-zoom";
  return one;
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
    viewer ??= quietViewer(new Viewer($("model")));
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
for (const [id, value] of /** @type {const} */ ([["a", 0], ["b", 90]])) $(id).addEventListener("click", () => {
  angle(value);
  if (modelReady) viewer.front();
});

$("make").addEventListener("click", async () => {
  $("make").disabled = true;
  say("status", "Creating your puzzle…");
  try {
    const next = await ask("POST", "release/create", { a: cropValue(crops.a), b: cropValue(crops.b) });
    say("status", ""); // first, or the page moves after the preview has been brought into view
    void setProject(next);
    done("status", "Puzzle created");
  } catch (error) { say("status", error.message, true); }
  finally { $("make").disabled = false; }
});
$("open").addEventListener("change", async () => {
  const file = $("open").files[0];
  if (!file) return;
  say("status", "Opening project…");
  try {
    const next = await ask("POST", "release/open", file);
    say("status", "");
    void setProject(next);
    done("status", "Project opened");
  } catch (error) { say("status", error.message, true); }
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
  $("more-colors").open = Boolean($("override").value);
  renderSpools();
}

function renderPrinters() {
  const query = $("search").value.trim().toLowerCase();
  const [generic, ...rest] = catalog.printers;
  const matches = rest.filter((row) => query.split(/\s+/).every((word) => row.name.toLowerCase().includes(word)));
  const more = matches.length - SHOWN;
  say("printer-count", more > 0 ? `${more} more. Type a maker or model to find yours.` :
    matches.length ? "" : "No match. Choose the generic setup and enter your printer's usable size.");
  $("printer-options").replaceChildren(...[generic, ...matches.slice(0, SHOWN)].map((printer) => el("button", {
    type: "button", textContent: printer.name, ariaCurrent: printer === selectedProfile ? "true" : null,
    onclick: () => { choose(printer); edited(); $("profile-name").scrollIntoView({ block: "nearest" }); $("change-printer").focus({ preventScroll: true }); },
  })));
}

// Show the list of printers, or the chosen one.
function picking(on) {
  $("printer-picker").hidden = !on;
  $("printer-fields").hidden = on;
  $("keep-printer").hidden = !selectedProfile;
  if (on) renderPrinters();
}

function choose(printer, saved) {
  selectedProfile = printer;
  raised = false;
  const defaults = { width: printer.width, depth: printer.depth, height: printer.height, nozzle: .4, layer: .2,
    capacity: 1, changer: false, confirmed: false, sample: false };
  for (const id of numeric) $(id).value = saved?.[id] ?? defaults[id];
  for (const id of booleans) $(id).checked = saved?.[id] ?? defaults[id];
  picking(false);
  say("profile-name", printer.name);
  const note = $("profile-note");
  note.replaceChildren(printer.source ? el("a", { href: printer.source, textContent: printer.revision }) :
    "These sizes are a guess. Enter your printer's own.");
  $("bed").open = !printer.source && !$("confirmed").checked;
  showBed();
  showCapacity();
}

function showBed() {
  const [width, depth, height, nozzle, layer] = numeric.map((id) => $(id).value || "?");
  say("bed-line", `Bed ${width} × ${depth} mm, ${height} mm high. Nozzle ${nozzle} mm, layers ${layer} mm.`.replaceAll(" mm", "\u00a0mm"));
}

function showCapacity() {
  const count = Math.min(8, $("capacity").valueAsNumber || 1);
  const colors = $("sample").checked ? `${catalog.sample.length} sample colors` : `${owned.size} ${owned.size === 1 ? "color" : "colors"} added`;
  say("slot-limit", `${colors}. The print can use ${count} at once.`);
}

function renderSpools() {
  $("owned").replaceChildren(...[...owned].map(([code, name]) => el("li", {}, swatch(code), el("span", { className: "name", textContent: name }),
    el("button", { type: "button", className: "quiet", textContent: locked.has(code) ? "Locked" : "Lock", ariaLabel: `Lock ${name}`,
      ariaPressed: String(locked.has(code)), onclick: () => { if (locked.has(code)) locked.delete(code); else locked.add(code); renderSpools(); edited(); } }),
    el("button", { type: "button", className: "quiet", textContent: "Remove", ariaLabel: `Remove ${name}`,
      onclick: () => { owned.delete(code); locked.delete(code); renderSpools(); edited(); } }),
  )));
  showCapacity();
}

function addColor(code, name = code) {
  code = code.trim().toLowerCase();
  if (!/^#[a-f0-9]{6}$/.test(code)) return say("print-status", "Enter a color such as #a8442b.", true);
  if (owned.size >= 32 && !owned.has(code)) return say("print-status", "You can add up to 32 colors.", true);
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
  picking(true);
  $("search").focus();
});
$("keep-printer").addEventListener("click", () => {
  picking(false);
  $("change-printer").focus();
});
$("add-named").addEventListener("click", () => addColor($("named").value, $("named").selectedOptions[0].textContent));
$("add-hex").addEventListener("click", () => addColor($("hex").value));
// Enter in these two boxes means search or add. It would otherwise send the whole form.
$("search").addEventListener("keydown", (event) => { if (event.key === "Enter") event.preventDefault(); });
$("hex").addEventListener("keydown", (event) => {
  if (event.key !== "Enter") return;
  event.preventDefault();
  addColor($("hex").value);
});
$("print-form").addEventListener("change", (event) => {
  if (["width", "depth", "height"].includes(target(event).id)) $("confirmed").checked = false;
  if (selectedProfile && target(event).id === "changer") {
    if ($("changer").checked && $("capacity").valueAsNumber === 1) $("capacity").value = selectedProfile.changer;
    else if (!$("changer").checked && $("capacity").valueAsNumber === selectedProfile.changer) $("capacity").valueAsNumber = 1;
  }
  // The sample is only worth seeing in several colors, so it borrows a printer that holds them all.
  if (target(event).id === "capacity") raised = false;
  if (target(event).id === "sample") {
    if ($("sample").checked && $("capacity").valueAsNumber === 1) {
      $("capacity").value = catalog.sample.length;
      raised = true;
    } else if (!$("sample").checked && raised) {
      $("capacity").valueAsNumber = 1;
      raised = false;
    }
  }
  showBed();
  showCapacity();
  edited();
});

function showPrint(result) {
  $("selected").replaceChildren(...result.slots.map((color, i) => el("li", {}, swatch(color), `Slot ${i + 1}: ${owned.get(color) ?? color}`)));
  say("print-errors", result.errors.length ? `Average color difference (ΔE): A ${result.errors[0].toFixed(1)}, B ${result.errors[1].toFixed(1)}.` : "");
  $("comparison-views").replaceChildren(...result.views.map((url, i) => {
    const view = i === 0 ? "A" : "B";
    return el("figure", {}, el("figcaption", { textContent: `Picture ${view}` }), el("div", { className: "pair" },
      el("figure", {}, el("img", { src: picture(view.toLowerCase()), alt: `Original picture ${view}` }), el("figcaption", { textContent: "Original" })),
      el("figure", {}, el("img", { src: url, alt: `Printed picture ${view}` }), el("figcaption", { textContent: "Print preview" }))));
  }));
  $("comparison").hidden = !result.views.length;
  $("comparison").scrollIntoView({ block: "nearest", behavior: calm.matches ? "auto" : "smooth" });
}

function download(file) {
  const url = URL.createObjectURL(file);
  el("a", { href: url, download: file.name }).click();
  setTimeout(() => URL.revokeObjectURL(url), 30000);
}

// The last model built, so that looking at it and then downloading it builds it once.
let built = { key: "", file: null };
async function build(key, name, type, request) {
  if (built.key !== key) built = { key, file: new File([await request()], name, { type }) };
  return built.file;
}

async function takeModel(see) {
  if (!active || $("glb").ariaBusy === "true") return;
  $("glb").ariaBusy = "true";
  $("see-glb").disabled = true;
  say("print-status", "Building the 3D model…");
  try {
    const path = `jigsaw/${active.seed}.glb?clearance=true&r=${active.revision}`;
    const file = await build(path, "twisting-squares.glb", "model/gltf-binary", () => ask("GET", path));
    if (see) {
      say("print-status", "");
      await showModel(file, "3D model", { download: () => download(file) });
    } else {
      download(file);
      done("print-status", "3D model downloaded");
    }
  } catch (error) { say("print-status", error.message, true); }
  finally {
    $("glb").ariaBusy = "false";
    $("see-glb").disabled = false;
  }
}
$("glb").addEventListener("click", (event) => { event.preventDefault(); void takeModel(false); });
$("see-glb").addEventListener("click", () => takeModel(true));

$("open-model").addEventListener("change", async () => {
  const [file] = $("open-model").files;
  if (!file) return;
  say("print-status", "");
  try { await showModel(file, file.name); }
  catch (error) { say("print-status", error.message, true); }
  finally { $("open-model").value = ""; }
});

// Point at a field that needs attention, opening whatever hides it. Browsers say nothing about a hidden one.
function point(field, message) {
  for (let inside = field.closest("details"); inside; inside = inside.parentElement.closest("details")) inside.open = true;
  say("print-status", message, true);
  field.focus();
  field.scrollIntoView({ block: "center" });
}

// With one color there is no picture to see. Point at whatever allows only one.
function onlyOne() {
  const { override } = settings(), colors = $("sample").checked ? catalog.sample.length : owned.size, why = "One filament prints in one color, so the pictures only appear with two or more.";
  if (!colors) return false; // the server asks for some
  if ($("capacity").valueAsNumber < 2) point($("capacity"), `${why} Raise the number of filaments if your printer can hold more.`);
  else if (colors < 2) point($("named"), `${why} Add another color.`);
  else if (new Set(override.map((code) => code.toLowerCase())).size === 1) point($("override"), `${why} List at least two slots, or none.`);
  else return false;
  return true;
}

async function printAction(action, see = false) {
  if (!active) return;
  if (!selectedProfile) return point($("search"), "Choose a printer first.");
  picking(false);
  $("layer").setCustomValidity($("layer").valueAsNumber > .8 * $("nozzle").valueAsNumber + 1e-9 ? "Use a layer height at most 80% of the nozzle diameter." : "");
  const wrong = find("#print-form input:invalid");
  if (wrong) return point(wrong, `${wrong.labels[0].textContent.trim()}: ${wrong.validationMessage}`);
  if (action !== "fit" && onlyOne()) return;
  if (action !== "preview" && !$("confirmed").checked) {
    $("bed").open = true;
    return point($("confirmed"), "Confirm the usable bed dimensions and build height first.");
  }
  const buttons = builders.map($);
  for (const button of buttons) button.disabled = true;
  say("print-status", action === "preview" ? "Evaluating printable colors…" : "Building the plates…");
  try {
    const path = `release/print/${action}?r=${active.revision}`, setup = settings(), send = () => ask("POST", path, setup);
    if (action === "preview") {
      const result = await send();
      showPrint(result);
      say("print-status", result.views.length ? "" : "Add spool colors or try the sample palette.", !result.views.length);
    } else {
      const file = await build(path + JSON.stringify(setup), `twisting-squares-${action}.zip`, "application/zip", send);
      if (see) {
        say("print-status", "");
        await showModel(file, action === "fit" ? "Hinged fit test" : "Two-picture square tiles", {
          bed: { width: $("width").valueAsNumber, depth: $("depth").valueAsNumber }, download: () => download(file) });
      } else {
        download(file);
        done("print-status", "Plates downloaded");
      }
    }
    remember();
  } catch (error) {
    if ($("override").value) $("more-colors").open = true; // the server may be objecting to a slot listed there
    say("print-status", error.message, true);
  }
  finally { for (const button of buttons) button.disabled = false; }
}
$("print-form").addEventListener("submit", (event) => { event.preventDefault(); void printAction("preview"); });
for (const [id, action] of [["fit", "fit"], ["multi", "multicolor"]]) {
  $(id).addEventListener("click", () => printAction(action));
  $(`see-${id}`).addEventListener("click", () => printAction(action, true));
}
$("quit").addEventListener("click", async () => {
  try {
    await ask("POST", "release/quit", {});
    document.querySelector("main").replaceChildren(el("p", { textContent: "Twisting Squares has quit. You can close this tab." }));
    $("quit").hidden = true;
  } catch (error) { say("status", error.message, true); }
});

async function init() {
  nav();
  try {
    const state = await ask("GET", "release");
    hosted = state.hosted;
    $("privacy").hidden = !hosted;
    $("quit").hidden = !state.quit;
    catalog = await ask("GET", "catalog");
    $("named").replaceChildren(...catalog.swatches.map(({ name, color }) => el("option", { value: color, textContent: name })));
    renderPrinters();
    try { restore(JSON.parse(localStorage.getItem("twisting-printer")) ?? {}); }
    catch { /* Continue with the printer picker if browser storage is unavailable. */ }
    const shown = setProject(state.project, false);
    $("example").disabled = $("own").disabled = $("open").disabled = false; // any earlier, and this would undo a quick click
    await shown;
  } catch (error) { say("status", error.message, true); }
}
init();
