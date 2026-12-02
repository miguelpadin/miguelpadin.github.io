import { fragmentShader, vertexShader } from './hero-ink-shaders';
import { rasterizeName } from './hero-ink-texture';

function webglContext(canvas: HTMLCanvasElement): WebGL2RenderingContext {
  const context = canvas.getContext('webgl2', { alpha: true, premultipliedAlpha: false });
  if (!context) throw new Error('WebGL2 is unavailable; keeping the HTML name');
  return context;
}

function compileShader(gl: WebGL2RenderingContext, type: number, source: string): WebGLShader {
  const shader = gl.createShader(type);
  if (!shader) throw new Error('Unable to allocate an ink shader');
  gl.shaderSource(shader, source);
  gl.compileShader(shader);
  if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
    const diagnostic = gl.getShaderInfoLog(shader);
    gl.deleteShader(shader);
    throw new Error(`Ink shader compilation failed: ${diagnostic}`);
  }
  return shader;
}

function createProgram(gl: WebGL2RenderingContext): WebGLProgram {
  const program = gl.createProgram();
  if (!program) throw new Error('Unable to allocate an ink program');
  const shaders: WebGLShader[] = [];
  try {
    shaders.push(compileShader(gl, gl.VERTEX_SHADER, vertexShader));
    shaders.push(compileShader(gl, gl.FRAGMENT_SHADER, fragmentShader));
    shaders.forEach(shader => gl.attachShader(program, shader));
    gl.linkProgram(program);
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
      throw new Error(`Ink program linking failed: ${gl.getProgramInfoLog(program)}`);
    }
    return program;
  } catch (error) {
    gl.deleteProgram(program);
    throw error;
  } finally {
    shaders.forEach(shader => gl.deleteShader(shader));
  }
}

/** HTML is authoritative; the canvas temporarily replaces it only during motion. */
export function mountHeroScene(host: HTMLElement): () => void {
  const hero = host.closest<HTMLElement>('#hero-section');
  if (!hero) throw new Error('The ink effect needs a hero section');
  const canvas = document.createElement('canvas');
  canvas.setAttribute('aria-hidden', 'true');
  const gl = webglContext(canvas);
  const program = createProgram(gl);
  const texture = gl.createTexture();
  if (!texture) { gl.deleteProgram(program); throw new Error('Unable to allocate the ink texture'); }
  const uniform = Object.fromEntries(['size', 'pointer', 'velocity', 'time', 'enter', 'energy', 'scroll']
    .map(name => [name, gl.getUniformLocation(program, `u_${name}`)]));
  gl.useProgram(program);
  gl.bindTexture(gl.TEXTURE_2D, texture);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);

  const events = new AbortController();
  const { signal } = events;
  const finePointer = window.matchMedia('(pointer: fine)');
  let frame = 0;
  let visible = false;
  let disposed = false;
  let previousTime = 0;
  let elapsed = 0;
  let energy = 0;
  let pointerX = -1000;
  let pointerY = -1000;
  let velocityX = 0;
  let velocityY = 0;
  let targetScroll = 0;
  let scroll = 0;

  function schedule() {
    if (!disposed && visible && !document.hidden && !frame) frame = requestAnimationFrame(render);
  }

  function render(time: number) {
    frame = 0;
    const delta = previousTime ? Math.min(time - previousTime, 50) : 16;
    previousTime = time;
    elapsed += delta;
    energy *= Math.exp(-delta / 170);
    scroll += (targetScroll - scroll) * (1 - Math.exp(-delta / 100));
    const active = elapsed < 1250 || energy > 0.002 || scroll > 0.001;
    gl.uniform2f(uniform.pointer, pointerX, pointerY);
    gl.uniform2f(uniform.velocity, velocityX, velocityY);
    gl.uniform1f(uniform.time, elapsed / 1000);
    gl.uniform1f(uniform.enter, Math.min(elapsed / 1250, 1));
    gl.uniform1f(uniform.energy, energy);
    gl.uniform1f(uniform.scroll, scroll);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
    host.setAttribute('data-ready', '');
    host.toggleAttribute('data-active', active);
    if (elapsed < 1250 || energy > 0.002 || Math.abs(targetScroll - scroll) > 0.0002) schedule();
  }

  function resize() {
    const bounds = host.getBoundingClientRect();
    if (!bounds.width || !bounds.height) return;
    const maxTextureSize = gl.getParameter(gl.MAX_TEXTURE_SIZE) as number;
    const ratio = Math.min(window.devicePixelRatio || 1, 1.5,
      maxTextureSize / Math.max(bounds.width + 96, bounds.height + 96));
    const nameTexture = rasterizeName(host, ratio);
    canvas.width = nameTexture.width;
    canvas.height = nameTexture.height;
    gl.viewport(0, 0, canvas.width, canvas.height);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, nameTexture);
    gl.uniform2f(uniform.size, bounds.width + 96, bounds.height + 96);
    schedule();
  }

  function updateScroll() {
    const bounds = hero!.getBoundingClientRect();
    targetScroll = Math.min(1, Math.max(0, -bounds.top / bounds.height));
    schedule();
  }

  function pause() {
    cancelAnimationFrame(frame);
    frame = 0;
    previousTime = 0;
  }

  function dispose() {
    if (disposed) return;
    disposed = true;
    pause();
    events.abort();
    intersection.disconnect();
    size.disconnect();
    gl.deleteTexture(texture);
    gl.deleteProgram(program);
    canvas.remove();
    host.removeAttribute('data-ready');
    host.removeAttribute('data-active');
  }

  const intersection = new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    if (visible) { updateScroll(); schedule(); }
    else pause();
  });
  const size = new ResizeObserver(resize);
  canvas.addEventListener('webglcontextlost', dispose, { signal });
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) pause();
    else schedule();
  }, { signal });
  host.addEventListener('pointermove', (event) => {
    if (!finePointer.matches || event.pointerType === 'touch') return;
    const bounds = canvas.getBoundingClientRect();
    const nextX = event.clientX - bounds.left;
    const nextY = event.clientY - bounds.top;
    velocityX = Math.max(-35, Math.min(35, nextX - pointerX));
    velocityY = Math.max(-35, Math.min(35, nextY - pointerY));
    pointerX = nextX;
    pointerY = nextY;
    energy = 1;
    schedule();
  }, { passive: true, signal });
  host.addEventListener('pointerleave', () => { energy = Math.min(energy, 0.3); schedule(); }, { signal });
  window.addEventListener('scroll', updateScroll, { passive: true, signal });
  window.addEventListener('resize', resize, { passive: true, signal });
  document.fonts.addEventListener('loadingdone', resize, { signal });
  host.append(canvas);
  try {
    resize();
    size.observe(host);
    intersection.observe(hero);
  } catch (error) {
    dispose();
    throw error;
  }
  return dispose;
}
