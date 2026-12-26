export class FlatBoard {
  static async load(canvas, bytes, urls) {
    const binary = new DataView(bytes);
    const header = JSON.parse(new TextDecoder().decode(new Uint8Array(bytes, 20, binary.getUint32(12, true))));
    const { puzzle, outlines } = header.scenes[header.scene ?? 0].extras;
    const images = await Promise.all(urls.map(async (url) => {
      const img = new Image();
      img.src = url;
      await img.decode();
      return img;
    }));
    const replacement = canvas.cloneNode();
    canvas.replaceWith(replacement);
    return new FlatBoard(replacement, puzzle, outlines, images);
  }

  constructor(canvas, puzzle, outlines, images) {
    this.canvas = canvas;
    this.puzzle = puzzle;
    this.outlines = outlines;
    this.images = images;
    this.tiles = outlines;
    this.thumbs = new Map();
  }

  scale() {
    return Math.min(this.canvas.clientWidth, this.canvas.clientHeight) / (this.puzzle.rows * this.puzzle.tile * 1.15);
  }

  outline(i) {
    const { rows, cols, tile } = this.puzzle;
    const x = (i % cols - (cols - 1) / 2) * tile;
    const y = (Math.floor(i / cols) - (rows - 1) / 2) * tile;
    const scale = this.scale();
    return this.outlines[i].map(([dx, dy]) => [this.canvas.clientWidth / 2 + (x + dx) * scale,
      this.canvas.clientHeight / 2 + (y - dy) * scale]);
  }

  piece(ctx, { id, turns }, x, y, scale) {
    const { tile, cols, rows } = this.puzzle;
    const img = this.images[0], width = img.width / cols, height = img.height / rows;
    ctx.save();
    ctx.translate(x, y);
    ctx.rotate(turns * Math.PI / 2);
    ctx.scale(scale, scale);
    ctx.beginPath();
    for (const [dx, dy] of this.outlines[id]) ctx.lineTo(dx, -dy);
    ctx.closePath();
    ctx.clip();
    ctx.drawImage(img, -(id % cols + .5) * tile, -(Math.floor(id / cols) + .5) * tile,
      img.width * tile / width, img.height * tile / height);
    ctx.strokeStyle = "#fff6";
    ctx.stroke();
    ctx.restore();
  }

  draw(board, twist = null) {
    const { clientWidth: w, clientHeight: h } = this.canvas;
    const density = Math.min(devicePixelRatio, 2); // sharp on phones, without a needlessly large canvas
    this.canvas.width = Math.round(w * density);
    this.canvas.height = Math.round(h * density);
    const ctx = this.canvas.getContext("2d");
    ctx.scale(density, density);
    const { cols, rows, tile } = this.puzzle;
    const scale = this.scale();
    if (twist !== null && twist >= 45) {
      const size = scale * tile * rows;
      ctx.drawImage(this.images[1], (w - size) / 2, (h - size) / 2, size, size);
      return;
    }
    for (const [i, piece] of board.entries()) {
      if (piece) this.piece(ctx, piece, w / 2 + (i % cols - (cols - 1) / 2) * tile * scale,
        h / 2 + (Math.floor(i / cols) - (rows - 1) / 2) * tile * scale, scale);
    }
  }

  thumbnail(tile) {
    const key = tile.id * 4 + tile.turns;
    if (!this.thumbs.has(key)) {
      const canvas = document.createElement("canvas");
      canvas.width = canvas.height = 128;
      this.piece(canvas.getContext("2d"), tile, 64, 64, 96 / this.puzzle.tile);
      this.thumbs.set(key, canvas.toDataURL());
    }
    return this.thumbs.get(key);
  }
}
