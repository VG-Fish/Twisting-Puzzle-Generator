// Shows a downloaded model on a screen: print plates lying on a bed with a line every 10 mm, or the GLB with its pictures.
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { models, solids } from "./model-file.js";

const PLAIN = "#d9d4c7"; // for parts printed in any one filament
const FROM = new THREE.Vector3(0, -1, 1.1).normalize(); // seen from the front of the printer
const GRID = 10; // millimetres

// 3MF writes a point as a row before the matrix, and three.js as a column after it.
const matrix = ([a, b, c, d, e, f, g, h, i, x, y, z]) => new THREE.Matrix4().set(a, d, g, x, b, e, h, y, c, f, i, z, 0, 0, 0, 1);

export { models };

export class ModelViewer {
  constructor(canvas) {
    this.canvas = canvas;
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    this.scene = new THREE.Scene();
    this.camera = new THREE.PerspectiveCamera(30, 1, 1, 10000);
    this.camera.up.set(0, 0, 1);
    this.controls = new OrbitControls(this.camera, canvas);
    this.controls.addEventListener("change", () => this.draw());
    const sun = new THREE.DirectionalLight("#ffffff", 2);
    sun.position.set(-.6, .9, 1); // it moves with the camera, so the underside is lit too
    this.camera.add(sun);
    this.scene.add(this.camera, new THREE.HemisphereLight("#ffffff", "#8d9895", 1.6));
    new ResizeObserver(() => this.resize()).observe(canvas.parentElement);
    this.resize();
  }

  /**
   * Show one of the models that `models` found, and give its size in millimetres.
   * @param {{ name: string, open: () => Promise<Blob> }} model @param {{ width: number, depth: number }} [bed] @param {AbortSignal} [signal]
   */
  async show(model, bed, signal) {
    this.clear();
    const file = await model.open(), glb = await file.slice(0, 4).text() === "glTF";
    const made = glb ? (await new GLTFLoader().parseAsync(await file.arrayBuffer(), "")).scene : plate(await solids(file, signal));
    if (signal?.aborted) {
      discard(made);
      signal.throwIfAborted();
    }
    this.model = new THREE.Group().add(made);
    const box = new THREE.Box3().setFromObject(made), size = box.getSize(new THREE.Vector3());
    if (!glb) this.model.add(bedLines(box, bed));
    this.scene.add(this.model);
    this.around = new THREE.Box3().setFromObject(this.model);
    this.home();
    return size;
  }

  // Back to where the whole model is in view.
  home() {
    if (!this.around) return;
    const { min, max } = this.around, center = this.around.getCenter(new THREE.Vector3()), radius = min.distanceTo(max) / 2;
    const tall = Math.tan(THREE.MathUtils.degToRad(this.camera.fov / 2)), wide = tall * this.camera.aspect;
    // Just far enough away for every corner of its box to be in the picture.
    this.camera.position.copy(FROM).add(center);
    this.camera.lookAt(center);
    const turn = this.camera.quaternion.clone().invert();
    const far = 1.06 * Math.max(...[0, 1, 2, 3, 4, 5, 6, 7].map((n) => {
      const { x, y, z } = new THREE.Vector3(n & 1 ? max.x : min.x, n & 2 ? max.y : min.y, n & 4 ? max.z : min.z).sub(center).applyQuaternion(turn);
      return z + Math.max(Math.abs(x) / wide, Math.abs(y) / tall);
    }));
    this.controls.target.copy(center);
    this.camera.position.copy(FROM).multiplyScalar(far).add(center);
    this.camera.near = far / 100;
    this.camera.far = far * 10;
    this.camera.updateProjectionMatrix();
    Object.assign(this.controls, { minDistance: radius / 20, maxDistance: far * 3 });
    this.controls.update();
    this.draw();
  }

  clear() {
    if (!this.model) return;
    this.scene.remove(this.model);
    discard(this.model);
    this.model = this.around = null;
    this.draw();
  }

  // Draw once, on the next frame. Nothing runs while nothing changes.
  draw() {
    cancelAnimationFrame(this.waiting);
    this.waiting = requestAnimationFrame(() => this.renderer.render(this.scene, this.camera));
  }

  resize() {
    const { clientWidth, clientHeight } = this.canvas.parentElement;
    if (!clientWidth || !clientHeight) return; // its window is closed
    this.renderer.setSize(clientWidth, clientHeight, false);
    this.camera.aspect = clientWidth / clientHeight;
    this.camera.updateProjectionMatrix();
    this.home();
  }
}

function plate(parts) {
  const group = new THREE.Group();
  for (const { corners, triangles, colour, places } of parts) {
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute("position", new THREE.BufferAttribute(corners, 3));
    geometry.setIndex(new THREE.BufferAttribute(triangles, 1));
    const material = new THREE.MeshLambertMaterial({ color: colour ?? PLAIN, flatShading: true, side: THREE.DoubleSide });
    for (const moves of places) {
      const mesh = new THREE.Mesh(geometry, material);
      for (const move of moves) mesh.applyMatrix4(matrix(move));
      group.add(mesh);
    }
  }
  return group;
}

// The printer's own bed when it is known. Otherwise just enough of one for what stands on it.
function bedLines(box, bed) {
  const [left, front] = bed ? [0, 0] : [box.min.x, box.min.y].map((one) => Math.floor(one / GRID - .5) * GRID);
  const [right, back] = bed ? [bed.width, bed.depth] : [box.max.x, box.max.y].map((one) => Math.ceil(one / GRID + .5) * GRID);
  const ends = [];
  const steps = (from, to) => [...Array.from({ length: Math.ceil((to - from) / GRID) }, (_, n) => from + n * GRID), to];
  for (const x of steps(left, right)) ends.push(x, front, 0, x, back, 0);
  for (const y of steps(front, back)) ends.push(left, y, 0, right, y, 0);
  const lines = new THREE.LineSegments(new THREE.BufferGeometry().setAttribute("position", new THREE.Float32BufferAttribute(ends, 3)),
    new THREE.LineBasicMaterial({ color: "#b9c1be" }));
  lines.position.z = box.min.z - .05; // just under the plate, so that they don't flicker through it
  return lines;
}

function discard(model) {
  model.traverse((node) => {
    node.geometry?.dispose();
    node.material?.map?.dispose();
    node.material?.map?.source.data?.close?.();
    node.material?.dispose();
  });
}
