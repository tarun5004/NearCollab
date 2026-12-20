import { animate } from 'motion/mini';
import { motionConfig } from './motion';
import { enhanceProblemStack } from './problem-stack';
import './ui.css';

document.querySelectorAll<HTMLElement>('[data-problem-stack]').forEach(enhanceProblemStack);

const preference = matchMedia('(prefers-reduced-motion: reduce)');
const { duration, distance, threshold, stagger } = motionConfig.section;

for (const menu of document.querySelectorAll<HTMLDetailsElement>('.nc-public-header .public-menu')) {
  menu.addEventListener('keydown', (event) => {
    if (event.key !== 'Escape' || !menu.open) return;
    event.preventDefault();
    menu.open = false;
    menu.querySelector('summary')?.focus();
  });
  menu.addEventListener('click', (event) => {
    if (event.target instanceof Element && event.target.closest('nav a')) menu.open = false;
  });
}

if (!preference.matches && 'IntersectionObserver' in window) {
  const observer = new IntersectionObserver((entries) => {
    for (const { target, isIntersecting } of entries) {
      if (!isIntersecting) continue;
      observer.unobserve(target);
      if (preference.matches || target.contains(document.activeElement)) continue;
      const items = target.querySelectorAll('[data-reveal-item]');
      const reveal = items.length ? Array.from(items) : [target];
      reveal.forEach((item, index) => animate(item, {
        opacity: [0.72, 1],
        transform: [`translateY(${distance}px)`, 'translateY(0px)'],
      }, { duration, delay: index * stagger, ease: motionConfig.easing }));
    }
  }, { threshold });

  document.querySelectorAll('[data-reveal]').forEach((element) => {
    if (element.getBoundingClientRect().top >= innerHeight) observer.observe(element);
  });
}
