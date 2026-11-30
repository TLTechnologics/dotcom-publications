import React, { useEffect, useRef, useState } from 'react';
import { ArrowRight } from 'lucide-react';
import { AnimatedHeading } from './AnimatedHeading';

const clamp01 = (value: number) => Math.max(0, Math.min(1, value));
const ease = (value: number) => {
  const progress = clamp01(value);
  return progress * progress * (3 - 2 * progress);
};

interface Props {
  heading: string;
  description: string;
  backdrop: string;
  onExplore: () => void;
}

export const BookOpeningHero: React.FC<Props> = ({ heading, description, backdrop, onExplore }) => {
  const scrollRef = useRef<HTMLElement>(null);
  const bookRef = useRef<HTMLDivElement>(null);
  const coverRef = useRef<HTMLDivElement>(null);
  const pageRef = useRef<HTMLDivElement>(null);
  const hintRef = useRef<HTMLParagraphElement>(null);
  const [hasOpened, setHasOpened] = useState(false);
  const hasOpenedRef = useRef(false);

  useEffect(() => {
    let frame = 0;
    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const draw = () => {
      frame = 0;
      const section = scrollRef.current;
      const book = bookRef.current;
      const cover = coverRef.current;
      const page = pageRef.current;
      if (!section || !book || !cover || !page) return;

      const range = Math.max(1, section.offsetHeight - window.innerHeight);
      const progress = reducedMotion ? 1 : clamp01(-section.getBoundingClientRect().top / range);
      const open = ease((progress - 0.08) / 0.42);
      const mobile = window.innerWidth <= 640;
      const zoom = ease((progress - (mobile ? 0.43 : 0.58)) / (mobile ? 0.28 : 0.34));
      const pageReveal = ease((progress - 0.15) / 0.22);
      const width = book.offsetWidth;
      const height = book.offsetHeight;
      const spreadFit = Math.min(1, (window.innerWidth * 0.92) / (2 * width));
      // Fit the open right-hand page to the viewport so the final scroll beat feels immersive.
      const pageFit = Math.min((window.innerWidth * 0.96) / width, (window.innerHeight * 0.96) / height);
      const openScale = 1 + (spreadFit - 1) * open;
      const scale = openScale + (Math.max(1, pageFit) - openScale) * zoom;
      const x = (-openScale * width / 2 * (1 - open)) * (1 - zoom) + (-scale * width / 2) * zoom;

      book.style.transform = `translate(${x}px, -50%) scale(${scale})`;
      cover.style.transform = `rotateY(${-172 * open}deg)`;
      page.style.opacity = String(pageReveal);
      page.style.pointerEvents = pageReveal > 0.96 ? 'auto' : 'none';
      if (pageReveal > 0.72 && !hasOpenedRef.current) {
        hasOpenedRef.current = true;
        setHasOpened(true);
      }
      if (hintRef.current) hintRef.current.style.opacity = String(1 - ease(progress / 0.08));
    };
    const requestDraw = () => { if (!frame) frame = window.requestAnimationFrame(draw); };
    draw();
    window.addEventListener('scroll', requestDraw, { passive: true });
    window.addEventListener('resize', requestDraw);
    return () => {
      window.cancelAnimationFrame(frame);
      window.removeEventListener('scroll', requestDraw);
      window.removeEventListener('resize', requestDraw);
    };
  }, []);

  return (
    <section ref={scrollRef} className="hero-book-scroll" aria-label="Dotcom Publications introduction">
      <div className="hero-book-stage">
        <img className="hero-book-backdrop" src={backdrop} alt="" aria-hidden="true" />
        <div className="hero-book-vignette" aria-hidden="true" />
        <div className="hero-book" ref={bookRef}>
          <div className="hero-book-pages" aria-hidden="true" />
          <div ref={pageRef} className={`hero-book-inside${hasOpened ? ' is-open' : ''}`} aria-hidden={!hasOpened}>
            <span className="hero-book-label">Independent academic publishing</span>
            <AnimatedHeading key={hasOpened ? 'hero-open' : 'hero-closed'} as="h1" text={heading} className="hero-book-heading" />
            <p className="hero-book-description">{description}</p>
            <button type="button" className="hero-book-cta" onClick={onExplore} tabIndex={hasOpened ? 0 : -1}>
              Browse academic books <ArrowRight size={15} />
            </button>
          </div>
          <div className="hero-book-cover" ref={coverRef}>
            <div className="hero-book-cover-front">
              <span className="hero-book-mark">DP</span>
              <span className="hero-book-name">Dotcom Publications</span>
              <strong>Academic<br />&amp; Educational<br />Publishers</strong>
              <span className="hero-book-rule" />
              <small>Knowledge, carefully published</small>
            </div>
            <div className="hero-book-cover-back" aria-hidden="true" />
          </div>
        </div>
        <p ref={hintRef} className="hero-book-hint" aria-hidden="true">Scroll to open the book <span /></p>
      </div>
    </section>
  );
};
