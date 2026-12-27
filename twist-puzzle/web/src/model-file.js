// Reads the models this app gives out: a ZIP of plates, one 3MF plate, or a GLB. Everything stays in the browser.
// A plate in several colours can hold 100 MB of text, too much for a phone to keep, so it is read a piece at a time.

const OTHER = "This isn't a model from this page. Choose a ZIP, 3MF or GLB file.";
const MILLIMETRES = { micron: .001, millimeter: 1, centimeter: 10, inch: 25.4, foot: 304.8, meter: 1000 };

const view = async (blob) => new DataView(await blob.arrayBuffer());

// The files in a ZIP: a Map from each name to a function that starts unpacking it.
async function unzip(blob) {
  const tail = await view(blob.slice(-65557)); // the list's own address is in the last 22 bytes, before any comment
  let end = tail.byteLength - 22;
  while (end >= 0 && tail.getUint32(end, true) !== 0x06054b50) end -= 1;
  if (end < 0) throw new Error("This file is damaged or wasn't downloaded completely.");
  const start = tail.getUint32(end + 16, true), list = await view(blob.slice(start, start + tail.getUint32(end + 12, true)));
  const files = new Map();
  for (let at = 0; at + 46 <= list.byteLength && list.getUint32(at, true) === 0x02014b50;) {
    const [name, extra, comment] = [28, 30, 32].map((n) => list.getUint16(at + n, true));
    const packed = list.getUint16(at + 10, true) !== 0, size = list.getUint32(at + 20, true), from = list.getUint32(at + 42, true);
    files.set(new TextDecoder().decode(new Uint8Array(list.buffer, at + 46, name)), async () => {
      const head = await view(blob.slice(from, from + 30)), data = from + 30 + head.getUint16(26, true) + head.getUint16(28, true);
      const stream = blob.slice(data, data + size).stream();
      return packed ? stream.pipeThrough(new DecompressionStream("deflate-raw")) : stream;
    });
    at += 46 + name + extra + comment;
  }
  return files;
}

const isModel = (name) => /^3D\/.*\.model$/i.test(name);

/** The models in a download, or null for a saved project ZIP. @param {Blob & { name?: string }} file */
export async function readDownload(file) {
  const start = String.fromCharCode(...new Uint8Array(await file.slice(0, 4).arrayBuffer())), name = file.name ?? "Model";
  if (start === "glTF") return [{ name, open: async () => file }];
  if (start !== "PK\x03\x04") throw new Error(OTHER);
  const files = await unzip(file);
  if ([...files.keys()].some(isModel)) return [{ name, open: async () => file }];
  if (files.has("config.json")) return null;
  const inside = [...files].filter(([one]) => /\.(3mf|glb)$/i.test(one) && !one.startsWith("__MACOSX/"));
  if (!inside.length) throw new Error(OTHER);
  // The tiles come first, and tiles-2 before tiles-10.
  return inside.sort(([a], [b]) => Number(a.startsWith("pins")) - Number(b.startsWith("pins")) || a.localeCompare(b, "en", { numeric: true }))
    .map(([one, unpack]) => ({ name: one, open: async () => new Response(await unpack()).blob() }));
}

/** The models in a file, each with a name and a way to get at it. @param {Blob & { name?: string }} file */
export async function models(file) {
  const plates = await readDownload(file);
  if (!plates) throw new Error("This ZIP contains a saved project. Open it with Open project or model on the Create page.");
  return plates;
}

const attribute = (tag, name) => new RegExp(`\\s${name}\\s*=\\s*["']([^"']*)`).exec(tag)?.[1];
const numbers = (tag, names) => names.map((name) => Number(attribute(tag, name)));

/**
 * The solids in a 3MF file, in millimetres. Each has its corners, its triangles, a colour if it has one, and the places it
 * stands: a list of 3MF transforms, from the innermost outwards.
 * @param {Blob} file @param {AbortSignal} [signal]
 */
export async function solids(file, signal) {
  const files = await unzip(file), name = [...files.keys()].find(isModel);
  if (!name) throw new Error(OTHER);
  const objects = new Map(), colours = new Map(), items = [];
  let object, group, scale = 1;

  function read(tag) {
    const kind = /^<(?:\w+:)?(\w+)/.exec(tag)?.[1];
    if (kind === "vertex") object.corners.push(...numbers(tag, ["x", "y", "z"]).map((one) => one * scale));
    else if (kind === "triangle") object.triangles.push(...numbers(tag, ["v1", "v2", "v3"]));
    else if (kind === "object") {
      object = { corners: [], triangles: [], parts: [], paint: [attribute(tag, "pid"), Number(attribute(tag, "pindex") ?? 0)] };
      objects.set(attribute(tag, "id"), object);
    } else if (kind === "component" || kind === "item") {
      const move = attribute(tag, "transform")?.trim().split(/\s+/).map((one, i) => Number(one) * (i > 8 ? scale : 1));
      (kind === "item" ? items : object.parts).push({ id: attribute(tag, "objectid"), move });
    } else if (kind === "basematerials") colours.set(attribute(tag, "id"), group = []);
    else if (kind === "base") group.push(attribute(tag, "displaycolor")?.slice(0, 7));
    else if (kind === "model") scale = MILLIMETRES[attribute(tag, "unit") ?? "millimeter"] ?? 1;
  }

  const reader = (await files.get(name)()).getReader(), decoder = new TextDecoder();
  for (let rest = ""; ;) {
    const { done, value } = await reader.read();
    if (signal?.aborted) await reader.cancel();
    signal?.throwIfAborted();
    if (done) break;
    const text = rest + decoder.decode(value, { stream: true }), last = text.lastIndexOf(">") + 1;
    for (const [tag] of text.slice(0, last).matchAll(/<[^>]*>/g)) read(tag);
    rest = text.slice(last);
  }

  const found = new Map();
  const place = ({ id, move }, outer, depth = 0) => {
    const one = objects.get(id), moves = move ? [move, ...outer] : outer;
    if (!one || depth > 8) return;
    if (one.triangles.length) {
      if (!found.has(one)) found.set(one, { corners: Float32Array.from(one.corners), triangles: Uint32Array.from(one.triangles),
        colour: colours.get(one.paint[0])?.[one.paint[1]], places: [] });
      found.get(one).places.push(moves);
    }
    for (const part of one.parts) place(part, moves, depth + 1);
  };
  for (const item of items) place(item, []);
  if (!found.size) throw new Error("There is nothing to show in this file.");
  return [...found.values()];
}
