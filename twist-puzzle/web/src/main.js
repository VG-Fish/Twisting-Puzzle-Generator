import { ask } from "./api.js";
import { $, target } from "./dom.js";
import { GOOD } from "./seat.js";
import { get, groupsFor, parse, put, same, spoken } from "./settings.js";
import { sizes } from "./twist.js";
import { Viewer } from "./viewer.js";

const viewer = new Viewer($("view"));
const MINE = "mine";  // the owner's two pictures, combined without the generator
const calm = window.matchMedia("(prefers-reduced-motion: reduce)");

let project;          // what the server last told us is saved
let config;           // the settings as edited here
let candidate = null; // the picture on show: a number, MINE, or null for the test picture
let candidates = [];
let runs = [];        // the runs they came from, newest first
let asMade = false;   // whether an old picture is on show with the puzzle it was made for, not the one set here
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
  if (path.startsWith("puzzle.")) asMade = false;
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
  const box = $("candidates"), at = box.scrollTop, focus = focusIn(box);
  const ready = candidates.filter((entry) => entry.finished).sort(better);
  box.replaceChildren(
    element("div", { className: "cards" }, card(null, "Test picture", ["1 2", "3 4"]),
      ...(bothMine() ? [card(MINE, "Your pictures, combined", ["a", "b"].map((view) => [`/api/inputs/${config.picture[`image_${view}`]}`]))] : [])),
    ...kindsOf(runs).map(([name, group]) => showKind(name, group, ready)));
  box.scrollTop = at;
  if (focus) /** @type {HTMLElement} */ (box.querySelector(focus))?.focus({ preventScroll: true });

  const entry = candidates.find((one) => one.seed === candidate), usable = onShow().candidate;
  $("picture-note").textContent = entry && usable === null ?
    `No. ${candidate} was made for a different grid, so this shows the test picture. Click no. ${candidate} to see it on its own grid.` :
    entry && !entry.fits ? `No. ${candidate} is shown on the ${gridOf(entry.run)} grid it was made for. To use it, go back to the settings of its run.` :
    entry?.changed.length ? `No. ${candidate} is outdated: the settings have changed since it was made (${list(entry.changed)}).` :
    candidate === MINE && usable ? combined() :
    ready.some((one) => one.score) ? "Best first in each run. The score is a rough guide to how clearly the weaker view shows its own character. Below 0, look at that view closely." : "";
  const inUse = project.chosen !== null && candidate === project.chosen;
  $("choose").disabled = inUse || !entry?.fits || usable === null;
  $("choose").textContent = inUse ? `Using no. ${candidate}` : entry && usable !== null ? `Use no. ${candidate}` : "Use this picture";
  $("proof").textContent = `Make the PDF of ${usable === null ? "the test picture" : usable === MINE ? "your combined pictures" : `no. ${usable}`}`;
  for (const view of ["a", "b"]) {
    const text = `Show ${view.toUpperCase()}`, source = usable === null ? null : usable === MINE ? [`/api/inputs/${config.picture[`image_${view}`]}`] : thumbnail(entry, view);
    $(`show-${view}`).replaceChildren(...(source ? [thumb(source)] : []), text);
  }
}

// What the owner's two pictures look like together, and what making pictures adds.
function combined() {
  const { own, touch_up, lid } = config.picture;
  if (own === "redraw") return "Your two pictures laid over each other, with no repainting. Make pictures to turn them into clean characters.";
  if (own === "ridges") return "Both of your pictures whole. A is on the slopes of the tiles, and B is on their steep walls. Make pictures to try other crops.";
  if (own === "vridges") return "Both of your pictures whole. A is on one side of the diagonal ridges, and B on the other. Make pictures to try other crops.";
  if (own === "inks") return "Both of your pictures whole on flat tiles. A is for daylight, and B shows after the twist under a blue lamp. Make pictures to try other crops.";
  if (own === "inset" && lid === "frame") return "One of your pictures large and the other small in the middle, with a lid. Make pictures to try other crops of the large one.";
  const how = own === "keep" ? "Your two pictures side by side" : "One of your pictures large and the other small";
  return `${how}, with no repainting. Make pictures to try ${touch_up ? "other places for them and touch them up" : "other places for them"}.`;
}

