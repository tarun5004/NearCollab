export function enhanceProblemStack(stack: HTMLElement) {
  const preference = matchMedia('(prefers-reduced-motion: no-preference) and (min-height: 600px)');
  const cards = Array.from(stack.querySelectorAll<HTMLElement>('[data-tilt]'));
  if (!('IntersectionObserver' in window)) return;
  let visible = false;
  let frame = 0;

  function update() {
    frame = 0;
    const approach = innerHeight * 0.48;
    const angles = cards.map((card) => {
      const pin = parseFloat(getComputedStyle(card).top);
      const remaining = card.getBoundingClientRect().top - pin;
      const progress = Math.max(0, Math.min(1, 1 - remaining / approach));
      return Number(card.dataset.tilt) * progress;
    });
    cards.forEach((card, index) => card.style.setProperty('--problem-rotation', `${angles[index]}deg`));
  }

  function schedule() {
    if (visible && preference.matches && !frame) frame = requestAnimationFrame(update);
  }

  const observer = new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    schedule();
  });
  observer.observe(stack);
  window.addEventListener('scroll', schedule, { passive: true });
  window.addEventListener('resize', schedule);
  preference.addEventListener('change', schedule);
}
