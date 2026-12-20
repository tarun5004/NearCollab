import { useEffect, useRef, useState } from 'react';

export function DemoVideo({ source, label }: { source: string; label: string }) {
  const videoRef = useRef<HTMLVideoElement>(null);
  const playback = useRef<'automatic' | 'manual' | 'paused'>('automatic');
  const [playing, setPlaying] = useState(false);
  const [started, setStarted] = useState(false);
  const [unavailable, setUnavailable] = useState(false);

  useEffect(() => {
    const video = videoRef.current;
    if (!video || !('IntersectionObserver' in window)) return;
    const preference = matchMedia('(prefers-reduced-motion: reduce)');
    let ratio = 0;

    function sync() {
      if (!video) return;
      const mode = playback.current;
      const shouldPlay = !document.hidden && (
        mode === 'manual' ? ratio > 0 : mode === 'automatic' && !preference.matches && ratio >= 0.55
      );
      if (shouldPlay) {
        void video.play().catch(() => {});
      } else {
        video.pause();
      }
    }

    const observer = new IntersectionObserver(([entry]) => {
      ratio = entry.isIntersecting ? entry.intersectionRatio : 0;
      sync();
    }, { threshold: [0, 0.55] });
    observer.observe(video);
    document.addEventListener('visibilitychange', sync);
    preference.addEventListener('change', sync);
    return () => {
      observer.disconnect();
      document.removeEventListener('visibilitychange', sync);
      preference.removeEventListener('change', sync);
      video.pause();
    };
  }, []);

  function toggle() {
    const video = videoRef.current;
    if (!video) return;
    if (video.paused) {
      playback.current = 'manual';
      void video.play().catch(() => {});
    } else {
      playback.current = 'paused';
      video.pause();
    }
  }

  return (
    <>
      <video
        ref={videoRef}
        className="nc-demo-video"
        data-started={started && !unavailable}
        src={source}
        aria-label={label}
        muted
        playsInline
        loop
        preload="none"
        onPlaying={() => { setStarted(true); setPlaying(true); }}
        onPause={() => setPlaying(false)}
        onError={() => { setUnavailable(true); setPlaying(false); }}
      />
      {!unavailable && <button type="button" className="nc-demo-control" onClick={toggle}>
        {playing ? 'Pause demo' : 'Play demo'}
      </button>}
    </>
  );
}
