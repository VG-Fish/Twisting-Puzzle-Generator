import { ask } from "./api.js";
import { get, groupsFor, label, parse, put, same } from "./settings.js";
import { sizes } from "./twist.js";
import { Viewer } from "./viewer.js";

const $ = (id) => document.getElementById(id);
const viewer = new Viewer($("view"));
const MINE = "mine";  // the owner's two pictures, combined without the generator
const calm = window.matchMedia("(prefers-reduced-motion: reduce)");

let project;          // what the server last told us is saved
let config;           // the settings as edited here
let candidate = null; // the picture on show: a number, MINE, or null for the test picture
let candidates = [];
let batch = null;     // how the latest batch is doing, or null if there has never been one
let problems = [];    // from the server, for the settings as edited
let typed = {};       // boxes holding something that isn't a usable value
let refused = {};     // files that couldn't be used; the picture before them stays
let shown = "";       // what the model on screen was built from
let latest;           // the newest update, so older ones can be dropped

// ---- Settings panel

const fields = new Map(); // "puzzle.tile" -> { field, input, wrong }

function buildPanel() {
  const form = $("settings"), advanced = element("details", {}, element("summary", { textContent: "Advanced" }));
  for (const group of groupsFor(config)) {
    const box = element(group.title ? "fieldset" : "div", {}, ...(group.title ? [element("legend", { textContent: group.title })] : []));
    for (const [path, field] of Object.entries(group.fields)) box.append(buildField(path, field));
    (group.advanced ? advanced : group.place ? $(group.place) : form).append(box);
  }
  form.append(advanced);
  form.addEventListener("submit", (event) => event.preventDefault());
}

function buildField(path, field) {
  if (field.picture) return buildPicture(path, field);
  const id = path.replace(".", "-"), wide = field.text || field.choices;
  let input;
  if (field.choices) {
    input = element("select", { id }, ...Object.entries(field.choices).map(([value, text]) => new Option(text, value)));
  } else if (field.text && !field.line) {
    input = element("textarea", { id, rows: 3, autocomplete: "off" });
  } else {
    input = element("input", { id, type: field.text ? "text" : "number", step: field.step ?? "any", autocomplete: "off" });
  }
  const wrong = element("span", { className: "wrong", id: `${id}-wrong` });
  input.setAttribute("aria-describedby", wrong.id);
  input.addEventListener("input", () => edit(path, field, input.value));
  fields.set(path, { field, input, wrong });
  const control = wide ? input : element("span", { className: "unit" }, input, element("span", { textContent: field.unit ?? "" }));
  return element("div", { className: wide ? "field wide" : "field" },
    element("label", { htmlFor: id, textContent: field.label }), control, wrong);
}

// A place for the owner's own picture: click to pick a file, or drop one on it.
function buildPicture(path, field) {
  const id = path.replace(".", "-");
  const input = element("input", { id, type: "file", accept: "image/*,.heic,.heif", className: "file" });
  const words = element("span"), thumb = element("span", { className: "thumb" });
  const slot = element("label", { className: "slot", htmlFor: id }, thumb, words);
  const remove = element("button", { type: "button", textContent: "Remove" });
  const wrong = element("span", { className: "wrong", id: `${id}-wrong` });
  remove.setAttribute("aria-label", `Remove the ${field.label.toLowerCase()}`);
  input.setAttribute("aria-label", `${field.label}, optional`);
  input.setAttribute("aria-describedby", wrong.id);
  const set = (name) => { // what the slot shows
    thumb.replaceChildren(...(name ? [element("img", { src: `/api/inputs/${name}`, alt: "" })] : ["+"]));
    words.textContent = name ? "Change picture" : "Add your own picture (optional)";
    remove.hidden = !name;
  };
  const add = async (file) => {
    if (!file) return;
    const turn = (uploads[path] = (uploads[path] ?? 0) + 1);
    delete refused[path];
    words.textContent = "Reading the picture…";
    try {
      const { name } = await ask("PUT", "inputs", file);
      if (turn !== uploads[path]) return; // a newer file, or an undo, came first
      use(put(config, path, name), true);
      if (bothMine()) show(MINE);
    } catch (error) {
      if (turn !== uploads[path]) return;
      refused[path] = error.message;
      set(get(config, path));
      showState();
    }
  };
  input.addEventListener("change", () => { add(input.files[0]); input.value = ""; });
  remove.addEventListener("click", () => { delete refused[path]; use(put(config, path, ""), true); input.focus(); });
  const box = element("div", { className: "field wide picture" }, input, slot, remove, wrong);
  const over = (on) => box.classList.toggle("over", on);
  box.addEventListener("dragover", () => over(true));
  box.addEventListener("dragleave", () => over(false));
  box.addEventListener("drop", (event) => { over(false); add(event.dataTransfer.files[0]); });
  fields.set(path, { field, input, wrong, set });
  return box;
}

