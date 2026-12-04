import { useEffect, useState, type CSSProperties } from 'react';
import { Check, Palette, Globe, RotateCcw } from 'lucide-react';
import type { SiteSettings } from '../types';
import { customerThemes, themeVariables } from '../themes';
import { api } from '../services/api';
import { useToast } from '../context/ToastContext';
import { Button } from '../components/ui/Button';
import './design-page.css';

export function DesignPage({ settings, onSaved }: { settings: SiteSettings | null; onSaved: (settings: SiteSettings) => void }) {
  const toast = useToast();
  const [selected, setSelected] = useState(settings?.customer_theme || 'heritage');
  const [saving, setSaving] = useState(false);
  useEffect(() => { if (settings) setSelected(settings.customer_theme || 'heritage'); }, [settings?.customer_theme]);
  const theme = customerThemes.find((t) => t.id === selected) ?? customerThemes[0];
  const changed = selected !== (settings?.customer_theme || 'heritage');
  async function save() {
    setSaving(true);
    try {
      const saved = await api.updateTheme(selected);
      onSaved(saved);
      toast.success('Website theme applied', `${theme.name} is now live across customer pages.`);
    } catch (error) { toast.error('Theme could not be saved', (error as Error).message); }
    finally { setSaving(false); }
  }
  if (!settings) return <p role="status">Loading website design settings. If this continues, refresh the page.</p>;
  return <div className="design-page">
    <div className="design-heading"><div><h1>Website design</h1><p>Choose a color story for your bookstore. Preview it here, then apply it for every visitor.</p></div><Palette size={28} /></div>
    <div className="design-layout">
      <section className="theme-library"><h2>Color library <span>{customerThemes.length} curated palettes</span></h2>
        <div className="theme-grid" role="radiogroup" aria-label="Website color theme">
          {customerThemes.map((t) => <button key={t.id} type="button" role="radio" aria-checked={selected === t.id} className={`theme-option ${selected === t.id ? 'selected' : ''}`} onClick={() => setSelected(t.id)} disabled={saving}>
            <span className="theme-swatches">{[t.accent, t.paper, t.background, t.ink].map((c) => <i key={c} style={{ background: c }} />)}</span>
            <strong>{t.name}{selected === t.id && <Check size={17} />}</strong><small>{t.mood}</small>
            {(settings?.customer_theme || 'heritage') === t.id && <span className="theme-live">Live theme</span>}
          </button>)}
        </div>
      </section>
      <aside className="theme-preview-panel"><div className="preview-caption"><span>Live preview</span><small>Changes are saved only when applied</small></div>
        <div className="theme-preview" style={themeVariables(selected) as CSSProperties}>
          <header><strong>Dotcom Publications</strong><span>Books · About · Contact</span></header>
          <div className="preview-bookstore"><small>A place for curious minds</small><h2>Your next chapter starts here.</h2><p>Discover books, ideas and stories worth keeping.</p><span className="preview-cta">Explore books</span></div>
          <div className="preview-product"><div className="preview-book"><span>DOTCOM</span><strong>The art<br />of reading</strong><small>Color preview</small></div><div><small>Selected edition</small><h3>A considered collection</h3><p>Thoughtfully published.<br />Made to be discovered.</p><strong>₹500</strong><span className="preview-cta">Add to cart</span></div></div>
          <footer>Books, details, cart, checkout and reader accounts</footer>
        </div>
        <div className="theme-apply"><div><strong>{theme.name}</strong><p>{changed ? 'Preview has unsaved changes' : 'This theme is live on your website'}</p></div>
          <Button onClick={save} disabled={!settings || !changed} loading={saving} icon={<Globe size={16} />}>Apply theme</Button>
          {changed && <button className="theme-reset" disabled={saving} onClick={() => setSelected(settings?.customer_theme || 'heritage')}><RotateCcw size={14} /> Discard preview</button>}
        </div>
      </aside>
    </div>
  </div>;
}
