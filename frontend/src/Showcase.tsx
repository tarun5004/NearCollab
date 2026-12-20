import { useId, useRef, useState, type KeyboardEvent } from 'react';
import { DemoVideo } from './DemoVideo';

export type Example = {
  tab: string;
  label: string;
  title: string;
  details: string;
  image: 'creator-still-life' | 'campaign-still-life';
  video: string;
  videoLabel: string;
  destination: string;
  action: string;
};

function ExamplePanel({ example, priority }: { example: Example; priority: boolean }) {
  const width = 1200;
  return (
    <div className="nc-example-grid">
      <div className="nc-showcase-photo">
        <img
          src={`/static/${example.image}.webp`}
          srcSet={`/static/${example.image}-400.webp 400w, /static/${example.image}-800.webp 800w, /static/${example.image}.webp ${width}w`}
          sizes="(max-width: 680px) calc(100vw - 54px), (max-width: 900px) 48vw, 600px"
          width={width}
          height={width * 3 / 4}
          alt=""
          fetchPriority={priority ? 'high' : 'auto'}
          decoding="async"
        />
        <DemoVideo source={example.video} label={example.videoLabel} />
      </div>
      <div className="nc-example-copy min-w-0">
        <span className="nc-sample-label">{example.label} · Demo data</span>
        <h2>{example.title}</h2>
        <p>{example.details}</p>
        <a className="nc-inline-action" href={example.destination}>
          {example.action} <span aria-hidden="true">→</span>
        </a>
      </div>
    </div>
  );
}

export function Showcase({ examples }: { examples: Example[] }) {
  const id = useId();
  const [selected, select] = useState(0);
  const tabs = useRef<Array<HTMLButtonElement | null>>([]);
  function navigate(event: KeyboardEvent<HTMLButtonElement>, index: number) {
    const last = examples.length - 1;
    const next = {
      ArrowLeft: index === 0 ? last : index - 1,
      ArrowRight: index === last ? 0 : index + 1,
      Home: 0,
      End: last,
    }[event.key];
    if (next === undefined) return;
    event.preventDefault();
    select(next);
    tabs.current[next]?.focus();
  }

  return (
    <>
      <div className="nc-showcase-tabs flex justify-center" role="tablist" aria-label="NearCollab examples">
        {examples.map((example, index) => (
          <button
            type="button"
            className="nc-showcase-tab"
            key={example.tab}
            role="tab"
            aria-selected={index === selected}
            id={`${id}-tab-${index}`}
            aria-controls={`${id}-panel-${index}`}
            tabIndex={index === selected ? 0 : -1}
            ref={(button) => { tabs.current[index] = button; }}
            onClick={() => select(index)}
            onKeyDown={(event) => navigate(event, index)}
          >{example.tab}</button>
        ))}
      </div>
      <div className="nc-showcase-stage">
        {examples.map((example, index) => (
          <div
            hidden={index !== selected}
            key={example.tab}
            role="tabpanel"
            id={`${id}-panel-${index}`}
            aria-labelledby={`${id}-tab-${index}`}
          >
            {index === selected && <ExamplePanel example={example} priority={index === 0} />}
          </div>
        ))}
      </div>
    </>
  );
}