// The list is rebuilt on every change, so this finds the same button again afterwards.
function focusIn(list) {
  const at = /** @type {HTMLElement} */ (document.activeElement);
  if (!list.contains(at)) return null;
  const box = at.closest("details");
  return at.dataset.seed !== undefined ? `[data-seed="${at.dataset.seed}"]` :
    box?.dataset.run ? `[data-run="${box.dataset.run}"] summary` : box?.dataset.kind ? `[data-kind="${box.dataset.kind}"] > summary` : null;
}

// The names of some settings, to go inside a sentence
const list = (paths) => paths.map(spoken).join(", ");

const opened = new Map(); // the runs and kinds opened or closed by hand
const runOf = (first) => runs.find((run) => run.first === first);
const gridOf = (first) => (({ rows, cols }) => `${rows} × ${cols}`)(runOf(first).config.puzzle);

// The ways of making two pictures share the tiles that runs have tried, in words. The server says which each run is.
const KINDS = {
  deepfloyd: ["Both pictures invented with DeepFloyd IF", "A pixel image model paints one picture that turns into the other after the twist. Flat tiles and nothing else. Research licence only."],
  inks: ["Your pictures in two inks, with a blue lamp", "Both of your pictures whole on flat tiles. A is for daylight, and B shows after the twist under a blue lamp."],
  vridges: ["Your pictures on V-ridges", "Both of your pictures whole. A is on one side of diagonal ridges and B on the other, seen from about 45°."],
  ridges: ["Your pictures on saw-blade tiles", "Both of your pictures whole. A is on the slopes of ridged tiles and B on their steep walls, seen from about 45°."],
  lid: ["Your pictures large and small, with a lid", "One of your pictures large and the other small in the middle. A plug and a frame hide the stray pieces."],
  inset: ["Your pictures large and small", "One of your pictures large and the other small in the middle, on flat tiles. Stray pieces of the other one show."],
  keep: ["Your pictures side by side", "Both of your pictures the same size, with no repainting. Stray pieces of the other one show."],
  redraw: ["Your pictures repainted", "The generator paints new characters from your own pictures."],
  invented: ["Both pictures invented with Stable Diffusion", "The generator invents both characters from their descriptions, on flat tiles."],
  damaged: ["Damaged", "Their settings can't be read."],
};

// Runs of one kind together, newest first. The kind tried most recently comes first, and a kind keeps its place
// when more runs of it are made, so the list reads as the project's progress.
function kindsOf(all) {
  const groups = new Map();
  for (const run of all) groups.set(run.kind, [...(groups.get(run.kind) ?? []), run]);
  const begun = (group) => Math.min(...group.map((run) => run.made));
  return [...groups].sort(([, one], [, two]) => begun(two) - begun(one));
}

function showKind(name, group, ready) {
  const [title, about] = KINDS[name] ?? [name, ""], firsts = new Set(group.map((run) => run.first));
  const mine = candidates.filter((entry) => firsts.has(entry.run)), done = ready.filter((entry) => firsts.has(entry.run));
  const newest = runs.find((run) => candidates.some((entry) => entry.finished && entry.run === run.first));
  const open = opened.get(name) ?? (firsts.has(newest?.first) || mine.some((entry) => entry.seed === candidate));
  const count = `${group.length === 1 ? "1 run" : `${group.length} runs`}, ${mine.length === 1 ? "1 picture" : `${mine.length} pictures`}, ${between(group)}`;
  const best = name === "damaged" ? undefined : done.find((entry) => entry.run === group[0].first) ?? done[0];
  const summary = element("summary", {},
    element("span", { className: "name" }, element("span", { textContent: title }), element("small", { textContent: count })),
    ...(best ? ["a", "b"].map((view) => thumb(thumbnail(best, view))) : []));
  const box = element("details", { className: "kind", open }, summary, ...(about ? [element("p", { textContent: about })] : []));
  box.dataset.kind = name;
  summary.addEventListener("click", () => opened.set(name, !box.open)); // it opens or closes just after this
  box.append(...group.map((run) => showRun(run, done.filter((entry) => entry.run === run.first), mine.filter((entry) => entry.run === run.first))));
  return box;
}

// "15 Dec", or "15 Dec – 16 Dec": the days a group of runs was made
function between(group) {
  const now = new Date().getFullYear(), on = (seconds) => new Date(seconds * 1000).toLocaleDateString([], {
    day: "numeric", month: "short", year: new Date(seconds * 1000).getFullYear() === now ? undefined : "numeric" });
  const made = group.map((run) => run.made), [from, to] = [on(Math.min(...made)), on(Math.max(...made))];
  return from === to ? from : `${from} – ${to}`;
}

