import type { Example } from './Showcase';

const mount = document.querySelector<HTMLElement>('[data-nearcollab-showcase]');
const data = document.querySelector('#near-showcase-data');
const stage = mount?.querySelector('.nc-showcase-stage');

if (mount && data?.textContent && stage) {
  const examples = JSON.parse(data.textContent) as Example[];
  if (examples.length > 1) {
    let observer: IntersectionObserver | undefined;
    let loading = false;

    const mountShowcase = async () => {
      if (loading) return;
      loading = true;
      try {
        const [{ createRoot }, { Showcase }] = await Promise.all([
          import('react-dom/client'), import('./Showcase'),
        ]);
        createRoot(mount).render(<Showcase examples={examples} />);
        observer?.disconnect();
      } catch {
        // Keep the server-rendered examples navigable if the enhancement fails.
        loading = false;
      }
    };

    if ('IntersectionObserver' in window) {
      observer = new IntersectionObserver(([entry]) => {
        if (entry.intersectionRatio >= 0.6) void mountShowcase();
      }, { threshold: 0.6 });
      observer.observe(stage);
    } else {
      void mountShowcase();
    }
  }
}
