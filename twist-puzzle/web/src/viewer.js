import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { direction, Seats } from "./seat.js";
import { pose, sizes } from "./twist.js";

const MAT = "#1d5c55";
// The room by day, and with just the blue lamp on: what is behind the puzzle, the two lights and the lines on the mat
const ROOM = { back: [MAT, "#040d26"], sun: ["#fffaf0", "#2b4fd0"], sky: ["#ffffff", "#16266e"], ground: ["#7d8f8b", "#060c24"], lines: ["#a5d6cc", "#2c4fb8"] };
const LAYERS = ["#e9dcbc", "#b9d3cb", "#e2b49a", "#a9bfd3"]; // so the four hinge depths can be told apart
const SPREAD = 0.4; // the widest gap between spread layers, as a share of the tile size
const OFF = 8; // degrees of twist by which the lid is out of the way. It has to come off before the tiles can turn
const EDGE = 52; // pixels kept clear at the top and bottom, for the controls and sizes
const calm = window.matchMedia("(prefers-reduced-motion: reduce)");

export class Viewer {
  constructor(canvas) {
    this.canvas = canvas;
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color(MAT);
    this.camera = new THREE.PerspectiveCamera(26, 1, 1, 10000);
    this.controls = new OrbitControls(this.camera, canvas);
    this.controls.addEventListener("change", () => this.draw());
    this.controls.addEventListener("start", () => { this.glide = null; });

    // The light moves with the camera, so the hinges on the back are lit too.
    const sun = new THREE.DirectionalLight(ROOM.sun[0], 2.2), sky = new THREE.HemisphereLight(ROOM.sky[0], ROOM.ground[0], 1.3);
    sun.position.set(-0.6, 0.9, 1);
    this.camera.add(sun);
    this.scene.add(this.camera, sky);
    this.mat = cuttingMat();
    this.scene.add(this.mat);
    this.room = { back: this.scene.background, sun: sun.color, sky: sky.color, ground: sky.groundColor, lines: this.mat.material.uniforms.ink.value };
    this.lamp = { value: 0 }; // 0 is daylight and 1 is the blue lamp. The pictures on the tiles share this very object

    this.twist = 0;
    this.spread = 0;
    this.pins = true;
    this.lid = true;
    this.tilt = 0; // how far the front view leans back from straight above, in radians
    this.aside = 0; // how far round the table the camera is, in degrees. Kept for when it is straight above
    new ResizeObserver(() => this.resize()).observe(canvas.parentElement);
    this.resize();
  }

  // Swap in a .glb from the server, unless something newer was asked for while it loaded.
  // The twist, the camera angle and the other controls stay as they are.
  async show(bytes, wanted = () => true) {
    const { scene: model } = await new GLTFLoader().parseAsync(bytes, "");
    if (!wanted()) {
      discard(model);
      return false;
    }
    const before = this.puzzle, leant = this.tilt;
    if (this.model) {
      this.scene.remove(this.model);
      discard(this.model);
    }
    this.model = model;
    this.puzzle = model.userData.puzzle;
    this.tiles = [];
    this.lids = [];
    model.traverse((node) => {
      const tile = /^tile_(\d+)_(\d+)$/.exec(node.name);
      if (tile) this.tiles.push({ node, row: +tile[1], col: +tile[2] });
      const lid = /^lid_([ab])$/.exec(node.name);
      if (lid) this.lids.push({ node, view: lid[1] });
      if (node instanceof THREE.Mesh) this.prepare(node);
    });
    this.scene.add(model);
    // Ridged tiles only work from a seat at the table. Flat ones are clearest from straight above.
    const { ridges } = model.userData;
    this.seats?.discard();
    this.seats = ridges?.height ? new Seats(this.renderer, this.tiles, this.puzzle, ridges) : null;
    this.best = this.seats?.best(ridges.seat) ?? null;
    this.tilt = ridges ? THREE.MathUtils.degToRad(90 - (this.best?.down ?? ridges.seat)) : 0;
    if (!model.userData.lamp) this.shine(0);
    this.place();
    if (!before) {
      this.camera.position.setFromSphericalCoords(this.distance(), Math.PI / 2 + this.tilt, 0);
      this.controls.update();
    } else if (leant !== this.tilt && !this.seenFromBehind()) {
      this.front();
    } else if (sizes(before).open.join() !== sizes(this.puzzle).open.join()) {
      // A different size of puzzle: keep the angle, and step back or forward to fit it.
      this.camera.position.sub(this.controls.target).multiplyScalar(this.distance() / this.fitted).add(this.controls.target);
    }
    this.fitted = this.distance();
    this.controls.minDistance = this.puzzle.tile;
    this.controls.maxDistance = this.fitted * 4;
    this.camera.far = this.fitted * 12;
    this.camera.near = this.puzzle.tile / 20;
    this.camera.updateProjectionMatrix();
    this.controls.update();
    this.draw();
    return true;
  }

