const padding = 48;

interface GlyphLayout {
  bounds: DOMRect;
  letterSpacing: number;
}

/** Use DOM glyph positions so wrapping, accent colors and localized layouts agree. */
export function rasterizeName(host: HTMLElement, pixelRatio: number): HTMLCanvasElement {
  const name = host.querySelector<HTMLElement>('[data-hero-ink]');
  if (!name) throw new Error('Hero name is missing');
  const bounds = host.getBoundingClientRect();
  const texture = document.createElement('canvas');
  texture.width = Math.ceil((bounds.width + padding * 2) * pixelRatio);
  texture.height = Math.ceil((bounds.height + padding * 2) * pixelRatio);
  const context = texture.getContext('2d');
  if (!context) throw new Error('Canvas text rendering is unavailable');
  context.scale(pixelRatio, pixelRatio);

  const walker = document.createTreeWalker(name, NodeFilter.SHOW_TEXT);
  while (walker.nextNode()) {
    const node = walker.currentNode as Text;
    drawTextNode(context, node, bounds);
  }
  return texture;
}

function drawTextNode(context: CanvasRenderingContext2D, node: Text, bounds: DOMRect) {
  const style = getComputedStyle(node.parentElement!);
  context.font = `${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;
  context.fillStyle = style.color;
  const range = document.createRange();
  const layout = { bounds, letterSpacing: parseFloat(style.letterSpacing) || 0 };
  for (let index = 0; index < node.length; index++) {
    const character = node.data[index].toLocaleUpperCase();
    if (!character.trim()) continue;
    range.setStart(node, index);
    range.setEnd(node, index + 1);
    drawGlyph(context, character, range.getBoundingClientRect(), layout);
  }
}

function drawGlyph(context: CanvasRenderingContext2D, character: string, glyph: DOMRect,
  { bounds, letterSpacing }: GlyphLayout) {
  const metrics = context.measureText(character);
  const scaleY = glyph.height / (metrics.fontBoundingBoxAscent + metrics.fontBoundingBoxDescent);
  context.save();
  context.translate(glyph.left - bounds.left + padding, glyph.top - bounds.top + padding);
  context.scale((glyph.width - letterSpacing) / metrics.width, scaleY);
  context.fillText(character, 0, metrics.fontBoundingBoxAscent);
  context.restore();
}
