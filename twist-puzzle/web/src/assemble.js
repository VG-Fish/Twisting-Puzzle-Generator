import { ask } from "./api.js";
import { AssemblyBoard } from "./assembly-board.js";
import { FlatBoard } from "./flat-board.js";
import { layeredPreview } from "./layers.js";
import { pinnedPreview } from "./pinned-preview.js";

const $ = (id) => document.getElementById(id);
const groups = { board: $("slots"), tray: $("tray") };
const controls = Object.fromEntries(["shuffle", "solve", "rotate", "reference", "check", "twist", "show-pins", "show-layers"].map((id) => [id, $(id)]));
const instruction = "Drag a piece onto the board, or select a piece and its spot.";
const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
let game, boardView, buttons, selected, checking, solved, angle, rotation, looseTurn;

function newGame() {
  const count = boardView.tiles.length;
  const tray = Array.from({ length: count }, (_, id) => ({ id, turns: Math.floor(Math.random() * 4) }));
  // Fisher–Yates gives each tile one random position in the tray.
  for (let i = count - 1; i > 0; i--) {
    const other = Math.floor(Math.random() * (i + 1));
    [tray[i], tray[other]] = [tray[other], tray[i]];
  }
  game = { tray, board: Array(count).fill(null) };
  selected = null;
  rotation = null;
  looseTurn = null;
  checking = solved = false;
  angle = 0;
  update();
}

const tileAt = ({ group, i }) => game[group][i];
const matches = (tile, i) => tile?.id === i && tile.turns === 0;
const isSelected = ({ group, i }) => selected?.group === group && selected.i === i;

function swap(from, to) {
  if (from.group === to.group && from.i === to.i) return;
  [game[from.group][from.i], game[to.group][to.i]] = [tileAt(to), tileAt(from)];
  checking = false;
  solved = game.board.every(matches);
  selected = !solved && to.group === "board" ? to : null;
  update();
  if (solved) controls.twist.focus();
  else buttons[to.group][to.i].focus({ preventScroll: true });
}

function select(slot) {
  if (solved) return;
  if (isSelected(slot)) selected = null;
  else if (selected && (!tileAt(slot) || (selected.group === "tray" && slot.group === "board"))) return swap(selected, slot);
  else if (tileAt(slot)) selected = slot;
  update();
}

function update(message) {
  const placed = game.board.filter(Boolean).length;
  const total = game.board.length;
  $("progress").textContent = `${placed} / ${total} placed`;
  $("remaining").textContent = `${total - placed} remaining`;
  const matched = checking ? game.board.filter(matches).length : 0;
  $("status").textContent = message ?? (solved ? "Puzzle assembled. Turn the board to reveal picture B."
    : checking ? `${matched} of ${placed} placed correctly. ↻ marks a piece that needs turning.`
    : selected ? "Piece selected. Choose a spot or rotate it." : instruction);
  controls.solve.disabled = solved;
  controls.rotate.disabled = !selected;
  controls.check.disabled = placed === 0;
  controls.check.hidden = solved;
  controls.twist.hidden = !solved;
  controls.twist.firstChild.textContent = "Turn to picture B ";
  groups.board.hidden = solved;

  for (const [group, slots] of Object.entries(buttons)) {
    for (const [i, button] of slots.entries()) {
      const tile = game[group][i], onBoard = group === "board";
      const tested = onBoard && checking && tile;
      const result = tested ? (matches(tile, i) ? "yes" : "no") : "";
      const turn = tested && tile.id === i && result === "no";
      if (result) button.dataset.match = result;
      else delete button.dataset.match;
      button.classList.toggle("occupied", Boolean(tile));
      button.setAttribute("aria-pressed", String(isSelected({ group, i })));
      const description = turn ? "turn this piece" : { yes: "correct", no: "misplaced" }[result];
      const label = [button.dataset.label, tile ? "piece" : "empty", description].filter(Boolean);
      button.setAttribute("aria-label", label.join(", "));
      const content = button.firstElementChild;
      if (onBoard) content.textContent = tested ? (turn ? "↻" : result === "yes" ? "✓" : "×") : tile ? "" : "+";
      else {
        content.hidden = !tile;
        if (tile) content.src = boardView.thumbnail(tile);
      }
    }
  }
  draw();
}

