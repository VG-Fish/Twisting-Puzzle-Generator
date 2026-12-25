import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { direction } from "./seat.js";
import { pose, sign, sizes } from "./twist.js";

const radians = THREE.MathUtils.degToRad;
const ease = THREE.MathUtils.smoothstep;
const mix = THREE.MathUtils.lerp;
const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

class LayerView {
  constructor(canvas, board, base, matching, clearance, markerCount) {
    this.canvas = canvas;
    this.puzzle = board.puzzle;
    this.clearance = clearance?.userData.clearance;
    this.capSeat = clearance?.userData.cap_seat;
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    this.camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 1, 10000);
    this.camera.up.set(0, 0, 1);

    this.orbit = new OrbitControls(this.camera, canvas);
    this.orbit.enablePan = false;
    this.orbit.minZoom = 0.65;
    this.orbit.maxZoom = 3;
    this.orbit.addEventListener("change", () => this.draw());
    this.scene = new THREE.Scene();
    const sun = new THREE.DirectionalLight(0xfff6e5, 2.5);
    sun.position.set(-2, -3, 5);
    this.scene.add(base, sun, new THREE.HemisphereLight(0xfff8e9, 0x9cbbad, 1.7));

    const bases = [0x8cb3ab, 0x477d79].map((color) => new THREE.MeshStandardMaterial({ color, roughness: 0.88 }));
    this.blockedBase = new THREE.MeshStandardMaterial({ color: 0xaf4c38, roughness: 0.88 });
    const edges = new THREE.MeshStandardMaterial({ color: 0xceb891, roughness: 0.78 });
    const blockedEdges = new THREE.MeshStandardMaterial({ color: 0xe65637, roughness: 0.78 });
    const blockedFaces = new Map();
    const painted = new Map();
    const capLayers = (cap, bodyName, faceNames) => {
      if (!cap) return null;
      const body = cap.getObjectByName(bodyName);
      const faces = faceNames.map((name) => {
        const face = cap.getObjectByName(name);
        const { map } = face.material;
        if (!painted.has(map)) {
          map.anisotropy = this.renderer.capabilities.getMaxAnisotropy();
          painted.set(map, new THREE.MeshBasicMaterial({ map }));
          blockedFaces.set(map, new THREE.MeshBasicMaterial({ map, color: 0xffad8b }));
        }
        return { face, map };
      });
      cap.rotation.set(0, 0, 0);
      return { cap, body, faces };
    };
    const { cols, tile, plate } = this.puzzle;
    this.tiles = board.tiles.map((piece, i) => {
      const row = Math.floor(i / cols), col = i % cols;
      const carrier = base.getObjectByName(piece.name);
      const shaped = matching.getObjectByName(`${piece.name}_matching_base`);
      const adjusted = clearance?.getObjectByName(`${piece.name}_matching_base`);
      const clearName = `${piece.name}_cap`;
      const basePaint = bases[Number(sign(row, col) < 0)];
      const squareMeshes = [];
      const originalCap = capLayers(piece.clone(), `${piece.name}_body`, [`${piece.name}_face`]);
      const clearCap = capLayers(clearance?.getObjectByName(clearName), `${clearName}_body`,
        [`${clearName}_face_a`, `${clearName}_face_b`]);
      carrier.traverse((mesh) => {
        if (mesh.isMesh && !mesh.name.startsWith("pin_")) {
          mesh.material = basePaint;
          squareMeshes.push(mesh);
        }
      });
      carrier.add(originalCap.cap, shaped);
      if (clearCap) {
        adjusted.material = basePaint;
        carrier.add(clearCap.cap, adjusted);
      }
      return { row, col, carrier, originalCap, clearCap, shaped, adjusted, basePaint, squareMeshes };
    });
    this.paintCap = ({ faces, body }, blocked) => {
      for (const { face, map } of faces) face.material = (blocked ? blockedFaces : painted).get(map);
      body.material = blocked ? blockedEdges : edges;
    };

