import { motionClock } from './motion-clock';

function mountTimeline(_host: HTMLElement, section: HTMLElement, signal: AbortSignal) {
  const track = section.querySelector<HTMLElement>('.experience-track');
  if (!track) return () => {};
  motionClock(section, () => {
    const bounds = track.getBoundingClientRect();
    const progress = Math.min(1, Math.max(0, (innerHeight * 0.55 - bounds.top) / bounds.height));
    section.style.setProperty('--timeline-progress', String(progress));
    return false;
  }, signal);
  return () => section.style.removeProperty('--timeline-progress');
}

function mountSkillFocus(_host: HTMLElement, section: HTMLElement, signal: AbortSignal) {
  let active: HTMLElement | null = null;
  function reset() {
    active?.removeAttribute('data-lit');
    active?.style.removeProperty('--focus-x');
    active?.style.removeProperty('--focus-y');
    active = null;
  }
  section.addEventListener('pointermove', (event) => {
    if (event.pointerType === 'touch') return;
    const group = (event.target as Element).closest<HTMLElement>('.skill-group');
    if (group !== active) { reset(); active = group; }
    if (!active) return;
    const bounds = active.getBoundingClientRect();
    active.style.setProperty('--focus-x', `${event.clientX - bounds.left}px`);
    active.style.setProperty('--focus-y', `${event.clientY - bounds.top}px`);
    active.setAttribute('data-lit', '');
  }, { passive: true, signal });
  section.addEventListener('focusin', (event) => {
    reset();
    active = (event.target as Element).closest<HTMLElement>('.skill-group');
    active?.setAttribute('data-lit', '');
  }, { signal });
  section.addEventListener('focusout', (event) => {
    if (!section.contains(event.relatedTarget as Node | null)) reset();
  }, { signal });
  section.addEventListener('pointerleave', reset, { signal });
  return reset;
}

function mountContact(_host: HTMLElement, section: HTMLElement, signal: AbortSignal) {
  let active: HTMLElement | null = null;
  function reset() {
    active?.style.removeProperty('--link-shift-x');
    active?.style.removeProperty('--link-shift-y');
    active = null;
  }
  motionClock(section, () => {
    const progress = Math.min(1, Math.max(0, (innerHeight - section.getBoundingClientRect().top) / (innerHeight * 0.8)));
    section.style.setProperty('--contact-fill', `${progress * 100}%`);
    return false;
  }, signal);
  section.addEventListener('pointermove', (event) => {
    if (event.pointerType === 'touch') return;
    const link = (event.target as Element).closest<HTMLElement>('.contact-row');
    if (link !== active) { reset(); active = link; }
    if (!active) return;
    const bounds = active.getBoundingClientRect();
    const x = Math.max(-6, Math.min(6, (event.clientX - bounds.left - bounds.width / 2) * 0.04));
    const y = Math.max(-3, Math.min(3, (event.clientY - bounds.top - bounds.height / 2) * 0.12));
    active.style.setProperty('--link-shift-x', `${x}px`);
    active.style.setProperty('--link-shift-y', `${y}px`);
  }, { passive: true, signal });
  section.addEventListener('pointerleave', reset, { signal });
  section.addEventListener('focusin', reset, { signal });
  return () => {
    reset();
    section.style.removeProperty('--contact-fill');
  };
}

const effects = { timeline: mountTimeline, focus: mountSkillFocus, contact: mountContact };
export type MotionEffect = keyof typeof effects;

class MotionSurface extends HTMLElement {
  private lifecycle?: AbortController;
  private effect?: AbortController;
  private release?: () => void;
  private section?: HTMLElement;

  connectedCallback() {
    const section = this.closest('section');
    const mount = effects[this.dataset.effect as MotionEffect];
    if (!section || !mount) return;
    this.section = section;
    this.lifecycle = new AbortController();
    const motion = matchMedia('(prefers-reduced-motion: reduce)');
    const refresh = () => {
      this.stop();
      if (motion.matches || !this.isConnected) return;
      this.effect = new AbortController();
      this.release = mount(this, section, this.effect.signal);
      section.setAttribute('data-motion', '');
    };
    motion.addEventListener('change', refresh, { signal: this.lifecycle.signal });
    refresh();
  }

  private stop() {
    this.effect?.abort();
    this.release?.();
    this.release = undefined;
    this.section?.removeAttribute('data-motion');
  }

  disconnectedCallback() {
    this.lifecycle?.abort();
    this.stop();
    this.section = undefined;
  }
}

if (!customElements.get('motion-surface')) customElements.define('motion-surface', MotionSurface);