const uploads = {}; // how many times each slot has changed, so a slow upload can tell it is out of date
const bothMine = () => Boolean(config.picture.image_a && config.picture.image_b);

// A file dropped beside a slot would otherwise replace the whole page.
for (const kind of ["dragover", "drop"]) window.addEventListener(kind, (event) => event.preventDefault());

function element(tag, props = {}, ...children) {
  const made = Object.assign(document.createElement(tag), props);
  made.append(...children);
  return made;
}

function edit(path, field, text) {
  const { value, error } = parse(field, text);
  delete typed[path];
  if (error) typed[path] = error;
  else config = put(config, path, value);
  showState();
  update(180);
}

function fillPanel() {
  typed = {};
  refused = {};
  for (const [path, { input, set }] of fields) {
    if (!set) input.value = get(config, path);
    else { uploads[path] = (uploads[path] ?? 0) + 1; set(get(config, path)); }
  }
}

const isEdited = () => !same(config, project.config) || Object.keys(typed).length > 0;

function showState() {
  const first = {}; // each problem is explained once, beside the first of its settings
  const red = new Set(Object.keys(typed));
  for (const { message, settings } of problems) {
    const changed = settings.find((path) => get(config, path) !== get(project.config, path)) ?? settings[0];
    first[changed] = first[changed] ? `${first[changed]} ${message}` : message;
    settings.forEach((path) => red.add(path));
  }
  for (const [path, { input, wrong }] of fields) {
    wrong.textContent = typed[path] ?? refused[path] ?? first[path] ?? "";
    input.setAttribute("aria-invalid", red.has(path));
  }
  // A problem can sit in a closed section, so open it.
  if ([...red].some((path) => fields.get(path)?.input.closest("details"))) $("settings").querySelector("details").open = true;

  const edited = isEdited();
  $("undo").disabled = !edited;
  $("save").disabled = !edited || red.size > 0;
  say($("saved"), red.size ? "Fix the settings marked in red to save." : edited ? "You have changes that aren't saved." : "All settings are saved.", red.size > 0);
  blocked = red.size > 0;
  showBatch();
}

let blocked = false; // a setting is wrong, so nothing can be saved or made

function say(where, text, wrong = false) {
  where.textContent = text;
  where.classList.toggle("wrong", wrong);
}

// ---- Picking a picture

const rank = (entry) => [entry.fits && !entry.changed.length, entry.fits, entry.score?.worst ?? -Infinity, entry.seed];
function better(one, two) { // best first: made with these settings, then by score
  const [x, y] = [rank(one), rank(two)], n = x.findIndex((value, at) => value !== y[at]);
  return n < 0 ? 0 : x[n] > y[n] ? -1 : 1;
}