  prepare(mesh) {
    if (/_face(?:_[ab])?$/.test(mesh.name)) {
      // Unlit, so the picture has exactly the colours that will be printed.
      const { map } = mesh.material;
      map.wrapS = map.wrapT = THREE.ClampToEdgeWrapping; // or its opposite edges blend into each other
      map.anisotropy = this.renderer.capabilities.getMaxAnisotropy();
      mesh.material = new THREE.MeshBasicMaterial({ map });
      if (this.model.userData.lamp) this.useLamp(mesh.material, this.model.userData.lamp);
    }
    if (mesh.name.startsWith("lid_")) mesh.material = mesh.material.clone(); // each part fades on its own
    const layer = /_layer_(\d)$/.exec(mesh.name);
    if (layer) {
      mesh.material = mesh.material.clone();
      mesh.material.color.set(LAYERS[layer[1]]);
      mesh.userData.drop = +layer[1] + 1;
    }
    if (mesh.name.startsWith("pin_")) {
      mesh.userData.rest = mesh.position.z;
      mesh.userData.drop = Math.round(-mesh.position.z / this.puzzle.layer); // the layer its head sits in
    }
  }

  // Let the lamp light a two-ink picture. Under it only brightness is left, and how much each colour adds to that comes
  // from core/inks.py.
  useLamp(material, { bands, tint }) {
    material.onBeforeCompile = (shader) => {
      Object.assign(shader.uniforms, { lamp: this.lamp, bands: { value: bands }, tint: { value: tint } });
      shader.fragmentShader = "uniform float lamp; uniform vec3 bands, tint;\n" + shader.fragmentShader.replace("#include <map_fragment>",
        "#include <map_fragment>\n diffuseColor.rgb = mix(diffuseColor.rgb, dot(diffuseColor.rgb, bands) * tint, lamp);");
    };
  }

  // Set the light at once, from 0 for daylight to 1 for the blue lamp.
  shine(part) {
    this.dimming = null;
    this.lamp.value = part;
    for (const [name, colour] of Object.entries(this.room)) colour.lerpColors(new THREE.Color(ROOM[name][0]), new THREE.Color(ROOM[name][1]), part);
    this.draw();
  }

  // Fade to the blue lamp, or back to daylight.
  switchLamp(on, seconds = 0.5) {
    if (calm.matches) return this.shine(+on);
    const from = this.lamp.value, start = performance.now();
    const step = (now) => {
      if (this.dimming !== step) return;
      const part = Math.min(1, Math.max(0, (now - start) / 1000 / seconds));
      this.shine(from + (on - from) * part);
      if (part < 1) requestAnimationFrame((this.dimming = step));
    };
    requestAnimationFrame((this.dimming = step));
  }

  // Put every tile where this twist angle, and this much spreading of the layers, says it goes.
  place() {
    if (!this.model) return;
    for (const { node, row, col } of this.tiles) {
      const [x, y, turn] = pose(row, col, this.twist, this.puzzle);
      node.position.set(x, y, 0);
      node.rotation.set(0, 0, THREE.MathUtils.degToRad(turn));
    }
    const gap = this.spread * this.puzzle.tile * SPREAD;
    this.model.traverse((node) => {
      if (node.userData.drop !== undefined) node.position.z = (node.userData.rest ?? 0) - node.userData.drop * gap;
      if (node.name.startsWith("pin_")) node.visible = this.pins;
    });
    for (const { node, view } of this.lids) { // each part lies on the closed puzzle in its own view, and lifts off as it twists
      const away = Math.min(1, (view === "a" ? this.twist : 90 - this.twist) / OFF);
      node.visible = this.lid && away < 1;
      node.position.z = gap + away * this.puzzle.tile;
      node.traverse(({ material }) => { if (material) Object.assign(material, { opacity: 1 - away, transparent: away > 0 }); });
    }
    this.mat.position.z = -(4 * this.puzzle.layer + 4 * gap) - 1;
    this.mat.material.uniforms.reach.value = Math.max(...sizes(this.puzzle).open) * 1.1;
    this.draw();
  }

  set(changes) {
    Object.assign(this, changes);
    this.place();
  }

  // How far back the camera must be for the sheet to stay in view through the whole twist. Leaning back makes the
  // sheet look less tall, and brings its near edge closer.
  distance(tilt = this.tilt) {
    const [width, height] = sizes(this.puzzle).open;
    const half = Math.tan(THREE.MathUtils.degToRad(this.camera.fov / 2));
    const tall = this.canvas.parentElement.clientHeight;
    const room = Math.max(0.5, (tall - 2 * EDGE) / tall);
    return Math.max((height / 2 / half / room) * Math.cos(tilt), width / 2 / half / this.camera.aspect / 0.96) + (height / 2) * Math.sin(tilt) + this.puzzle.plate;
  }

  // Where the picture is clearest: straight above flat tiles, or a seat at the table for ridged ones.
  front() {
    if (!this.puzzle) return;
    this.aside = 0;
    this.turnTo(0, Math.PI / 2 + this.tilt);
  }

  // The camera's seat at the table, in degrees: how far down it looks, and how far round to the right it is.
  seat() {
    const { x, y, z } = this.camera.position.clone().sub(this.controls.target).normalize();
    if (Math.hypot(x, y) > 1e-4) this.aside = THREE.MathUtils.radToDeg(Math.atan2(x, -y));
    return { down: THREE.MathUtils.radToDeg(Math.asin(Math.min(1, Math.max(-1, z)))), aside: this.aside };
  }