function draw() {
  boardView.draw(game.board, solved ? (looseTurn?.degrees ?? angle) : null, rotation);
  if (solved) return;
  buttons.board.forEach((button, i) => {
    const points = boardView.outline(i);
    const left = Math.min(...points.map(([x]) => x)), top = Math.min(...points.map(([, y]) => y));
    const width = Math.max(...points.map(([x]) => x)) - left, height = Math.max(...points.map(([, y]) => y)) - top;
    Object.assign(button.style, { left: `${left}px`, top: `${top}px`, width: `${width}px`, height: `${height}px` });
    const outline = points.map(([x, y]) => `${(x - left) / width * 100}% ${(y - top) / height * 100}%`).join(", ");
    button.style.setProperty("--outline", `polygon(${outline})`);
  });
}

function makeButtons() {
  const { cols } = boardView.puzzle;
  return Object.fromEntries(Object.entries(groups).map(([group, container]) => {
    const slots = boardView.tiles.map((_, i) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = `${group}-slot`;
      button.dataset.slot = i;
      button.dataset.group = group;
      button.dataset.label = group === "board" ? `Row ${Math.floor(i / cols) + 1}, column ${i % cols + 1}` : `Tray space ${i + 1}`;
      const content = document.createElement(group === "board" ? "span" : "img");
      if (group === "board") content.setAttribute("aria-hidden", "true");
      else { content.alt = ""; content.draggable = false; }
      button.append(content);
      return button;
    });
    container.replaceChildren(...slots);
    return [group, slots];
  }));
}

function connectDragging() {
  let drag, skipClick;
  const slotAt = (node) => {
    const button = node?.closest("[data-slot]");
    return button ? { group: button.dataset.group, i: Number(button.dataset.slot) } : null;
  };
  const workspace = $("workspace");
  workspace.addEventListener("click", (event) => {
    const slot = slotAt(event.target);
    if (slot && !(skipClick && event.detail > 0)) select(slot);
    skipClick = false;
  });
  workspace.addEventListener("pointerdown", (event) => {
    skipClick = false;
    const source = slotAt(event.target);
    if (!source || !tileAt(source) || !event.isPrimary || event.button !== 0) return;
    drag = { game, source, pointer: event.pointerId, x: event.clientX, y: event.clientY };
  });
  document.addEventListener("pointermove", (event) => {
    if (drag?.pointer !== event.pointerId) return;
    if (drag.game !== game) return;
    if (!drag.image) {
      if (Math.hypot(event.clientX - drag.x, event.clientY - drag.y) < 7) return;
      const image = document.createElement("img");
      image.alt = "";
      image.className = "drag-ghost";
      image.src = boardView.thumbnail(tileAt(drag.source));
      document.body.append(image);
      drag.image = image;
      selected = drag.source;
      update();
    }
    Object.assign(drag.image.style, { left: `${event.clientX}px`, top: `${event.clientY}px` });
  });
  const release = (event) => {
    if (drag?.pointer !== event.pointerId) return;
    const { image, source, game: before } = drag;
    drag = null;
    if (!image) return;
    image.remove();
    skipClick = true;
    const target = event.type === "pointerup" && slotAt(document.elementFromPoint(event.clientX, event.clientY));
    if (target && !solved && before === game) swap(source, target);
  };
  document.addEventListener("pointerup", release);
  document.addEventListener("pointercancel", release);
}

function rotate() {
  if (!selected) return;
  const slot = selected, tile = tileAt(slot);
  const before = tile.turns;
  tile.turns = (tile.turns + 1) % 4;
  checking = false;
  solved = game.board.every(matches);
  if (solved) {
    selected = rotation = null;
  } else if (slot.group === "board" && !reducedMotion.matches) {
    const previous = rotation?.id === tile.id ? rotation : null;
    const from = previous?.degrees ?? -90 * before;
    const spin = rotation = { id: tile.id, degrees: from, target: (previous?.target ?? from) - 90 };
    const start = performance.now();
    const step = (now) => {
      if (rotation !== spin) return;
      const progress = Math.min(1, (now - start) / 180);
      spin.degrees = from + (spin.target - from) * progress;
      if (progress < 1) requestAnimationFrame(step);
      else rotation = null;
      draw();
    };
    requestAnimationFrame(step);
  }
  update(solved ? undefined : "Piece turned 90° clockwise.");
  if (slot.group === "tray" && !reducedMotion.matches) {
    const image = buttons.tray[slot.i].firstElementChild;
    image.getAnimations().forEach((animation) => animation.cancel());
    image.animate([{ transform: "rotate(-90deg)" }, { transform: "rotate(0)" }], { duration: 180, easing: "ease-out" });
  }
  if (solved) controls.twist.focus();
}

function autoSolve() {
  const count = game.board.length;
  game = { board: Array.from({ length: count }, (_, id) => ({ id, turns: 0 })), tray: Array(count).fill(null) };
  selected = rotation = null;
  checking = false;
  solved = true;
  angle = 0;
  update();
  controls.twist.focus();
}

