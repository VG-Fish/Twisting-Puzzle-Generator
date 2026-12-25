const SIDE = 2048; // twice what a puzzle keeps, so there is room to zoom in

// A picture ready to send. Phone photos can be too big, or HEIC, which only Apple's browsers can open. So draw it here,
// the right way up, and send a small JPEG. If this browser can't open the file, the server gets to try.
export async function shrink(file) {
  const address = URL.createObjectURL(file);
  try {
    const image = new Image();
    image.src = address;
    await image.decode();
    const scale = Math.min(1, SIDE / Math.max(image.naturalWidth, image.naturalHeight));
    const common = ["image/jpeg", "image/png", "image/webp"].includes(file.type);
    if (scale === 1 && common && file.size < 4 * 2 ** 20) return file;
    const canvas = document.createElement("canvas");
    canvas.width = Math.max(1, Math.round(image.naturalWidth * scale));
    canvas.height = Math.max(1, Math.round(image.naturalHeight * scale));
    const ctx = canvas.getContext("2d");
    ctx.fillStyle = "white"; // JPEG has no see-through parts, and the puzzle puts white behind them too
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.drawImage(image, 0, 0, canvas.width, canvas.height);
    return await new Promise((done) => canvas.toBlob((small) => done(small ?? file), "image/jpeg", 0.92));
  } catch {
    return file;
  } finally {
    URL.revokeObjectURL(address);
  }
}