    const glow = new THREE.MeshBasicMaterial({ color: 0xff593c });
    const ring = new THREE.RingGeometry(tile * 0.019, tile * 0.052, 24);
    this.markers = Array.from({ length: markerCount }, () => {
      const mark = new THREE.Mesh(ring, glow);
      mark.visible = false;
      this.scene.add(mark);
      return mark;
    });
    this.markerHeight = plate + board.top + 1.2;
    this.explodedGap = tile * 1.15;
    this.span = Math.max(...sizes(this.puzzle).open);
    this.separation = 0;
    this.orbit.target.z = plate;
    new ResizeObserver(() => this.fit()).observe(canvas.parentElement);
  }

  place(degrees, separation, contacts, matched, adjustedOutlines) {
    const lifted = ease(separation, 0, 0.55);
    const spread = 0.55 * ease(separation, 0.32, 1);
    const { plate } = this.puzzle;
    const blocked = new Set();
    contacts.forEach(([a, b]) => { blocked.add(a); blocked.add(b); });
    this.tiles.forEach((piece, i) => {
      const { row, col, carrier, originalCap, clearCap, shaped, adjusted, basePaint, squareMeshes } = piece;
      originalCap.cap.visible = !adjustedOutlines;
      if (clearCap) {
        clearCap.cap.visible = adjustedOutlines;
        adjusted.visible = adjustedOutlines;
      }
      const layers = adjustedOutlines ? clearCap : originalCap;
      const seat = adjustedOutlines ? this.capSeat : plate;
      const [x, y, turn] = pose(row, col, degrees, this.puzzle);
      const angle = radians(turn);
      carrier.position.set(x, y, 0);
      carrier.rotation.z = angle;
      layers.cap.position.set(spread * (x * Math.cos(angle) + y * Math.sin(angle)),
        spread * (y * Math.cos(angle) - x * Math.sin(angle)), seat + lifted * this.explodedGap);
      shaped.visible = !adjustedOutlines && matched;
      shaped.material = matched && blocked.has(i) ? this.blockedBase : basePaint;
      for (const mesh of squareMeshes) mesh.visible = !adjustedOutlines && !matched;
      this.paintCap(layers, separation === 0 && blocked.has(i));
    });
    this.markers.forEach((mark, i) => {
      const hit = contacts[i];
      mark.visible = Boolean(hit);
      if (hit) mark.position.set(hit[2], hit[3], separation ? plate + 1.2 : this.markerHeight);
    });
    if (separation !== this.separation) {
      const target = plate + lifted * this.explodedGap / 2;
      this.camera.position.z += target - this.orbit.target.z;
      this.orbit.target.z = target;
      this.separation = separation;
      this.orbit.update();
      this.fit();
    }
    this.draw();
  }

  look(down, aside) {
    this.camera.zoom = 1;
    this.camera.updateProjectionMatrix();
    this.camera.position.copy(direction(down, aside)).multiplyScalar(this.span * 2).add(this.orbit.target);
    this.orbit.update();
    this.draw();
  }

  fit() {
    const { clientWidth: width, clientHeight: height } = this.canvas;
    if (!width || !height) return;
    const aspect = width / height;
    const half = this.span * Math.max(0.85 + 0.44 * this.separation, (1.22 + 0.55 * this.separation) / aspect) / 2;
    Object.assign(this.camera, { left: -half * aspect, right: half * aspect, top: half, bottom: -half });
    this.camera.updateProjectionMatrix();
    const ratio = this.renderer.getPixelRatio();
    if (this.canvas.width !== Math.floor(width * ratio) || this.canvas.height !== Math.floor(height * ratio)) {
      this.renderer.setSize(width, height, false);
    }
    this.draw();
  }

  draw() {
    if (this.frame) return;
    this.frame = requestAnimationFrame(() => {
      this.frame = null;
      if (this.canvas.clientWidth) this.renderer.render(this.scene, this.camera);
    });
  }
}