  // Go to a seat at once, no nearer and no further away.
  sit({ down, aside }) {
    this.glide = null;
    this.aside = aside;
    const far = this.camera.position.distanceTo(this.controls.target);
    this.camera.position.copy(direction(down, aside)).multiplyScalar(far).add(this.controls.target);
    this.controls.update();
  }

  fromBehind() {
    if (!this.puzzle) return;
    // Spread layers come towards the camera, so leave room for them.
    const deep = this.spread ? 4 * this.puzzle.tile * SPREAD : 0;
    this.turnTo(Math.PI * 0.86, Math.PI * 0.36, this.distance(0) * (deep ? 1.12 : 1) + deep * 1.5);
  }

  seenFromBehind() {
    return Math.abs(this.controls.getAzimuthalAngle()) > Math.PI / 2;
  }

  // Swing round to an angle, the short way.
  turnTo(around, down, far = this.distance()) {
    const from = new THREE.Spherical().setFromVector3(this.camera.position.clone().sub(this.controls.target));
    const aim = this.controls.target.clone();
    let turn = (around - from.theta) % (2 * Math.PI);
    if (turn > Math.PI) turn -= 2 * Math.PI;
    if (turn < -Math.PI) turn += 2 * Math.PI;
    const move = (part) => {
      const at = new THREE.Spherical(mix(from.radius, far, part), mix(from.phi, down, part), from.theta + turn * part);
      this.controls.target.copy(aim).multiplyScalar(1 - part);
      this.camera.position.setFromSpherical(at).add(this.controls.target);
      this.controls.update();
    };
    this.animate(move);
  }

  animate(move, seconds = 0.6) {
    if (calm.matches) {
      move(1);
      this.draw();
      return;
    }
    const glide = (this.glide = {});
    const start = performance.now();
    const step = (now) => {
      if (this.glide !== glide) return;
      const part = Math.min(1, Math.max(0, (now - start) / 1000 / seconds));
      move(part * part * (3 - 2 * part));
      this.draw();
      if (part < 1) requestAnimationFrame(step);
      else this.glide = null;
    };
    requestAnimationFrame(step);
  }

  // Draw once, on the next frame. Nothing runs while nothing changes.
  draw() {
    if (this.waiting) return;
    this.waiting = true;
    requestAnimationFrame(() => {
      this.waiting = false;
      this.renderer.render(this.scene, this.camera);
    });
  }

  resize() {
    const { clientWidth, clientHeight } = this.canvas.parentElement;
    if (!clientWidth || !clientHeight) return;
    this.renderer.setSize(clientWidth, clientHeight, false);
    this.camera.aspect = clientWidth / clientHeight;
    this.camera.updateProjectionMatrix();
    if (this.puzzle) {
      const now = this.distance();
      this.camera.position.sub(this.controls.target).multiplyScalar(now / this.fitted).add(this.controls.target);
      this.fitted = now;
      this.controls.maxDistance = now * 4;
      this.controls.update();
    }
    this.draw();
  }

  // Where a point in the puzzle (mm) appears on the page (CSS pixels). Used by the tests.
  toScreen(x, y, z) {
    this.camera.updateMatrixWorld();
    const at = new THREE.Vector3(x, y, z).project(this.camera);
    const box = this.canvas.getBoundingClientRect();
    return [box.left + ((at.x + 1) / 2) * box.width, box.top + ((1 - at.y) / 2) * box.height];
  }
}

const mix = (a, b, part) => a + (b - a) * part;

function discard(model) {
  model.traverse((node) => {
    if (!node.isMesh) return;
    node.geometry.dispose();
    node.material.map?.dispose();
    node.material.map?.source.data?.close?.();
    node.material.dispose();
  });
}

// A cutting mat with a real grid: thin lines every 10 mm, thick ones every 50 mm. It can only be
// seen from the front, so it never hides the hinges.
function cuttingMat() {
  const material = new THREE.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    uniforms: { reach: { value: 300 }, ink: { value: new THREE.Color("#a5d6cc") } },
    vertexShader: "varying vec2 spot; void main() { spot = position.xy; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }",
    fragmentShader: `
      varying vec2 spot; uniform float reach; uniform vec3 ink;
      float lines(float every) {
        vec2 step = fwidth(spot / every);
        vec2 near = abs(fract(spot / every - 0.5) - 0.5) / step;
        float crowded = smoothstep(0.1, 0.3, max(step.x, step.y)); // leave out lines too close to tell apart
        return (1.0 - min(min(near.x, near.y), 1.0)) * (1.0 - crowded);
      }
      void main() {
        float fade = 1.0 - smoothstep(0.45, 1.0, length(spot) / reach);
        gl_FragColor = vec4(ink, max(lines(10.0) * 0.13, lines(50.0) * 0.34) * fade);
        #include <colorspace_fragment>
      }`,
  });
  const mat = new THREE.Mesh(new THREE.PlaneGeometry(40000, 40000), material);
  mat.renderOrder = -1;
  return mat;
}
