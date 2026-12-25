import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";

const radians = THREE.MathUtils.degToRad;
const UP = new THREE.Vector3(0, 0, 1);

export class AssemblyBoard {
  static async load(canvas, bytes) {
    const { scene } = await new GLTFLoader().parseAsync(bytes, "");
    return new AssemblyBoard(canvas, scene);
  }

  constructor(canvas, model) {
    this.canvas = canvas;
    this.model = model;
    this.puzzle = model.userData.puzzle;
    this.outlines = model.userData.outlines;
    const { rows, cols, plate } = this.puzzle;
    const { seat, away, top } = model.userData.ridges;
    this.surface = plate + top / 2;
    this.top = plate + top;
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
    this.camera = new THREE.PerspectiveCamera(25, 1, 1, 10000);
    this.camera.position.set(0, -away * Math.cos(radians(seat)), plate + away * Math.sin(radians(seat)));
    this.camera.up.set(0, 0, 1);
    this.camera.lookAt(0, 0, this.surface / 2);
    this.camera.updateMatrixWorld();

    this.scene = new THREE.Scene();
    const sun = new THREE.DirectionalLight(0xfffaf0, 2.2);
    sun.position.set(-0.6, -0.9, 1);
    this.scene.add(model, sun, new THREE.HemisphereLight(0xffffff, 0x7d8f8b, 1.3));
    this.tiles = Array.from({ length: rows * cols }, (_, i) => model.getObjectByName(`tile_${Math.floor(i / cols)}_${i % cols}`));
    const painted = new Map();
    model.traverse((node) => {
      if (!node.isMesh || !node.name.endsWith("_face")) return;
      const { map } = node.material;
      if (!painted.has(map)) {
        map.anisotropy = this.renderer.capabilities.getMaxAnisotropy();
        painted.set(map, new THREE.MeshBasicMaterial({ map }));
      }
      node.material = painted.get(map);
    });

    const frame = this.puzzle.tile * 0.79;
    this.trayCamera = new THREE.OrthographicCamera(-frame, frame, frame, -frame, 1, 1000);
    this.trayCamera.position.copy(this.camera.position).multiplyScalar(0.25);
    this.trayCamera.position.y *= 0.13;
    this.trayCamera.up.copy(this.camera.up);
    this.trayCamera.lookAt(0, 0, this.surface / 3);
    this.thumbs = new Map();
  }

  centre(i) {
    const { rows, cols, tile } = this.puzzle;
    return [(i % cols - (cols - 1) / 2) * tile, ((rows - 1) / 2 - Math.floor(i / cols)) * tile];
  }

  // Use the design's fixed viewing seat and fit the board by changing the camera's field of view.
  fit(twist, width, height) {
    const { rows, cols, tile } = this.puzzle;
    const x = cols * tile / 2, y = rows * tile / 2;
    this.camera.aspect = width / height;
    this.camera.fov = 90;
    this.camera.updateProjectionMatrix();
    let extent = 0;
    for (const left of [-x, x]) {
      for (const back of [-y, y]) {
        for (const z of [0, this.top]) {
          const point = new THREE.Vector3(left, back, z).applyAxisAngle(UP, radians(twist)).project(this.camera);
          extent = Math.max(extent, Math.abs(point.x), Math.abs(point.y));
        }
      }
    }
    this.camera.fov = THREE.MathUtils.radToDeg(2 * Math.atan(extent * 1.16));
    this.camera.updateProjectionMatrix();
  }

  draw(board, twist = null, rotation = null) {
    const { clientWidth: width, clientHeight: height } = this.canvas;
    if (!width || !height) return;
    this.fit(twist ?? 0, width, height);
    this.size(width, height, Math.min(window.devicePixelRatio, 2));
    this.model.rotation.z = radians(twist ?? 0);
    for (const node of this.tiles) node.visible = false;
    for (const [i, tile] of board.entries()) {
      if (!tile) continue;
      const [x, y] = this.centre(i);
      const node = this.tiles[tile.id];
      node.visible = true;
      node.position.set(x, y, 0);
      node.rotation.z = radians(rotation?.id === tile.id ? rotation.degrees : -90 * tile.turns);
    }
    this.renderer.render(this.scene, this.camera);
  }

  size(width, height, ratio) {
    if (this.renderer.getPixelRatio() !== ratio) this.renderer.setPixelRatio(ratio);
    if (this.canvas.width !== Math.floor(width * ratio) || this.canvas.height !== Math.floor(height * ratio)) {
      this.renderer.setSize(width, height, false);
    }
  }

  outline(i) {
    const { clientWidth: width, clientHeight: height } = this.canvas;
    const [x, y] = this.centre(i);
    return this.outlines[i].map(([dx, dy]) => {
      const point = new THREE.Vector3(x + dx, y + dy, this.surface).project(this.camera);
      return [(point.x + 1) * width / 2, (1 - point.y) * height / 2];
    });
  }

  // Render the same ridged solid in isolation for a tray thumbnail or a dragged piece.
  thumbnail(tile) {
    const key = tile.id * 4 + tile.turns;
    if (this.thumbs.has(key)) return this.thumbs.get(key);
    this.model.rotation.z = 0;
    for (const node of this.tiles) node.visible = false;
    const node = this.tiles[tile.id];
    node.visible = true;
    node.position.set(0, 0, 0);
    node.rotation.z = radians(-90 * tile.turns);
    this.size(152, 152, 1);
    this.renderer.render(this.scene, this.trayCamera);
    const image = this.canvas.toDataURL();
    this.thumbs.set(key, image);
    return image;
  }
}