function showCandidates() {
  const list = $("candidates"), focused = document.activeElement?.dataset?.seed, at = list.scrollTop;
  const ready = candidates.filter((entry) => entry.finished).sort(better);
  list.replaceChildren(
    card(null, "Test picture", ["1 2", "3 4"]),
    ...(bothMine() ? [card(MINE, "Your pictures, combined", ["a", "b"].map((view) => `/api/inputs/${config.picture[`image_${view}`]}`))] : []),
    ...ready.map((entry) => {
      const note = entry.error ? "Damaged" : !entry.fits ? "Other grid" : entry.changed.length ? "Outdated" : "";
      const button = card(entry.seed, `No. ${entry.seed}`, entry.error ? ["", ""] : ["a", "b"].map((view) => thumbnail(entry.seed, view)), note, entry.score);
      button.disabled = Boolean(entry.error);
      if (entry.changed.length) button.title = `Made with a different: ${entry.changed.map(label).join(", ")}`;
      return button;
    }));
  list.scrollTop = at;
  if (focused !== undefined) list.querySelector(`[data-seed="${focused}"]`)?.focus({ preventScroll: true });

  const entry = candidates.find((one) => one.seed === candidate), usable = usableCandidate();
  $("picture-note").textContent = entry && usable === null ?
    `No. ${candidate} was made for a different grid, so this shows the test picture. It comes back when the grid matches.` :
    entry?.changed.length ? `No. ${candidate} is outdated: the settings have changed since it was made (${entry.changed.map(label).join(", ").toLowerCase()}).` :
    candidate === MINE && usable ? "Your two pictures laid over each other, with no repainting. Make pictures to turn them into clean characters." :
    ready.some((one) => one.score) ? "Best first. The score is a rough guide to how clearly the weaker view shows its own character. Below 0, look at that view closely." : "";
  const inUse = project.chosen !== null && candidate === project.chosen;
  $("choose").disabled = inUse || !entry || usable === null;
  $("choose").textContent = inUse ? `Using no. ${candidate}` : entry && usable !== null ? `Use no. ${candidate}` : "Use this picture";
  $("proof").textContent = `Make the PDF of ${usable === null ? "the test picture" : usable === MINE ? "your combined pictures" : `no. ${usable}`}`;
  for (const view of ["a", "b"]) {
    const text = `Show ${view.toUpperCase()}`, source = usable === null ? null : usable === MINE ? `/api/inputs/${config.picture[`image_${view}`]}` : thumbnail(candidate, view);
    $(`show-${view}`).replaceChildren(...(source ? [element("img", { src: source, alt: "" })] : []), text);
  }
}

const thumbnail = (seed, view) => `/api/candidates/${seed}/${view}.png`;

// Both views side by side. Clicking only shows it on the puzzle; "Use" is a separate step.
function card(seed, name, views, note = "", score = null) {
  const pair = element("span", { className: "pair" }, ...views.map((view) =>
    view.startsWith("/") ? element("img", { className: "thumb", src: view, alt: "", loading: "lazy" }) : element("span", { className: "thumb", textContent: view })));
  const line = element("span", { className: "line" }, element("span", { textContent: name }));
  if (score) line.append(element("span", { className: "score", textContent: score.worst.toFixed(1), title: `Character A scores ${score.a}, character B scores ${score.b}` }));
  const button = element("button", { type: "button" }, pair, line);
  const notes = seed !== null && seed === project.chosen ? ["In use", note.toLowerCase()].filter(Boolean).join(", ") : note;
  if (notes) button.append(element("small", { textContent: notes }));
  button.dataset.seed = seed ?? "test";
  button.setAttribute("aria-pressed", seed === candidate);
  button.addEventListener("click", () => show(seed));
  return button;
}

let earlier = null; // what was on show before the combined pictures

function show(seed) {
  if (candidate !== MINE) earlier = candidate;
  candidate = seed;
  showCandidates();
  update();
}

function usableCandidate() {
  if (candidate === MINE) return bothMine() ? MINE : null;
  const entry = candidates.find((one) => one.seed === candidate);
  return entry && entry.finished && entry.fits && !entry.error ? candidate : null;
}

$("choose").addEventListener("click", async () => {
  try {
    project.chosen = (await ask("PUT", "chosen", { candidate })).chosen;
    showCandidates();
  } catch (error) {
    $("picture-note").textContent = error.message;
  }
});

// ---- Making a batch

const working = () => batch?.state === "starting" || batch?.state === "running";