function turnLooseBoard() {
  const from = looseTurn?.degrees ?? angle;
  angle = 90 - angle;
  controls.twist.firstChild.textContent = `Turn to picture ${angle ? "A" : "B"} `;
  $("status").textContent = `Puzzle assembled. Showing picture ${angle ? "B" : "A"}.`;
  if (reducedMotion.matches) {
    looseTurn = null;
    draw();
    return;
  }
  const turn = looseTurn = { degrees: from, target: angle };
  const start = performance.now();
  const tick = (now) => {
    if (looseTurn !== turn) return;
    const part = Math.min((now - start) / 650, 1);
    turn.degrees = from + (turn.target - from) * part * part * (3 - 2 * part);
    if (part < 1) requestAnimationFrame(tick);
    else looseTurn = null;
    draw();
  };
  requestAnimationFrame(tick);
}

async function start() {
  try {
    const { release, revision, chosen, candidates, runs } = await ask("GET", "project");
    const entry = candidates.find((one) => one.seed === chosen);
    const run = runs.find((one) => one.first === entry?.run);
    if (!entry?.finished || entry.ridges !== "v" || !run?.config) {
      throw new Error("Choose a finished diagonal V-ridge puzzle in the editor to start assembling.");
    }
    const model = `jigsaw/${chosen}.glb`;
    const suffix = release ? `?r=${revision}` : "";
    const imageUrl = (view) => `/api/candidates/${chosen}/${view}.png${suffix}`;
    const bytes = await ask("GET", model + suffix);
    let flat = false;
    try {
      boardView = await AssemblyBoard.load($("board"), bytes);
    } catch (error) {
      if (!release) throw error;
      boardView = await FlatBoard.load($("board"), bytes, ["a", "b"].map(imageUrl));
      flat = true;
      $("hint").textContent = "Playing in 2D. Select a piece and press R to rotate it.";
    }
    buttons = makeButtons();
    newGame();
    new ResizeObserver(draw).observe($("stage"));
    $("loading").hidden = true;
    $("workspace").setAttribute("aria-busy", "false");
    $("model-download").href = `/api/${model}`;
    $("model-download").hidden = Boolean(release);
    controls.shuffle.disabled = controls.reference.disabled = controls["show-pins"].disabled = controls["show-layers"].disabled = false;
    const showPins = pinnedPreview($, () => release
      ? ask("GET", `${model}${suffix}&clearance=true`)
      : ask("POST", "model", { candidate: chosen, config: run.config }));
    if (release) {
      document.querySelector(".editor-link").textContent = "Create";
      controls["show-layers"].hidden = true;
      controls["show-pins"].textContent = "Adjusted hinged model";
      controls["show-pins"].hidden = true;
      $("pinned-title").textContent = "Adjusted hinged model";
    }
    $("layers-download").href = `/api/${model}?clearance=true`;
    $("layers-cura").href = `/api/jigsaw/${chosen}/cura.zip`;
    const showLayers = release ? showPins : layeredPreview($, boardView, () => Promise.all([
      ask("POST", "model", { config: { puzzle: boardView.puzzle } }),
      ask("GET", `${model}?bases=true`),
      ask("GET", `${model}?clearance=true`).catch((error) => error),
    ]));
    controls.shuffle.addEventListener("click", newGame);
    controls.solve.addEventListener("click", () => { autoSolve(); if (!release) showPins(); });
    if (release && !flat) {
      const syncSolve = new MutationObserver(() => { controls["show-pins"].hidden = !solved; });
      syncSolve.observe(controls.twist, { attributes: true, attributeFilter: ["hidden"] });
    }
    controls["show-pins"].addEventListener("click", showPins);
    controls["show-layers"].addEventListener("click", showLayers);
    controls.check.addEventListener("click", () => { checking = true; update(); });
    controls.rotate.addEventListener("click", rotate);
    controls.twist.addEventListener("click", turnLooseBoard);
    controls.reference.addEventListener("click", () => {
      $("guide-image").src = imageUrl("a");
      $("guide").showModal();
    });
    document.addEventListener("keydown", (event) => {
      if (event.key.toLowerCase() === "r" && !event.metaKey && !event.ctrlKey && !event.altKey && !document.querySelector("dialog[open]")) rotate();
    });
    connectDragging();
    if (new URLSearchParams(location.search).get("view") === "layers") showLayers();
  } catch (error) {
    $("loading").textContent = error.message;
    $("workspace").setAttribute("aria-busy", "false");
  }
}

start();
