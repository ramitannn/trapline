// Paints the packed heat grid from scouting.json as an image. Same steps as --ramp in tokens.css.
const RAMP = [[255, 243, 207], [251, 193, 94], [232, 100, 27], [163, 29, 12], [92, 10, 8]];

export function paint(heat) {
  const canvas = document.createElement("canvas");
  canvas.width = heat.wide;
  canvas.height = heat.high;
  const pen = canvas.getContext("2d");
  const image = pen.createImageData(heat.wide, heat.high);
  const levels = atob(heat.levels);
  for (let i = 0; i < levels.length; i++) {
    const t = levels.charCodeAt(i) / 255;
    const at = Math.min(t * 4, 3.999);
    const k = Math.floor(at);
    for (let c = 0; c < 3; c++) image.data[4 * i + c] = RAMP[k][c] + (RAMP[k + 1][c] - RAMP[k][c]) * (at - k);
    image.data[4 * i + 3] = 235 * Math.min(1, t * 5);
  }
  pen.putImageData(image, 0, 0);
  return canvas.toDataURL();
}
