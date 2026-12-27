// The window that shows a model before it is downloaded, or after.
import { $ } from "./dom.js";
import { models } from "./model-file.js";

const NAMES = { "pins.3mf": "Pins" };
const nameOf = (file) => NAMES[file] ?? file.replace(/^tiles-(\d+)\.3mf$/, "Tiles, plate $1").replace(/^pins-(\d+)\.3mf$/, "Pins, plate $1");
const dialog = $("model-window"), choice = $("plate"), note = $("plate-note");
let viewer, found, bed, request, save;

async function showPlate() {
  request?.abort();
  const { signal } = request = new AbortController(), one = found[choice.selectedIndex];
  note.textContent = "Opening the model…";
  $("plate-size").textContent = "";
  try {
    const { x, y, z } = await viewer.show(one, bed, signal);
    note.textContent = "";
    $("plate-size").textContent = `${[x, y, z].map((side) => side.toFixed(side < 10 ? 1 : 0)).join(" × ")} mm`;
  } catch (error) {
    if (!signal.aborted) note.textContent = error.message;
  }
}

/**
 * Show a model. Problems with the file itself are thrown before the window opens, so the page can explain them.
 * @param {Blob & { name?: string }} file @param {string} title
 * @param {{ bed?: { width: number, depth: number }, download?: () => void }} [options]
 */
export async function showModel(file, title, options = {}) {
  await showPlates(await models(file), title, options);
}

/**
 * @param {Awaited<ReturnType<typeof models>>} plates @param {string} title
 * @param {{ bed?: { width: number, depth: number }, download?: () => void }} [options]
 */
export async function showPlates(plates, title, options = {}) {
  const { ModelViewer } = await import("./model-viewer.js");
  found = plates;
  ({ bed, download: save } = options);
  $("model-title").textContent = title;
  choice.replaceChildren(...found.map(({ name }) => new Option(nameOf(name))));
  choice.closest("label").hidden = found.length < 2;
  $("plate-download").hidden = !save;
  dialog.showModal();
  try {
    viewer ??= new ModelViewer($("plate-view"));
  } catch {
    choice.closest("label").hidden = true;
    note.textContent = "This browser can't show 3D models.";
    return;
  }
  viewer.resize();
  await showPlate();
}

choice.addEventListener("change", showPlate);
$("plate-home").addEventListener("click", () => viewer?.home());
$("plate-download").addEventListener("click", () => save());
dialog.addEventListener("close", () => { // a big plate takes a lot of a phone's memory
  request?.abort();
  viewer?.clear();
  found = save = null;
});
