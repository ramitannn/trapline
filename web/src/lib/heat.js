// Paints the packed heat grid from scouting.json as an image. Same steps as --ramp in tokens.css.
// Even steps in lightness from pale to mid-tone. No dark end: it would hide the map and shout over the numbers.
const RAMP = [[253, 236, 207], [251, 207, 154], [243, 169, 107], [224, 127, 75], [196, 88, 58]];

export function paint(heat) {
  const canvas = document.createElement("canvas");
  canvas.width = heat.wide;
  canvas.height = heat.high;
  const pen = canvas.getContext("2d");
  const image = pen.createImageData(heat.wide, heat.high);
  const packed = atob(heat.levels);
  for (let i = 0, p = 0; p < packed.length; i++, p++) {
    const level = packed.charCodeAt(p);
    if (!level) {
      i += packed.charCodeAt(++p) - 1; // a zero is followed by how many cold cells to skip
      continue;
    }
    const t = level / 255;
    const at = Math.min(t * 4, 3.999);
    const k = Math.floor(at);
    for (let c = 0; c < 3; c++) image.data[4 * i + c] = RAMP[k][c] + (RAMP[k + 1][c] - RAMP[k][c]) * (at - k);
    const fade = Math.min(1, t / 0.35); // the rim melts into the floor instead of ending in a line
    image.data[4 * i + 3] = 230 * fade * fade * (3 - 2 * fade);
  }
  pen.putImageData(image, 0, 0);
  return canvas.toDataURL();
}