function showRun({ first, made, config: then }, ready, all) {
  const newest = runs.find((run) => candidates.some((entry) => entry.finished && entry.run === run.first));
  const open = opened.get(first) ?? (first === newest?.first || all.some((entry) => entry.seed === candidate)), broken = then === null;
  const count = ready.length < all.length ? `${ready.length} of ${all.length} finished` : all.length === 1 ? "1 picture" : `${all.length} pictures`;
  const peek = ready.length && !broken ? ["a", "b"].map((view) => thumb(thumbnail(ready[0], view))) : [];
  const title = element("summary", {},
    element("span", { className: "when" }, element("span", { textContent: day(made) }), element("small", { textContent: count })), ...peek);
  const box = element("details", { className: "run", open }, title);
  box.dataset.run = first;
  title.addEventListener("click", () => opened.set(first, !box.open)); // it opens or closes just after this
  if (!broken) {
    const names = all[0].changed;
    box.append(element("dl", {}, ...["a", "b"].flatMap((view) => [element("dt", { textContent: view.toUpperCase() }), element("dd", { textContent: then.picture[`prompt_${view}`] })])));
    if (names.length) {
      const back = element("button", { type: "button", className: "back", textContent: "Go back to these settings" });
      back.addEventListener("click", () => goBack(then, ready));
      box.append(element("small", { textContent: `Different from your settings now: ${list(names)}.` }), back);
    }
  }
  box.append(element("div", { className: "cards" }, ...ready.map((entry) => {
    const button = card(entry.seed, `No. ${entry.seed}`, broken ? ["", ""] : ["a", "b"].map((view) => thumbnail(entry, view)),
      broken ? "Damaged" : entry.fits ? "" : `${gridOf(first)} grid`, entry.score);
    button.disabled = broken;
    return button;
  })));
  return box;
}

// "Today, 10:13 PM", or the date
function day(seconds) {
  const then = new Date(seconds * 1000), now = new Date(), yesterday = new Date(now);
  yesterday.setDate(now.getDate() - 1);
  const time = then.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" }), on = then.toDateString();
  const date = on === now.toDateString() ? "Today" : on === yesterday.toDateString() ? "Yesterday" :
    then.toLocaleDateString([], { day: "numeric", month: "short", year: then.getFullYear() === now.getFullYear() ? undefined : "numeric" });
  return `${date}, ${time}`;
}

// Bring back everything a run was made with. Nothing is saved until the person saves it.
function goBack(then, ready) {
  if (ready.length && !ready.some((entry) => entry.seed === candidate)) candidate = ready[0].seed;
  use({ ...then, making: config.making });
}

// The pictures to lay over each other for one view: the tiles, and that part of the lid if there is one
const thumbnail = ({ seed, lid }, view) => [view, ...(lid ? [`lid-${view}`] : [])].map((name) => `/api/candidates/${seed}/${name}.png`);
const thumb = (sources) => element("span", { className: "thumb" }, ...sources.map((src) => element("img", { src, alt: "", loading: "lazy" })));

// Both views side by side. Clicking only shows it on the puzzle; "Use" is a separate step.
function card(seed, name, views, note = "", score = null) {
  const pair = element("span", { className: "pair" }, ...views.map((view) =>
    typeof view === "string" ? element("span", { className: "thumb", textContent: view }) : thumb(view)));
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
  asMade = true; // until the puzzle is changed, so that a change can be seen
  showCandidates();
  update();
}

// The picture that is really on the puzzle, or null for the test picture, and the settings to build it with.
function onShow() {
  if (candidate === MINE) return { candidate: bothMine() ? MINE : null, config };
  const entry = candidates.find((one) => one.seed === candidate);
  if (!entry?.finished || entry.error || !(entry.fits || asMade)) return { candidate: null, config };
  return { candidate, config: entry.fits ? config : { ...config, puzzle: runOf(entry.run).config.puzzle } };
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
  /** @type {HTMLProgressElement} */ (document.getElementById("make-bar")).value = total ? (batch.finished + (batch.part || 0)) / total : 0;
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
    const { name, folder } = await ask("POST", "proof", onShow());
    $("proof-note").replaceChildren(element("a", { href: `/api/proof/${name}`, target: "_blank", textContent: `Open ${name}` }),
      `. Print it at 100%, with “Fit to page” off. It's also in ${folder}.`);
  } catch (error) {
    say($("proof-note"), error.message, true);
  }
  $("proof").disabled = false;
});