function timeLeft(seconds) {
  const minutes = Math.round(seconds / 60), hours = Math.floor(minutes / 60);
  return minutes < 2 ? "about a minute left" : minutes < 90 ? `about ${minutes} minutes left` : `about ${hours} h ${minutes % 60} min left`;
}

function showBatch() {
  const count = config.making.batch, pictures = (n) => (n === 1 ? "1 picture" : `${n} pictures`);
  $("make").textContent = `${isEdited() ? "Save and make" : "Make"} ${pictures(count)}`;
  $("make").disabled = working() || blocked || asking;
  $("make-stop").hidden = !working();
  const total = batch?.seeds.length ?? 0, failed = Object.values(batch?.failed ?? {});
  $("make-go-on").hidden = !batch || working() || batch.finished >= total;
  $("make-go-on").disabled = asking;
  $("make-bar").hidden = !working();
  $("make-bar").value = total ? (batch.finished + (batch.part || 0)) / total : 0;
  if (asking || !batch) return;
  const trouble = batch.error ? ` ${batch.error}` : failed.length ? ` ${failed.length} failed: ${failed[0]}` : "";
  say($("make-note"),
    batch.state === "starting" ? "Getting ready. Loading the image model takes a moment." :
    batch.state === "running" ? `${batch.finished} of ${total} finished${batch.left === null ? "" : `, ${timeLeft(batch.left)}`}. ${batch.battery ? "The Mac is running on battery. Plug it in, or it may run out before the batch is finished." : "You can close this page, but keep the Mac plugged in with its lid open. Closing the lid pauses the batch."}${trouble}` :
    batch.state === "stopped" ? `Stopped with ${batch.finished} of ${total} finished.${trouble}` :
    `The last batch finished ${batch.finished} of ${total}.${trouble}`, Boolean(trouble || batch.battery));
}

let asking = false; // waiting for a batch to start
let watching;       // the timer for the next look at the batch

async function watch() {
  clearTimeout(watching);
  const before = JSON.stringify([batch?.state, batch?.now, batch?.finished]);
  try {
    ({ batch } = await ask("GET", "batch"));
    showBatch();
    if (JSON.stringify([batch?.state, batch?.now, batch?.finished]) !== before) update(); // new pictures or scores
  } catch { /* the server is away; the next change to a setting says so */ }
  clearTimeout(watching);
  watching = setTimeout(watch, working() ? 2000 : 10000);
}

async function start(how) {
  asking = true;
  say($("make-note"), "Starting…");
  showBatch();
  let wrong;
  try {
    if (!how.carry_on && isEdited()) await saveSettings();
    ({ batch } = await ask("POST", "batch", how));
  } catch (error) {
    wrong = error.message;
  }
  asking = false;
  showBatch();
  if (wrong) say($("make-note"), wrong, true);
  else watch();
}

$("make").addEventListener("click", () => start({}));
$("make-go-on").addEventListener("click", () => start({ carry_on: true }));
$("make-stop").addEventListener("click", async () => {
  try {
    await ask("POST", "batch/stop", {});
    say($("make-note"), "Stopping…");
  } catch (error) {
    say($("make-note"), error.message, true);
  }
});

// ---- The paper proof

$("proof").addEventListener("click", async () => {
  $("proof").disabled = true;
  say($("proof-note"), "Making the PDF…");
  try {
    const { name, folder } = await ask("POST", "proof", { config, candidate: usableCandidate() });
    $("proof-note").replaceChildren(element("a", { href: `/api/proof/${name}`, target: "_blank", textContent: `Open ${name}` }),
      `. Print it at 100%, with “Fit to page” off. It's also in ${folder}.`);
  } catch (error) {
    say($("proof-note"), error.message, true);
  }
  $("proof").disabled = false;
});

// ---- Keeping the model up to date

