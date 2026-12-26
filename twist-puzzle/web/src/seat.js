// Where to sit to see ridged tiles at their best. The faces for A are drawn in red and those for B in blue, very small
// and out of sight. Counting the dots says how much of the wrong picture shows from any seat, in both views.
import * as THREE from "three";
import { pose } from "./twist.js";

export const GOOD = 0.05; // the most of the wrong picture that still looks clean
const DRIFT = 0.001;      // what each degree away from the seat the pictures are laid out for costs, as a share of wrong picture
const CELL = 256;         // dots across each drawing
const STRAIGHT = { from: 10, to: 90, step: 2.5 }, ASIDE = { from: -60, to: 60, step: 2.5 }; // the seats to try, in degrees

// Angles as a person at the table would give them: how far down they look, and how far round to the right they sit.
export const direction = (down, aside) => {
  const [d, a] = [down, aside].map(THREE.MathUtils.degToRad);
  return new THREE.Vector3(Math.cos(d) * Math.sin(a), -Math.cos(d) * Math.cos(a), Math.sin(d));
};

export class Seats {
  constructor(renderer, tiles, puzzle, { away, height }) {
    this.renderer = renderer;
    this.away = away;
    this.middle = new THREE.Vector3(0, 0, puzzle.plate);
    const reach = Math.hypot(puzzle.rows, puzzle.cols) * puzzle.tile / 2 + height;
    this.camera = new THREE.PerspectiveCamera(Math.min(120, 2 * THREE.MathUtils.radToDeg(Math.asin(Math.min(1, reach / away)))), 1, 1, 10 * away);
    this.material = new THREE.MeshBasicMaterial({ vertexColors: true, toneMapped: false });
    this.views = [0, 90].map((degrees) => {
      const view = new THREE.Scene();
      view.background = new THREE.Color(0);
      view.add(new THREE.Mesh(painted(tiles, degrees, puzzle), this.material));
      return view;
    });
  }

  // How much of what shows belongs to the other picture, before the twist (a) and after it (b), from each seat.
  strays(seats) {
    const { renderer, camera } = this, across = Math.ceil(Math.sqrt(2 * seats.length)), up = Math.ceil((2 * seats.length) / across);
    const target = new THREE.WebGLRenderTarget(across * CELL, up * CELL, { generateMipmaps: false });
    target.scissorTest = true;
    const corner = (n) => new THREE.Vector2(n % across, Math.floor(n / across)).multiplyScalar(CELL);
    seats.forEach(({ down, aside }, n) => {
      camera.position.copy(direction(down, aside)).multiplyScalar(this.away).add(this.middle);
      camera.lookAt(this.middle);
      camera.rotateZ(0.35); // tip the head, so that no row of dots runs along a ridge and miscounts it
      this.views.forEach((view, which) => {
        const { x, y } = corner(2 * n + which);
        target.viewport.set(x, y, CELL, CELL);
        target.scissor.copy(target.viewport);
        renderer.setRenderTarget(target);
        renderer.render(view, camera);
      });
    });
    renderer.setRenderTarget(null);
    const dots = new Uint8Array(4 * target.width * target.height);
    renderer.readRenderTargetPixels(target, 0, 0, target.width, target.height, dots);
    target.dispose();
    const share = (n, wrong) => { // of one drawing, where `wrong` is the place of the colour that shouldn't show
      const { x: left, y: low } = corner(n), count = [0, 0, 0];
      for (let y = low; y < low + CELL; y += 1) {
        for (let at = 4 * (y * target.width + left), end = at + 4 * CELL; at < end; at += 4) {
          if (dots[at] > 127) count[0] += 1;
          else if (dots[at + 2] > 127) count[2] += 1;
        }
      }
      return count[wrong] / Math.max(1, count[0] + count[2]);
    };
    return seats.map((_, n) => ({ a: share(2 * n, 2), b: share(2 * n + 1, 0) }));
  }

  // The best seat, and how far from it both pictures still look clean. The pictures are laid out for `planned` degrees,
  // so that wins unless another seat is clearly better. Seats further from it see the pictures more squashed and out of
  // line, which the dots don't show, so each degree away counts as DRIFT more of the wrong picture. Without that, rounded
  // V-ridge tips would send the view to the lowest seat, where the least of each tip shows.
  best(planned) {
    const downs = steps(STRAIGHT), worst = this.strays([...downs, planned].map((down) => ({ down, aside: 0 }))).map(({ a, b }) => Math.max(a, b));
    const cost = downs.map((down, n) => worst[n] + DRIFT * Math.abs(down - planned)), least = Math.min(...cost);
    const down = worst.at(-1) <= least + 0.01 ? planned : downs[cost.indexOf(least)];
    const asides = steps(ASIDE), round = this.strays(asides.map((aside) => ({ down, aside }))).map(({ a, b }) => Math.max(a, b));
    return { down, downs: clean(downs, worst.slice(0, -1), down), asides: clean(asides, round, 0) };
  }

  discard() {
    for (const view of this.views) for (const { geometry } of /** @type {THREE.Mesh[]} */ (view.children)) geometry.dispose();
    this.material.dispose();
  }
}

const steps = ({ from, to, step }) => Array.from({ length: (to - from) / step + 1 }, (_, n) => from + n * step);

// The unbroken run of good angles around one of them, as [first, last], or null.
function clean(angles, worst, around) {
  let first = angles.reduce((best, angle, n) => (Math.abs(angle - around) < Math.abs(angles[best] - around) ? n : best), 0), last = first;
  if (worst[first] > GOOD) return null;
  while (worst[first - 1] <= GOOD) first -= 1;
  while (worst[last + 1] <= GOOD) last += 1;
  return [angles[first], angles[last]];
}

// All the faces of the closed puzzle as one solid, at one end of the twist.
function painted(tiles, degrees, puzzle) {
  const spots = [], colours = [], at = new THREE.Vector3();
  for (const { node, row, col } of tiles) {
    const [x, y, turn] = pose(row, col, degrees, puzzle);
    const place = new THREE.Matrix4().makeRotationZ(THREE.MathUtils.degToRad(turn)).setPosition(x, y, 0);
    for (const mesh of node.children) {
      if (!mesh.name.endsWith("_face")) continue;
      const colour = mesh.name.endsWith("_steep_face") ? [0, 0, 1] : [1, 0, 0];
      const { index, attributes: { position } } = mesh.geometry;
      for (let n = 0; n < (index ?? position).count; n += 1) {
        at.fromBufferAttribute(position, index ? index.getX(n) : n).applyMatrix4(place);
        spots.push(at.x, at.y, at.z);
        colours.push(...colour);
      }
    }
  }
  return new THREE.BufferGeometry().setAttribute("position", new THREE.Float32BufferAttribute(spots, 3))
    .setAttribute("color", new THREE.Float32BufferAttribute(colours, 3));
}
