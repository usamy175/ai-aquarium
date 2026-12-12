import type Phaser from 'phaser';

export const RESIDENT_TEXTURE = 'residents-v1';
export const RESIDENT_COLUMNS = 10;
export const RESIDENT_ROWS = 4;

/** Read the alpha channel once to align the generated cells by their actual feet. */
export function prepareResidentFrames(scene: Phaser.Scene): void {
  prepareGridFrames(scene, RESIDENT_TEXTURE, RESIDENT_COLUMNS, RESIDENT_ROWS, 'resident');
}

export function prepareGridFrames(scene: Phaser.Scene, key: string, columns: number, rows: number, prefix: string): void {
  if (!scene.textures.exists(key)) return;
  const texture = scene.textures.get(key);
  if (texture.has(`${prefix}-0-0`)) return;
  const source = texture.getSourceImage() as HTMLImageElement;
  const canvas = document.createElement('canvas');
  canvas.width = source.width;
  canvas.height = source.height;
  const context = canvas.getContext('2d', { willReadFrequently: true });
  if (!context) return;
  context.drawImage(source, 0, 0);
  const pixels = context.getImageData(0, 0, canvas.width, canvas.height).data;
  for (let column = 0; column < columns; column += 1) {
    for (let row = 0; row < rows; row += 1) {
      const left = Math.floor(column * canvas.width / columns);
      const right = Math.floor((column + 1) * canvas.width / columns);
      const top = Math.floor(row * canvas.height / rows);
      const bottom = Math.floor((row + 1) * canvas.height / rows);
      let minX = right; let minY = bottom; let maxX = left; let maxY = top;
      for (let y = top; y < bottom; y += 1) {
        for (let x = left; x < right; x += 1) {
          if (pixels[(y * canvas.width + x) * 4 + 3] < 64) continue;
          minX = Math.min(minX, x); maxX = Math.max(maxX, x);
          minY = Math.min(minY, y); maxY = Math.max(maxY, y);
        }
      }
      if (minX > maxX || minY > maxY) continue;
      texture.add(`${prefix}-${column}-${row}`, 0, minX, minY, maxX - minX + 1, maxY - minY + 1);
    }
  }
}