// ---- Filament colours

// Which filaments the puzzle on show is in, and how close they come to the picture.
function showFilament() {
  const told = viewer.model.userData.filament;
  $("print").disabled = !told;
  if (!told) return say($("filament-note"), "At 0 the puzzle shows the picture as it is. Choose 2 to 8 to see it in that many filaments.");
  const { colours, shares, error, cleaned, seen, ridged, tops } = told;
  const share = (part) => (part < 0.001 ? "under 0.1%" : `${(part * 100).toFixed(1)}%`);
  const swatches = colours.map((code, at) => element("span", { className: "swatch", title: code },
    element("i", { style: `background: ${code}` }), `${common.get(code) ?? code} ${Math.round(shares[at] * 100)}%`));
  $("filament-note").classList.remove("wrong");
  $("filament-note").replaceChildren(element("span", { className: "swatches" }, ...swatches),
    `On average a spot is ${error.toFixed(1)} away from the picture's own colour, where ${seen} can just be seen. ` +
    `Making every patch wide enough to print changed ${share(cleaned)} of the picture.` +
    (ridged ? ` The ridges print standing up, and near each tip they are too thin for two colours side by side, so both sides ` +
      `take the darker one there: ${share(tops)} of the ridges' faces. Both views see those tops, so a little of each picture ` +
      "shows in the other, which the viewing angle's share of the wrong picture doesn't count. A smaller narrowest patch, " +
      "such as 0.4 mm for one line of a 0.4 mm nozzle, makes less of it." : ""));
}

// Filament colours that most makers sell: one can be added to your list, or the best few found for the picture.
const common = new Map(); // hex code -> name
let blackAndWhite = []; // hex codes, darkest first

async function listCommon() {
  const listed = await ask("GET", "filaments");
  for (const { name, code } of listed.common) {
    common.set(code, name);
    $("common-filament").append(new Option(`${name}, ${code}`, code));
  }
  blackAndWhite = listed.black_and_white;
  $("black-white").disabled = false;
}

// Put words in a settings box, as if they were typed there.
function fill(path, text) {
  const { field, input } = fields.get(path);
  input.value = text;
  edit(path, field, text);
}

const unused = () => (config.filament.colours ? "" : " Set the filament colours to 2 or more to see the puzzle in them.");

$("common-filament").addEventListener("change", (event) => {
  const code = target(event).value;
  target(event).value = "";
  if (!code) return;
  const listed = fields.get("filament.filaments").input.value.split(/[\s,;]+/).filter(Boolean);
  if (listed.some((one) => one.toLowerCase() === code)) return say($("best-note"), `${common.get(code)} is already in your filaments.`);
  fill("filament.filaments", [...listed, code].join(" "));
  say($("best-note"), `Added ${common.get(code)} to your filaments.${unused()}`);
});

$("best-filaments").addEventListener("click", async () => {
  const count = config.filament.colours || 4; // most filament changers hold 4
  $("best-filaments").disabled = true;
  say($("best-note"), `Finding the ${count} common filaments that suit this picture best…`);
  try {
    const { filaments } = await ask("POST", "filaments/best", { ...onShow(), count });
    const was = config.filament.colours;
    if (!was) fill("filament.colours", String(count));
    fill("filament.filaments", filaments.map((one) => one.code).join(" "));
    say($("best-note"), `The best ${count} for this picture: ${filaments.map((one) => one.name).join(", ")}. They're now your filaments` +
      `${was ? "" : `, and the puzzle is shown in ${count} colours, as most filament changers hold ${count}`}. ` +
      "Leave your filaments empty to see the closest colours of all, which may not be sold as filament.");
  } catch (error) {
    say($("best-note"), error.message, true);
  }
  $("best-filaments").disabled = false;
});

// Black and white: two filaments every maker sells. Each spot takes whichever is nearer, so black takes what is darker than
// mid-grey, and a dark picture comes out mostly black.
$("black-white").addEventListener("click", () => {
  fill("filament.colours", "2");
  fill("filament.filaments", blackAndWhite.join(" "));
  say($("best-note"), "The puzzle is now shown in black and white filament. Black takes everything darker than mid-grey, " +
    "so bold pictures with plain shapes work best, and a dark picture comes out mostly black.");
});

