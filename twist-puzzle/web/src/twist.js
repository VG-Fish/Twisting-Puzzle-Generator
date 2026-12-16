// The same formula as `sign` and `pose` in core/twist.py. tests/twist.test.js compares the two.

export const sign = (row, col) => ((row + col) % 2 === 0 ? 1 : -1);

// Tile centre (x right, y up, in mm) and turn in degrees, for a twist angle from 0 to 90.
export function pose(row, col, degrees, { rows, cols, tile }) {
  const angle = (degrees * Math.PI) / 180;
  const spacing = tile * (Math.cos(angle) + Math.sin(angle));
  return [(col - (cols - 1) / 2) * spacing, ((rows - 1) / 2 - row) * spacing, sign(row, col) * degrees];
}

// Overall sizes in mm. The widest moment is halfway, at 45 degrees, measured to the edge lugs.
export function sizes({ rows, cols, tile, lug_radius, plate, layer }) {
  const open = (count) => count * tile * Math.SQRT2 + 2 * lug_radius;
  return {
    closed: [cols * tile, rows * tile],
    open: [open(cols), open(rows)],
    thick: plate + 4 * layer,
    pins: rows * (cols - 1) + cols * (rows - 1),
  };
}
