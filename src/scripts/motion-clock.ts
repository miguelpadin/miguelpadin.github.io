/** One on-demand clock per surface; offscreen and hidden tabs never keep it alive. */
export function motionClock(section: HTMLElement, draw: (elapsed: number, delta: number) => boolean,
  signal: AbortSignal) {
  let visible = false;
  let frame = 0;
  let previous = 0;
  let elapsed = 0;

  function pause() {
    cancelAnimationFrame(frame);
    frame = 0;
    previous = 0;
  }

  function schedule() {
    if (!signal.aborted && visible && !document.hidden && !frame) frame = requestAnimationFrame(render);
  }

  function render(time: number) {
    frame = 0;
    const delta = previous ? Math.min(time - previous, 50) : 16;
    previous = time;
    elapsed += delta;
    if (draw(elapsed, delta)) schedule();
  }

  const observer = new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    if (visible) schedule();
    else pause();
  });
  observer.observe(section);
  window.addEventListener('scroll', schedule, { passive: true, signal });
  window.addEventListener('resize', schedule, { passive: true, signal });
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) pause();
    else schedule();
  }, { signal });
  signal.addEventListener('abort', () => { pause(); observer.disconnect(); }, { once: true });
  return schedule;
}