$("print").addEventListener("click", async () => {
  $("print").disabled = true;
  say($("print-note"), "Making the print files…");
  try {
    const { name, folder, files } = await ask("POST", "print", onShow());
    const link = (file, text = file) => element("a", { href: `/api/print/${name}/${file}`, target: "_blank", textContent: text });
    const plates = files.filter((file) => file.startsWith("tiles-"));
    $("print-note").replaceChildren(`${plates.length === 1 ? "One plate" : `${plates.length} plates`} of tiles: `,
      ...plates.flatMap((file, at) => [at ? ", " : "", link(file)]), ", and the pins: ", link("pins.3mf"), ". Read ",
      link("print-notes.txt", "the notes"), ` first: they say which part takes which filament. It's all in ${folder}.`);
  } catch (error) {
    say($("print-note"), error.message, true);
  }
  $("print").disabled = !viewer.model?.userData.filament;
});

// ---- Keeping the model up to date

async function update(wait = 0) {
  latest?.abort();
  const { signal } = (latest = new AbortController());
  await new Promise((done) => setTimeout(done, wait));
  if (signal.aborted) return;
  try {
    ({ problems, candidates, runs } = await ask("POST", "check", { config }, signal));
    showState();
    showCandidates();
    const blocked = problems.flatMap((one) => one.settings).concat(Object.keys(typed)).some((path) => /^(puzzle|filament)\./.test(path));
    if (blocked) {
      $("notice").textContent = "Showing the last settings that worked.";
      return;
    }
    const body = { ...onShow(), layers: viewer.spread > 0 };
    const { colours, filaments, narrowest, dot } = body.config.filament;
    const key = JSON.stringify([body.config.puzzle, body.candidate, body.layers, body.candidate === MINE && pictureKey(), colours && [colours, filaments, narrowest, dot]]);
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
  ...["image_a", "image_b", "size", "balance", "evenness", "contrast", "own", "smaller", "inset_size", "centred", "yellow", "lid", "apart", "touch_up"].map((name) => config.picture[name])]);

let fitted = ""; // what the note about the two pictures was worked out from

function largeAndSmall(kept, across) {
  const { rows, cols } = config.puzzle, { centred, lid, smaller } = config.picture;
  if (lid === "frame") {
    const [plug, frame] = smaller === "b" ? ["before", "after"] : ["after", "before"];
    return `Both pictures show whole with the lid on. The plug covers the middle ${across === 1 ? "tile" : `${across} × ${across} tiles`} ${plug} the twist, and the frame covers all the others ${frame} it. ` +
      `Without the plug, about ${Math.round(kept * 100)}% of the large picture's subject and detail shows.` +
      `${(rows - cols) % 2 ? " The small picture is half a tile off the middle. Use odd numbers for both rows and columns, or even numbers for both." : ""}`;
  }
  const lower = [centred > 0 && "the pull to the middle", across > 1 && "the size of the small picture"].filter(Boolean).join(" or ");
  return `The large picture keeps about ${Math.round(kept * 100)}% of its subject and detail. The small one is ${across} ${across === 1 ? "tile" : "tiles"} across. ` +
    "Pieces of each show in the other's view." +
    `${kept < 0.85 && lower ? ` To cover less of the large one, lower ${lower}, under Making the picture.` : ""}` +
    `${Math.min(rows, cols) < 6 ? " With more tiles, such as 8 × 8, those pieces are smaller and look more like a pattern." : ""}`;
}

const SAW_BLADE = "Both pictures show whole from a seat at the table, looking down at about 45°. From straight above, B is scrambled. " +
  "Try it with Viewing angle, beside the puzzle. There are no print files or paper proof for these tiles yet.";

const V_RIDGES = "Both pictures show whole from a seat at the table, looking down anywhere from about 20° to 60°, and sitting up to about 20° to either side. " +
  "From straight above, they are mixed. Try it with Viewing angle, beside the puzzle. The sharp tips of the ridges can't be printed yet, " +
  "and there are no print files or paper proof for these tiles.";

const TWO_INKS = "Both pictures show whole on flat tiles, but lose their own colours. A is for daylight, and patches of B tint it blue and yellow. " +
  "For B, twist the tiles and switch on the Blue lamp, above the puzzle. This is worked out from one published set of ink readings, and hasn't been printed.";

