import { ask, url } from "./api.js";
import { AssemblyBoard } from "./assembly-board.js";
import { FlatBoard } from "./flat-board.js";
import { layeredPreview } from "./layers.js";
import { pinnedPreview } from "./pinned-preview.js";

const $ = (id) => document.getElementById(id);
const groups = { board: $("slots"), tray: $("tray") };
const controls = Object.fromEntries(["shuffle", "solve", "rotate", "reference", "check", "twist", "show-pins", "show-layers"].map((id) => [id, $(id)]));
const instruction = "Drag a piece onto the board, or select a piece and its spot.";
const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
const LIFT = 64; // how far above a finger the dragged piece floats, so the finger doesn't hide it
let game, boardView, buttons, selected, lifted, checking, solved, angle, rotation, looseTurn;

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
  $("board-title").textContent = solved ? `Picture ${angle ? "B" : "A"}` : "Build picture A";
  $("status").textContent = message ?? (solved ? "Solved. Turn the board to see picture B."
    : checking ? `${matched} of ${placed} placed correctly. ↻ marks a piece that needs turning.`
    : selected ? "Piece selected. Choose a spot or rotate it." : instruction);
  controls.solve.hidden = solved;
  controls.rotate.disabled = !selected;
  controls.rotate.hidden = document.querySelector(".keys").hidden = solved;
  controls.check.disabled = placed === 0;
  controls.check.hidden = solved;
  controls.twist.hidden = !solved;
  controls.twist.textContent = "Turn to picture B";
  groups.board.hidden = groups.tray.hidden = solved;

  for (const [group, slots] of Object.entries(buttons)) {
    for (const [i, button] of slots.entries()) {
      const tile = game[group][i], onBoard = group === "board";
      const tested = onBoard && checking && tile;
      const result = tested ? (matches(tile, i) ? "yes" : tile.id === i ? "turn" : "no") : "";
      if (result) button.dataset.match = result;
      else delete button.dataset.match;
      button.classList.toggle("occupied", Boolean(tile));
      button.setAttribute("aria-pressed", String(isSelected({ group, i })));
      const description = { yes: "correct", turn: "turn this piece", no: "misplaced" }[result];
      const label = [button.dataset.label, tile ? "piece" : "empty", description].filter(Boolean);
      button.setAttribute("aria-label", label.join(", "));
      const content = button.lastElementChild;
      if (onBoard) content.textContent = { yes: "✓", turn: "↻", no: "×" }[result] ?? "";
      else {
        content.hidden = !tile;
        if (tile) content.src = boardView.thumbnail(tile);
      }
    }
  }
  draw();
}

