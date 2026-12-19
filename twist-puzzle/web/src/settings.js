// What each setting is called on the page, and in the middle of a sentence if its label doesn't suit one.
// A setting missing from this list still appears, under its own name.
const mm = { unit: "mm", step: 0.1 };
const whole = { step: 1, whole: true };
const words = { text: true };

export const GROUPS = [
  { title: "Characters", place: "characters", fields: {
    "picture.prompt_a": { label: "Character A, at 0°", ...words },
    "picture.image_a": { label: "Picture of A", picture: true },
    "picture.prompt_b": { label: "Character B, at 90°", ...words },
    "picture.image_b": { label: "Picture of B", picture: true },
    "picture.style": { label: "Style and colours, for both", ...words },
    "picture.own": { label: "With two pictures of your own", spoken: "how your two pictures are used", choices: {
      inset: "One large, one small", ridges: "Both whole, on saw-blade tiles", vridges: "Both whole, on diagonal V-ridges", inks: "Both whole, in two inks with a blue lamp", keep: "Both the same size, side by side", redraw: "Paint a new picture like them" } },
    "picture.smaller": { label: "If one is small, it is", spoken: "which picture is small", choices: { a: "Character A", b: "Character B" } },
    "picture.lid": { label: "Lid, if one is small", spoken: "the lid", choices: { none: "No lid", frame: "Centre plug and pattern frame" } },
  } },
  { place: "make-settings", fields: {
    "making.batch": { label: "Pictures in a batch", ...whole },
  } },
  { place: "proof-settings", fields: {
    "making.paper": { label: "Paper", choices: { letter: "Letter", a4: "A4" } },
  } },
  { place: "filament-settings", fields: {
    "filament.colours": { label: "Filament colours, 0 for full colour", spoken: "the number of filament colours", ...whole },
    "filament.filaments": { label: "Your filaments, as hex codes (optional)", spoken: "your filaments", ...words, line: true },
  } },
  { title: "Puzzle", fields: {
    "puzzle.rows": { label: "Rows", ...whole },
    "puzzle.cols": { label: "Columns", ...whole },
    "puzzle.tile": { label: "Tile size", ...mm, step: 1 },
  } },
  { title: "Hinges", advanced: true, fields: {
    "puzzle.face_gap": { label: "Gap between faces", ...mm },
    "puzzle.plate": { label: "Face plate thickness", ...mm },
    "puzzle.layer": { label: "Hinge layer height", ...mm },
    "puzzle.layer_gap": { label: "Gap above each lug", ...mm },
    "puzzle.lug_radius": { label: "Lug radius", ...mm },
    "puzzle.lug_clearance": { label: "Space around each lug", ...mm },
    "puzzle.min_wall": { label: "Thinnest wall", ...mm },
  } },
  { title: "Pins", advanced: true, fields: {
    "puzzle.pin": { label: "Pin diameter", ...mm },
    "puzzle.pin_grip": { label: "Tight hole is smaller by", ...mm, step: 0.05 },
    "puzzle.pin_slack": { label: "Loose hole is bigger by", ...mm, step: 0.05 },
    "puzzle.head": { label: "Pin head diameter", ...mm },
    "puzzle.head_height": { label: "Pin head height", ...mm },
    "puzzle.head_clearance": { label: "Space around the head", ...mm },
  } },
  { title: "Ridged tiles", advanced: true, fields: {
    "puzzle.ridge_width": { label: "Ridge width", ...mm, step: 0.25 },
    "puzzle.ridge_height": { label: "Ridge height, as a multiple of the width", spoken: "ridge height", step: 0.1 },
    "puzzle.ridge_lean": { label: "Lean of the steep walls, saw-blades only", spoken: "lean of the steep walls", unit: "°", step: 1 },
    "puzzle.ridge_tip": { label: "Rounded tips, V-ridges only", spoken: "the rounded tips", ...mm, step: 0.1 },
  } },
  { title: "Filament colours", advanced: true, fields: {
    "filament.narrowest": { label: "Narrowest patch of one colour", ...mm },
    "filament.dot": { label: "Dot size, when working out the colours", spoken: "the dot size", ...mm, step: 0.05 },
    "filament.depth": { label: "How deep the colours go into each face", spoken: "how deep the colours go", ...mm, step: 0.2 },
    "filament.bed": { label: "Printer bed, shorter side", spoken: "the printer bed", ...mm, step: 1 },
  } },
  { title: "Lid", advanced: true, fields: {
    "puzzle.lid_plate": { label: "Lid thickness", ...mm },
    "puzzle.lid_play": { label: "Space around the lid", ...mm },
  } },
  { title: "Making the picture", advanced: true, fields: {
    "picture.avoid": { label: "Things to avoid", ...words },
    "picture.model": { label: "Image model", ...words, line: true },
    "picture.size": { label: "Working size", unit: "px", ...whole, step: 8 },
    "picture.balance": { label: "Share of the work for A", step: 0.05 },
    "picture.inset_size": { label: "Size of the small picture, as a share of the puzzle", step: 0.05 },
    "picture.centred": { label: "Pull of the small picture to the middle, without a lid", spoken: "pull of the small picture to the middle", step: 0.1 },
    "picture.yellow": { label: "Strength of B's yellow ink, two-ink tiles", spoken: "the strength of the yellow ink", step: 0.05 },
    "picture.apart": { label: "Space between own pictures of the same size", step: 0.5 },
    "picture.touch_up": { label: "Touch-up of own pictures, not redrawn", step: 0.05 },
    "picture.evenness": { label: "Colour matching, own pictures of the same size or redrawn", step: 0.1 },
    "picture.contrast": { label: "Contrast boost, own pictures redrawn", step: 0.1 },
    "picture.rough_steps": { label: "Rough-in steps", ...whole, step: 50 },
    "picture.guidance": { label: "Rough-in guidance", step: 5 },
    "picture.keep_noise": { label: "Noise kept in the rough-in", step: 0.05 },
    "picture.clean_up": { label: "Clean-up method", choices: { together: "Both views together", paper: "Each view alone, as in the paper" } },
    "picture.rounds": { label: "Clean-up rounds", ...whole },
    "picture.round_steps": { label: "Steps per round, paper method only", ...whole, step: 50 },
    "picture.strength_start": { label: "Repaint strength, first round", step: 0.05 },
    "picture.strength_own": { label: "First round, own pictures redrawn", step: 0.05 },
    "picture.strength_end": { label: "Repaint strength, last round", step: 0.05 },
    "picture.clean_guidance": { label: "Clean-up guidance", step: 0.5 },
    "picture.clean_steps": { label: "Clean-up steps", ...whole },
  } },
];