async function showFit(signal) {
  const key = pictureKey(), { image_a, image_b } = config.picture;
  if (key === fitted) return;
  const remind = "The generator follows the words above too, so make sure they describe your pictures and their colours.";
  let text = image_a || image_b ? `${remind} The character without a picture is made from its description alone.` : "";
  if (bothMine()) {
    try {
      const { agreement, kept, across } = await ask("POST", "fit", { config }, signal);
      const whole = { ridges: SAW_BLADE, vridges: V_RIDGES, inks: TWO_INKS }[config.picture.own];
      if (whole) {
        fitted = key;
        return say($("fit-note"), whole);
      }
      const verdict = kept !== null ? "" : agreement >= 0.35 ? "These two go together well." :
        agreement >= 0.22 ? "These two go together fairly well. Some pictures in a batch should work." :
        "These two have little in common, so one may show through the other. Similar poses and plain backgrounds work best.";
      text = across !== null ? largeAndSmall(kept, across) : kept !== null ?
        `Each view keeps about ${Math.round(kept * 100)}% of its picture's detail. The other picture's pieces fill the rest.` +
        `${kept < 0.85 ? " For more, raise the space between your pictures, under Making the picture." : ""}` :
        `${verdict} They agree ${agreement.toFixed(2)}, where 1 is a perfect match.`;
      if (kept === null || config.picture.touch_up) text += ` ${remind}`;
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
  const { lid: cover, ridges, lamp } = viewer.model.userData;
  $("lid-box").hidden = !cover;
  if ($("lamp-box").hidden !== !lamp) { // B is for the lamp, so switch it on if that is the view on show
    $("lamp-box").hidden = !lamp;
    setLamp(Boolean(lamp) && viewer.twist === 90);
  }
  $("seat").hidden = !ridges;
  showGood();
  showSeat();
  $("sizes").textContent = `${closed.map(tidy).join(" × ")} mm closed, ${cover ? `${cover.outside.map(tidy).join(" × ")} mm with its frame, ` : ""}${open.map(Math.ceil).map(tidy).join(" × ")} mm at its widest, ${tidy(thick + (ridges?.top ?? ridges?.height ?? 0))} mm thick${ridges ? ` with its ridges` : ""}, ${pins} pins`;
  showFilament();
}

// ---- The viewing angle, for saw-blade tiles

const SLIDERS = [["seat-down", "down", "downs"], ["seat-aside", "aside", "asides"]];

// Mark the good angles under each slider, and the best one.
function showGood() {
  if (!viewer.best) return;
  for (const [id, , range] of SLIDERS) {
    const min = Number($(id).min), max = Number($(id).max), share = (angle) => `${((angle - min) / (max - min)) * 100}%`;
    const [bar, mark] = /** @type {HTMLCollectionOf<HTMLElement>} */ ($(id).nextElementSibling.children), good = viewer.best[range];
    bar.hidden = !good;
    if (good) Object.assign(bar.style, { left: share(good[0]), width: `${((good[1] - good[0]) / (max - min)) * 100}%` });
    mark.style.left = share(range === "downs" ? viewer.best.down : 0);
  }
}


// Follow the camera, however it was moved, and say how much of the wrong picture shows from there.
function showSeat() {
  if (!viewer.best) return;
  const seat = viewer.seat(), down = Math.round(seat.down), aside = Math.round(seat.aside);
  $("seat-down").valueAsNumber = down;
  $("seat-aside").valueAsNumber = aside;
  $("seat-down-is").textContent = `${down}°`;
  $("seat-aside-is").textContent = aside ? `${Math.abs(aside)}° ${aside > 0 ? "right" : "left"}` : "0°";
  const behind = seat.down <= 0;
  $("seat-strays").hidden = behind;
  if (behind) {
    $("seat-note").textContent = "You are looking at the back.";
    return;
  }
  const [{ a, b }] = viewer.seats.strays([seat]), [badA, badB] = [a, b].map((share) => Math.round(share * 100) > GOOD * 100);
  const percent = (share) => (share < 0.005 ? "under 1%" : `${Math.round(share * 100)}%`);
  $("seat-strays").textContent = `Wrong picture: ${percent(a)} in A, ${percent(b)} in B`;
  $("seat-note").textContent = !viewer.best.downs ? "No angle is clean for both." : badA && badB ? "Each is mixed with the other." :
    badA ? "Too much of B shows in A." : badB ? "Too much of A shows in B." : "Both pictures look clean.";
}

let seatWaiting = false;
viewer.controls.addEventListener("change", () => { // at most once for each frame drawn
  if (seatWaiting || !viewer.best) return;
  seatWaiting = true;
  requestAnimationFrame(() => { seatWaiting = false; showSeat(); });
});
for (const [id, part] of SLIDERS) $(id).addEventListener("input", (event) => viewer.sit({ ...viewer.seat(), [part]: Number(target(event).value) }));
$("seat-best").addEventListener("click", () => viewer.front());
const narrow = window.matchMedia("(max-width: 1250px)"); // where it would cover the puzzle, so it starts folded
const fold = () => { $("seat").open = !narrow.matches; };
narrow.addEventListener("change", fold);
fold();

// ---- The blue lamp, for two-ink tiles

function setLamp(on) {
  if (!viewer.model?.userData.lamp) on = false;
  if ($("lamp").checked === on) return;
  $("lamp").checked = on;
  viewer.switchLamp(on);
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

// Twist to one of the two views. B needs the lamp, which comes on when the tiles are in place.
function twistTo(target) {
  stop();
  if (target < 90) setLamp(false);
  const from = viewer.twist, time = calm.matches ? 1 : Math.max(1, Math.abs(target - from) * 11);
  run((passed) => {
    const part = Math.min(1, passed / time);
    setTwist(from + (target - from) * ease(part));
    if (part === 1 && target === 90) setLamp(true);
    return part < 1;
  });
}

function play() {
  if ($("play").textContent === "Stop") return stop();
  stop();
  // There and back, resting a moment at each closed position. Starts from the current angle.
  const move = 2600, rest = viewer.model?.userData.lamp ? 2000 : 800, loop = 2 * (move + rest);
  let low = 0, high = 1;
  for (let n = 0; n < 30; n += 1) {
    const mid = (low + high) / 2;
    if (ease(mid) * 90 < viewer.twist) low = mid;
    else high = mid;
  }
  const begin = low * move;
  let there = false; // at B, so the lamp switches just once each way, and can be switched by hand in between
  run((passed) => {
    const at = (passed + begin) % loop;
    const part = at < move ? at / move : at < move + rest ? 1 : at < 2 * move + rest ? 1 - (at - move - rest) / move : 0;
    setTwist(90 * ease(part));
    if (there !== (part === 1)) setLamp((there = !there));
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

$("twist").addEventListener("input", (event) => { stop(); setTwist(Number(target(event).value)); });
$("play").addEventListener("click", play);
$("show-a").addEventListener("click", () => { viewer.front(); twistTo(0); });
$("show-b").addEventListener("click", () => { viewer.front(); twistTo(90); });
$("pins").addEventListener("change", (event) => viewer.set({ pins: target(event).checked }));
$("lid").addEventListener("change", (event) => viewer.set({ lid: target(event).checked }));
$("lamp").addEventListener("change", (event) => viewer.switchLamp(target(event).checked));
$("side").addEventListener("click", () => (viewer.seenFromBehind() ? viewer.front() : viewer.fromBehind()));
viewer.controls.addEventListener("change", () => { $("side").textContent = viewer.seenFromBehind() ? "See the front" : "See the back"; });
$("spread").addEventListener("input", (event) => {
  const before = viewer.spread;
  viewer.set({ spread: Number(target(event).value) / 100 });
  if (!before && viewer.spread) viewer.fromBehind();
  if (!before !== !viewer.spread) update();
});

// ---- Saving

// Switch to other settings. keepTyping leaves alone whatever is half typed in the boxes.
function use(next, keepTyping = false) {
  config = next;
  asMade &&= keepTyping;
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
  const choice = target(event).value;
  target(event).value = "";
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
  ({ config, candidates, runs, problems, batch } = project);
  document.title = `${project.name}: twist puzzle`;
  candidate = project.show;
  buildPanel();
  fillPanel();
  showPresets(project.presets);
  listCommon().catch((error) => say($("best-note"), error.message, true));
  showState();
  showCandidates();
  $("candidates").querySelector('[aria-pressed="true"]')?.scrollIntoView({ block: "nearest" });
  await update();
  watch();
} catch (error) {
  $("notice").textContent = error.message;
}
Object.assign(window, { viewer }); // for the tests, and for poking at in the console