export function layeredPreview($, board, requestBases) {
  const dialog = $("layers"), loading = $("layers-loading"), controls = $("layers-controls");
  const slider = $("layers-timeline"), play = $("layers-play"), separate = $("layers-separate"), hinges = $("layers-hinges");
  const firstCollision = $("layers-first-contact"), match = $("layers-match"), compare = $("layers-compare");
  const note = $("layers-note"), download = $("layers-download"), cura = $("layers-cura");
  const poses = board.model.userData.twist_contacts;
  const last = poses.length - 1;
  const first = poses.findIndex((hits) => hits.length);
  const angleAt = (index) => index * 90 / last;
  slider.max = last;
  if (first !== -1) firstCollision.textContent = `First collision · ${angleAt(first)}°`;
  const band = (index) => poses[index].length ? "var(--contact)" : "var(--border)";
  const stops = [];
  for (let i = 1; i <= last; i++) {
    if (band(i) === band(i - 1)) continue;
    const boundary = (i - 0.5) / last * 100;
    stops.push(`${band(i - 1)} ${boundary}%`, `${band(i)} ${boundary}%`);
  }
  const bands = $("layers-bands");
  const originalBands = `linear-gradient(to right, ${band(0)} 0%, ${stops.concat(`${band(last)} 100%`).join(", ")})`;

  let viewer, pending, opening, frame, clearanceError, adjustedOutlines;
  let index = 0, separation = 0, destination, playing, separated, underside, matched = false;

  function updateOutlineControls() {
    compare.hidden = !viewer.clearance;
    compare.textContent = adjustedOutlines ? "Compare original outlines" : "Use adjusted outlines";
    download.hidden = cura.hidden = !adjustedOutlines;
    match.hidden = adjustedOutlines;
    firstCollision.hidden = adjustedOutlines || first === -1;
    bands.style.background = adjustedOutlines ? "var(--border)" : originalBands;
    note.textContent = adjustedOutlines
      ? `${viewer.clearance.rounded_seams} rounded seams. Digital clearance verified from 0° to 90°, including the pins.`
      : "Red bands show interference in the original outlines.";
    if (clearanceError) note.textContent += ` Adjusted outlines unavailable. ${clearanceError.message}`;
  }

  function redraw() {
    const degrees = angleAt(index);
    const contacts = adjustedOutlines || (separation && !matched) ? [] : poses[index];
    viewer.place(degrees, separation, contacts, matched, adjustedOutlines);
    const count = contacts.length;
    const parts = matched ? (separation ? "base" : "cap and base") : "cap";
    const description = count
      ? `${count} ${parts} ${count === 1 ? "pair overlaps" : "pairs overlap"} at this angle. Rings mark the contact points.`
      : separation ? "Caps are lifted and spread out so you can compare them with their bases."
        : adjustedOutlines ? "The adjusted caps and bases clear each other through the full twist."
          : matched ? "The cap and base outlines clear each other at this angle." : "The ridge caps clear each other at this angle.";
    const caption = $("layers-caption");
    caption.textContent = description;
    caption.dataset.blocked = String(count > 0);
    $("layers-degrees").textContent = `${degrees}°`;
    slider.value = index;
    slider.setAttribute("aria-valuetext", `${degrees} degrees. ${description}`);
    play.textContent = playing ? "Pause" : "Play twist";
    separate.setAttribute("aria-pressed", String(separated));
    match.setAttribute("aria-pressed", String(matched));
    hinges.textContent = underside ? "Ridge side" : "Hinge side";
  }

  function stop() {
    cancelAnimationFrame(frame);
    playing = false;
  }

  function animate(duration, step, done) {
    const start = performance.now();
    const tick = (now) => {
      const part = reducedMotion.matches || duration <= 0 ? 1 : THREE.MathUtils.clamp((now - start) / duration, 0, 1);
      step(part);
      if (part < 1) frame = requestAnimationFrame(tick);
      else done?.();
    };
    frame = requestAnimationFrame(tick);
  }

  function playTwist() {
    stop();
    playing = true;
    const from = index;
    animate(4400 * Math.abs(destination - from) / last, (part) => {
      index = Math.round(mix(from, destination, part));
      redraw();
    }, () => {
      destination = destination === last ? 0 : last;
      playing = false;
      redraw();
    });
  }

  slider.addEventListener("input", () => {
    stop();
    separation = Number(separated);
    index = Number(slider.value);
    destination = index === last ? 0 : last;
    redraw();
  });
  firstCollision.addEventListener("click", () => {
    stop();
    index = first;
    destination = index === last ? 0 : last;
    separation = 0;
    separated = false;
    if (underside) {
      underside = false;
      viewer.look(49, 0);
    }
    redraw();
  });
  play.addEventListener("click", () => {
    if (playing) {
      stop();
      redraw();
    } else playTwist();
  });
  separate.addEventListener("click", () => {
    stop();
    separated = !separated;
    const from = separation, to = Number(separated);
    redraw();
    animate(750 * Math.abs(to - from), (part) => {
      separation = mix(from, to, ease(part, 0, 1));
      redraw();
    });
  });
  match.addEventListener("click", () => {
    matched = !matched;
    redraw();
  });
  compare.addEventListener("click", () => {
    adjustedOutlines = !adjustedOutlines;
    updateOutlineControls();
    redraw();
  });
  hinges.addEventListener("click", () => {
    underside = !underside;
    viewer.look(underside ? -27 : 49, underside ? 28 : 0);
    redraw();
  });
  dialog.addEventListener("close", () => {
    if (!dialog.open) stop();
  });

  return async function showLayers() {
    const request = opening = {};
    stop();
    dialog.showModal();
    loading.hidden = Boolean(viewer);
    controls.hidden = !viewer;
    try {
      if (!viewer) {
        loading.textContent = "Loading the pinned bases…";
        const loader = new GLTFLoader();
        pending ??= requestBases().then(([base, matching, adjusted]) => Promise.all([
          loader.parseAsync(base, ""), loader.parseAsync(matching, ""),
          (adjusted instanceof Error ? Promise.reject(adjusted) : loader.parseAsync(adjusted, ""))
            .catch((error) => { clearanceError = error; }),
        ]))
          .then(([base, matching, adjusted]) => {
            viewer = new LayerView($("layers-board"), board, base.scene, matching.scene, adjusted?.scene,
              Math.max(...poses.map((hits) => hits.length)));
            adjustedOutlines = Boolean(viewer.clearance);
          })
          .finally(() => { pending = null; });
        await pending;
      }
      if (!dialog.open || opening !== request) return;
      index = separation = 0;
      destination = last;
      separated = underside = false;
      viewer.look(49, 0);
      viewer.fit();
      updateOutlineControls();
      redraw();
      loading.hidden = true;
      controls.hidden = false;
    } catch (error) {
      loading.textContent = error.message;
    }
  };
}