export const get = (config, path) => path.split(".").reduce((at, key) => at[key], config);

export function put(config, path, value) {
  const [group, name] = path.split(".");
  return { ...config, [group]: { ...config[group], [name]: value } };
}

export const same = (one, two) => JSON.stringify(one) === JSON.stringify(two);

const find = (path) => GROUPS.map((group) => group.fields[path]).find(Boolean);
export const label = (path) => find(path)?.label ?? path.split(".")[1].replaceAll("_", " ");
export const spoken = (path) => find(path)?.spoken ?? label(path)[0].toLowerCase() + label(path).slice(1);

// The groups to show, with any setting this page doesn't know about added at the end.
export function groupsFor(config) {
  const known = new Set(GROUPS.flatMap((group) => Object.keys(group.fields)));
  const extra = Object.entries(config).flatMap(([group, values]) =>
    Object.keys(values).map((name) => `${group}.${name}`).filter((path) => !known.has(path)));
  if (!extra.length) return GROUPS;
  const fields = Object.fromEntries(extra.map((path) =>
    [path, typeof get(config, path) === "string" ? { label: label(path), ...words } : { label: label(path), step: 0.1 }]));
  return [...GROUPS, { title: "Other", advanced: true, fields }];
}

// What the person typed, or the reason it can't be used.
export function parse(field, text) {
  if (field.text || field.choices || field.picture) return { value: text };
  const value = Number(text);
  if (text.trim() === "" || !Number.isFinite(value)) return { error: "Enter a number." };
  if (field.whole && !Number.isInteger(value)) return { error: "Enter a whole number." };
  return { value };
}
