export const FULL_CROP = { x: 0, y: 0, width: 1, height: 1 };

const MIN_SIZE = 0.2;

const clamp = (value, min, max) => Math.min(Math.max(value, min), max);

export function moveCrop(box, dx, dy) {
  return {
    ...box,
    x: clamp(box.x + dx, 0, 1 - box.width),
    y: clamp(box.y + dy, 0, 1 - box.height),
  };
}

export function resizeCrop(box, { fromLeft, fromTop }, dx, dy) {
  const right = box.x + box.width;
  const bottom = box.y + box.height;
  const newLeft = fromLeft ? clamp(box.x + dx, 0, right - MIN_SIZE) : box.x;
  const newTop = fromTop ? clamp(box.y + dy, 0, bottom - MIN_SIZE) : box.y;
  const newRight = fromLeft ? right : clamp(right + dx, box.x + MIN_SIZE, 1);
  const newBottom = fromTop ? bottom : clamp(bottom + dy, box.y + MIN_SIZE, 1);
  return { x: newLeft, y: newTop, width: newRight - newLeft, height: newBottom - newTop };
}

export function isFullCrop(box) {
  return box.width > 0.999 && box.height > 0.999;
}