async function update(wait = 0) {
  latest?.abort();
  const { signal } = (latest = new AbortController());
  await new Promise((done) => setTimeout(done, wait));
  if (signal.aborted) return;
  try {
    ({ problems, candidates } = await ask("POST", "check", { config }, signal));
    showState();
    showCandidates();
    const blocked = problems.flatMap((one) => one.settings).concat(Object.keys(typed)).some((path) => path.startsWith("puzzle."));
    if (blocked) {
      $("notice").textContent = "Showing the last settings that worked.";
      return;
    }
    const body = { config, candidate: usableCandidate(), layers: viewer.spread > 0 };
    const key = JSON.stringify([config.puzzle, body.candidate, body.layers, body.candidate === MINE && pictureKey()]);
    if (key !== shown) {
      const bytes = await ask("POST", "model", body, signal);
      if (!(await viewer.show(bytes, () => !signal.aborted))) return;
      shown = key;
      showSizes();
    }
    $("notice").textContent = "";
    await showFit(signal);
  } catch (error) {
    if (error.name !== "AbortError" && !signal.aborted) $("notice").textContent = error.message;
  }
}

// What the combined pictures depend on.
const pictureKey = () => JSON.stringify([config.puzzle.rows, config.puzzle.cols,
  ...["image_a", "image_b", "size", "balance", "evenness", "contrast"].map((name) => config.picture[name])]);

let fitted = ""; // what the note about the two pictures was worked out from

async function showFit(signal) {
  const key = pictureKey(), { image_a, image_b } = config.picture;
  if (key === fitted) return;
  const remind = "The generator follows the words above too, so make sure they describe your pictures and their colours.";
  let text = image_a || image_b ? `${remind} The character without a picture is made from its description alone.` : "";
  if (bothMine()) {
    try {
      const { agreement } = await ask("POST", "fit", { config }, signal);
      const verdict = agreement >= 0.35 ? "These two go together well." :
        agreement >= 0.22 ? "These two go together fairly well. Some pictures in a batch should work." :
        "These two have little in common, so one may show through the other. Similar poses and plain backgrounds work best.";
      text = `${verdict} They agree ${agreement.toFixed(2)}, where 1 is a perfect match. ${remind}`;
    } catch (error) {
      if (error.name === "AbortError") throw error;
      return say($("fit-note"), error.message, true);
    }
  }
  fitted = key;
  say($("fit-note"), text);
}

const tidy = (number) => (Math.round(number * 10) / 10).toLocaleString("en");

function showSizes() {
  const { closed, open, thick, pins } = sizes(viewer.puzzle);
  $("sizes").textContent = `${closed.map(tidy).join(" × ")} mm closed, ${open.map(Math.ceil).map(tidy).join(" × ")} mm at its widest, ${tidy(thick)} mm thick, ${pins} pins`;
}

// ---- Twisting

let turning = null; // the running animation, if any

function setTwist(degrees) {
  viewer.set({ twist: degrees });
  $("twist").value = degrees;
  $("angle").textContent = `${Math.round(degrees)}°`;
  $("twist").setAttribute("aria-valuetext", `${Math.round(degrees)} degrees`);
}

const ease = (part) => part * part * (3 - 2 * part);

function stop() {
  turning = null;
  $("play").textContent = "Play";
}

function twistTo(target) {
  stop();
  const from = viewer.twist, time = calm.matches ? 1 : Math.max(1, Math.abs(target - from) * 11);
  run((passed) => {
    const part = Math.min(1, passed / time);
    setTwist(from + (target - from) * ease(part));
    return part < 1;
  });
}

function play() {
  if ($("play").textContent === "Stop") return stop();
  stop();
  // There and back, resting a moment at each closed position. Starts from the current angle.
  const move = 2600, rest = 800, loop = 2 * (move + rest);
  let low = 0, high = 1;
  for (let n = 0; n < 30; n += 1) ease((low + high) / 2) * 90 < viewer.twist ? (low = (low + high) / 2) : (high = (low + high) / 2);
  const begin = low * move;
  run((passed) => {
    const at = (passed + begin) % loop;
    const part = at < move ? at / move : at < move + rest ? 1 : at < 2 * move + rest ? 1 - (at - move - rest) / move : 0;
    setTwist(90 * ease(part));
    return true;
  });
  $("play").textContent = "Stop";
}