function draw() {
  const shown = game.board.map((tile, i) => (lifted?.group === "board" && lifted.i === i ? null : tile));
  boardView.draw(shown, solved ? (looseTurn?.degrees ?? angle) : null, rotation);
  if (solved) return;
  buttons.board.forEach((button, i) => {
    const points = boardView.outline(i);
    const left = Math.min(...points.map(([x]) => x)), top = Math.min(...points.map(([, y]) => y));
    const width = Math.max(...points.map(([x]) => x)) - left, height = Math.max(...points.map(([, y]) => y)) - top;
    Object.assign(button.style, { left: `${left}px`, top: `${top}px`, width: `${width}px`, height: `${height}px` });
    const outline = points.map(([x, y]) => `${(x - left) / width * 100}% ${(y - top) / height * 100}%`).join(", ");
    button.style.setProperty("--outline", `polygon(${outline})`);
    button.querySelector("polygon").setAttribute("points", points.map(([x, y]) => `${x - left},${y - top}`).join(" "));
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
      if (group === "board") button.innerHTML = '<svg aria-hidden="true"><polygon /></svg><span aria-hidden="true"></span>';
      else {
        const image = new Image();
        image.alt = "";
        image.draggable = false;
        button.append(image);
      }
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
  const buttonAt = ({ group, i }) => buttons[group][i];
  // The piece lands on the spot under it, which is marked while it moves.
  const aim = (slot) => {
    if (drag.target) buttonAt(drag.target).classList.remove("over");
    drag.target = slot;
    if (slot) buttonAt(slot).classList.add("over");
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
  // Holding a piece picks it up. Android would open its menu for pictures instead, and end the drag.
  workspace.addEventListener("contextmenu", (event) => {
    if (!drag) return;
    event.preventDefault();
    if (drag.image || solved) return;
    selected = drag.source;
    skipClick = true;
    update();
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
      selected = lifted = drag.source;
      buttonAt(lifted).classList.add("lifted");
      update();
    }
    const x = event.clientX, y = event.clientY - (event.pointerType === "mouse" ? 0 : LIFT);
    Object.assign(drag.image.style, { left: `${x}px`, top: `${y}px` });
    aim(slotAt(document.elementFromPoint(x, y)));
  });
  const release = (event) => {
    if (drag?.pointer !== event.pointerId) return;
    const { image, source, target, game: before } = drag;
    if (image) {
      aim(null);
      image.remove();
      buttonAt(source).classList.remove("lifted");
      lifted = null;
      skipClick = true;
    }
    drag = null;
    if (!image) return;
    if (event.type === "pointerup" && target && !solved && before === game) swap(source, target);
    else draw();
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
  controls.twist.textContent = `Turn to picture ${angle ? "A" : "B"}`;
  $("board-title").textContent = `Picture ${angle ? "B" : "A"}`;
  $("status").textContent = `Solved. Showing picture ${angle ? "B" : "A"}.`;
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
    if (!release) {
      document.querySelector(".editor-link").textContent = $("create-first").textContent = "Open editor";
      $("print-link").remove();
    }
    const entry = candidates.find((one) => one.seed === chosen);
    const run = runs.find((one) => one.first === entry?.run);
    if (!entry?.finished || entry.ridges !== "v" || !run?.config) {
      throw new Error("Choose a finished diagonal V-ridge puzzle in the editor to start assembling.");
    }
    const model = `jigsaw/${chosen}.glb`;
    const suffix = release ? `?r=${revision}` : "";
    const imageUrl = (view) => url(`candidates/${chosen}/${view}.png${suffix}`);
    const bytes = await ask("GET", model + suffix);
    let flat = false;
    try {
      boardView = await AssemblyBoard.load($("board"), bytes);
    } catch (error) {
      if (!release) throw error;
      boardView = await FlatBoard.load($("board"), bytes, ["a", "b"].map(imageUrl));
      flat = true;
      $("hint").prepend("Playing in 2D, because this browser can't show 3D. ");
      $("hint").dataset.flat = $("stage").dataset.flat = "";
    }
    buttons = makeButtons();
    newGame();
    new ResizeObserver(draw).observe($("stage"));
    $("loading").hidden = true;
    $("workspace").setAttribute("aria-busy", "false");
    $("model-download").href = url(model);
    $("model-download").hidden = Boolean(release);
    controls.shuffle.disabled = controls.solve.disabled = controls.reference.disabled = controls["show-pins"].disabled = controls["show-layers"].disabled = false;
    const showPins = pinnedPreview($, () => release
      ? ask("GET", `${model}${suffix}&clearance=true`)
      : ask("POST", "model", { candidate: chosen, config: run.config }));
    if (release) {
      controls["show-layers"].hidden = true;
      controls["show-pins"].textContent = $("pinned-title").textContent = "Hinged model";
      controls["show-pins"].hidden = true;
    }
    $("layers-download").href = url(`${model}?clearance=true`);
    $("layers-cura").href = url(`jigsaw/${chosen}/cura.zip`);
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
    for (const id of ["progress", "status", "rotate", "check", "hint", "tray"]) $(id).hidden = true;
    document.querySelector(".more").hidden = true;
    $("create-first").hidden = false;
    $("workspace").setAttribute("aria-busy", "false");
  }
}

start();
