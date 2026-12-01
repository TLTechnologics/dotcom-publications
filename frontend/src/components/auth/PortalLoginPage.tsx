import React, { useEffect, useRef, useState } from 'react';
import { ArrowLeft, Lock, Loader2, User as UserIcon } from 'lucide-react';
import { api } from '../../services/api';
import { User } from '../../types';
import './admin-book-entry.css';

interface PortalLoginPageProps {
  onSuccess: (user: User) => void;
  onNavigate: (path: string) => void;
}

export const PortalLoginPage: React.FC<PortalLoginPageProps> = ({ onSuccess, onNavigate }) => {
  const scrollRef = useRef<HTMLElement>(null);
  const bookRef = useRef<HTMLDivElement>(null);
  const coverRef = useRef<HTMLDivElement>(null);
  const pageRef = useRef<HTMLDivElement>(null);
  const hintRef = useRef<HTMLParagraphElement>(null);
  const [identifier, setIdentifier] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [isOpen, setIsOpen] = useState(false);

  useEffect(() => {
    let frame = 0;
    let previousOpen = false;
    const draw = () => {
      frame = 0;
      const section = scrollRef.current;
      const book = bookRef.current;
      const cover = coverRef.current;
      const page = pageRef.current;
      if (!section || !book || !cover || !page) return;
      const range = Math.max(1, section.offsetHeight - window.innerHeight);
      const progress = window.matchMedia('(prefers-reduced-motion: reduce)').matches
        ? 0.5
        : Math.max(0, Math.min(1, -section.getBoundingClientRect().top / range));
      const ease = (n: number) => { const p = Math.max(0, Math.min(1, n)); return p * p * (3 - 2 * p); };
      const open = ease((progress - 0.08) / 0.42);
      const mobile = window.innerWidth <= 640;
      const zoom = ease((progress - (mobile ? 0.32 : 0.66)) / (mobile ? 0.26 : 0.3));
      const pageReveal = ease((progress - 0.13) / 0.18);
      const width = book.offsetWidth;
      const height = book.offsetHeight;
      const spreadFit = Math.min(1, (window.innerWidth * 0.9) / (2 * width));
      const pageFit = Math.min((window.innerWidth * 0.92) / width, ((window.innerHeight - 90) * 0.9) / height);
      const openScale = 1 + (spreadFit - 1) * open;
      const scale = openScale + (Math.max(1, pageFit) - openScale) * zoom;
      const x = (-openScale * width / 2 * (1 - open)) * (1 - zoom) + (-scale * width / 2) * zoom;
      book.style.transform = `translate(${x}px, -50%) scale(${scale})`;
      cover.style.transform = `rotateY(${-170 * open}deg)`;
      page.style.opacity = String(pageReveal);
      if (hintRef.current) hintRef.current.style.opacity = String(1 - ease(progress / 0.08));
      const nextOpen = pageReveal > 0.72;
      if (nextOpen !== previousOpen) {
        previousOpen = nextOpen;
        setIsOpen(nextOpen);
      }
    };
    const requestDraw = () => { if (!frame) frame = window.requestAnimationFrame(draw); };
    if (sessionStorage.getItem('dotcom_returning_account')) {
      const section = scrollRef.current;
      if (section) window.scrollTo({top: section.offsetTop + .6 * (section.offsetHeight - innerHeight), behavior: 'instant'});
    }
    draw();
    window.addEventListener('scroll', requestDraw, { passive: true });
    window.addEventListener('resize', requestDraw);
    return () => {
      window.cancelAnimationFrame(frame);
      window.removeEventListener('scroll', requestDraw);
      window.removeEventListener('resize', requestDraw);
    };
  }, []);

  const openBook = () => {
    const section = scrollRef.current;
    if (!section) return;
    const range = section.offsetHeight - window.innerHeight;
    const targetProgress = window.innerWidth <= 640 ? 0.6 : 0.43;
    window.scrollTo({ top: section.offsetTop + range * targetProgress, behavior: 'smooth' });
  };

  useEffect(() => {
    if (isOpen) pageRef.current?.querySelector('input')?.focus({preventScroll: true});
  }, [isOpen]);

  const handleLogin = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!identifier.trim() || !password) {
      setError('Enter your email or username and password to continue.');
      return;
    }
    setError('');
    setLoading(true);
    try {
      const response = await api.login(identifier.trim(), password);
      sessionStorage.setItem('dotcom_returning_account', '1');
      onSuccess(response.user);
    } catch (err: any) {
      setError(err.message || 'We could not verify those details. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <main className="admin-entry-shell" data-mode="unified">
      <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" />
      <button type="button" onClick={() => onNavigate('/')} className="admin-entry-back">
        <ArrowLeft size={16} /> Storefront
      </button>
      <section ref={scrollRef} className="admin-entry-scroll" aria-label="Account sign-in book">
        <div className="admin-entry-stage">
          <div className="admin-entry-book" ref={bookRef}>
            <div className="admin-entry-pages" aria-hidden="true" />
            <div className={`admin-entry-inside${isOpen ? ' is-open' : ''}`} ref={pageRef} inert={!isOpen}>
              <span className="admin-entry-eyebrow">Dotcom Publications</span>
              <h1>Welcome back</h1>
              <p className="admin-entry-intro">Sign in to continue to your account.</p>
              <form onSubmit={handleLogin} className="admin-entry-form">
                <label htmlFor="admin-identifier">Email or username</label>
                <div className="admin-entry-input-wrap">
                  <UserIcon size={15} aria-hidden="true" />
                  <input id="admin-identifier" type="text" autoComplete="username" required disabled={!isOpen || loading} value={identifier} onChange={(event) => { setIdentifier(event.target.value); setError(''); }} placeholder="you@dotcompublications.com" />
                </div>
                <label htmlFor="admin-password">Password</label>
                <div className="admin-entry-input-wrap">
                  <Lock size={15} aria-hidden="true" />
                  <input id="admin-password" type={showPassword ? 'text' : 'password'} autoComplete="current-password" required disabled={!isOpen || loading} value={password} onChange={(event) => { setPassword(event.target.value); setError(''); }} placeholder="Your password" />
                  <button type="button" className="admin-entry-show" onClick={() => setShowPassword((value) => !value)}>{showPassword ? 'Hide' : 'Show'}</button>
                </div>
                {error && <p className="admin-entry-error" role="alert">{error}</p>}
                <button type="submit" className="admin-entry-submit" disabled={loading || !isOpen}>
                  {loading ? <><Loader2 className="animate-spin" size={16} /> Checking access…</> : 'Sign in'}
                </button>
              </form>
              <p className="admin-entry-secure">Reader and administrator accounts · Secure sign-in</p>
              <button type="button" className="admin-entry-register" onClick={() => {
                const next = new URLSearchParams(window.location.search).get('next');
                onNavigate(next ? `/register?next=${encodeURIComponent(next)}` : '/register');
              }}>New here? Create a reader account</button>
            </div>
            <div className="admin-entry-cover" ref={coverRef} inert={isOpen}>
              <div className="admin-entry-cover-front">
                <span className="admin-entry-cover-mark">DP</span>
                <span className="admin-entry-cover-name">Dotcom Publications</span>
                <strong>Sign in</strong>
                <span className="admin-entry-cover-note">Reader &amp; publishing accounts</span>
                <button type="button" onClick={openBook} className="admin-entry-open">Open sign-in form</button>
              </div>
              <div className="admin-entry-cover-back" aria-hidden="true" />
            </div>
          </div>
          <p ref={hintRef} className="admin-entry-hint" aria-hidden="true">Scroll to open the book <span /></p>
          <span className="admin-entry-side-note">READER &amp; PUBLISHER ACCESS</span>
        </div>
      </section>
    </main>
  );
};