function run(frame) {
  const mine = (turning = {});
  let start;
  const step = (now) => {
    if (turning !== mine) return;
    start ??= now;
    if (frame(now - start)) requestAnimationFrame(step);
    else stop();
  };
  requestAnimationFrame(step);
}

$("twist").addEventListener("input", (event) => { stop(); setTwist(Number(event.target.value)); });
$("play").addEventListener("click", play);
$("show-a").addEventListener("click", () => { viewer.straightOn(); twistTo(0); });
$("show-b").addEventListener("click", () => { viewer.straightOn(); twistTo(90); });
$("pins").addEventListener("change", (event) => viewer.set({ pins: event.target.checked }));
$("side").addEventListener("click", () => (viewer.seenFromBehind() ? viewer.straightOn() : viewer.fromBehind()));
viewer.controls.addEventListener("change", () => { $("side").textContent = viewer.seenFromBehind() ? "See the front" : "See the back"; });
$("spread").addEventListener("input", (event) => {
  const before = viewer.spread;
  viewer.set({ spread: Number(event.target.value) / 100 });
  if (!before && viewer.spread) viewer.fromBehind();
  if (!before !== !viewer.spread) update();
});

// ---- Saving

// Switch to other settings. keepTyping leaves alone whatever is half typed in the boxes.
function use(next, keepTyping = false) {
  config = next;
  if (keepTyping) for (const [path, { set }] of fields) set?.(get(config, path));
  else fillPanel();
  if (candidate === MINE && !bothMine()) candidate = earlier;
  showState();
  showCandidates();
  update();
}

function showPresets(names) {
  $("preset").replaceChildren(new Option("Choose one", ""), new Option("Defaults", "default"), ...names.map((name) => new Option(name, `saved:${name}`)));
}

async function saveSettings() {
  project = await ask("PUT", "config", { config, version: project.version });
  showState(); // anything typed while it was saving stays, as a new unsaved change
}

$("save").addEventListener("click", () => saveSettings().catch((error) => say($("saved"), error.message, true)));
$("undo").addEventListener("click", () => use(project.config));
$("preset").addEventListener("change", async (event) => {
  const choice = event.target.value;
  event.target.value = "";
  if (!choice) return;
  try {
    const name = choice.slice("saved:".length);
    use(choice === "default" ? project.defaults : (await ask("GET", `presets/${encodeURIComponent(name)}`)).config);
    say($("preset-note"), `Now using ${choice === "default" ? "the default settings" : `“${name}”`}. Undo changes brings back what you had saved.`);
  } catch (error) {
    say($("preset-note"), error.message, true);
  }
});
$("preset-save").addEventListener("click", async () => {
  const name = $("preset-name").value.trim();
  if (!name) return say($("preset-note"), "Give the preset a name first.", true);
  if (Object.keys(typed).length) return say($("preset-note"), "Fix the settings marked in red first.", true);
  try {
    showPresets((await ask("PUT", `presets/${encodeURIComponent(name)}`, { config })).presets);
    $("preset-name").value = "";
    say($("preset-note"), `Saved the preset “${name}”.`);
  } catch (error) {
    say($("preset-note"), error.message, true);
  }
});
$("preset-name").addEventListener("keydown", (event) => { if (event.key === "Enter") $("preset-save").click(); });

// ---- Start

try {
  $("notice").textContent = "Building the puzzle…";
  project = await ask("GET", "project");
  ({ config, candidates, problems, batch } = project);
  document.title = `${project.name}: twist puzzle`;
  candidate = project.show;
  buildPanel();
  fillPanel();
  showPresets(project.presets);
  showState();
  showCandidates();
  $("candidates").querySelector('[aria-pressed="true"]')?.scrollIntoView({ block: "nearest" });
  await update();
  watch();
} catch (error) {
  $("notice").textContent = error.message;
}
window.viewer = viewer; // for the tests, and for poking at in the console
