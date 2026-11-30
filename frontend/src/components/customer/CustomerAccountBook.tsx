import { useEffect, useMemo, useState, type FormEvent } from 'react';
import { ArrowLeft, ArrowRight, BookOpen, Eye, EyeOff, Heart, LoaderCircle, UserRound } from 'lucide-react';
import type { Book, Order, User } from '../../types';
import { api } from '../../services/api';
import { ProductCover } from './BookMechanics';
import './customer-account-book.css';

type Mode = 'register' | 'profile';
type Props = {
  mode: Mode;
  user?: User | null;
  likedBooks?: Book[];
  onNavigate: (path: string) => void;
  onRegistered?: (user: User) => void;
  onProfileUpdated?: (user: User) => void;
  onLogout?: () => void;
};

export function CustomerAccountBook({ mode, user, likedBooks = [], onNavigate, onRegistered, onProfileUpdated, onLogout }: Props) {
  const [page, setPage] = useState(0);
  const [fullName, setFullName] = useState(user?.full_name ?? '');
  const [email, setEmail] = useState(user?.email ?? '');
  const [phone, setPhone] = useState(user?.phone ?? '');
  const [address, setAddress] = useState(user?.address ?? '');
  const [city, setCity] = useState(user?.city ?? '');
  const [state, setState] = useState(user?.state ?? '');
  const [pincode, setPincode] = useState(user?.pincode ?? '');
  const [password, setPassword] = useState('');
  const [confirmation, setConfirmation] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmation, setShowConfirmation] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);
  const [orders, setOrders] = useState<Order[]>([]);
  const [ordersLoading, setOrdersLoading] = useState(false);
  const requestedReturn = new URLSearchParams(location.search).get('next') || '/profile';
  const returnTo = ['/checkout', '/profile', '/books', '/cart', '/'].includes(requestedReturn) ? requestedReturn : '/profile';
  const pages = mode === 'register' ? 3 : 4;
  const title = mode === 'register' ? 'Create your reader account' : 'Reader profile';

  useEffect(() => {
    if (mode === 'profile' && user?.role === 'customer') {
      setOrdersLoading(true);
      api.getCustomerOrders().then(setOrders).catch(() => setOrders([])).finally(() => setOrdersLoading(false));
    }
  }, [mode, user?.id]);

  const favorites = useMemo(() => likedBooks, [likedBooks]);
  const updateProfile = async (event: FormEvent) => {
    event.preventDefault();
    setError('');
    setNotice('');
    setBusy(true);
    try {
      const shippingAddress = address.trim() && city.trim() && state.trim() && pincode.trim()
        ? { address: address.trim(), city: city.trim(), state: state.trim(), pincode: pincode.trim() }
        : {};
      const updated = await api.updateCustomerProfile({
        full_name: fullName.trim(), email: email.trim(), ...(phone.trim() ? { phone: phone.trim() } : {}), ...shippingAddress,
      });
      onProfileUpdated?.(updated);
      setNotice('Your reader details have been saved.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'We could not save these details. Please try again.');
    } finally {
      setBusy(false);
    }
  };

  const register = async (event: FormEvent) => {
    event.preventDefault();
    setError('');
    setBusy(true);
    try {
      if (password !== confirmation) throw new Error('Your passwords do not match.');
      const created = await api.registerCustomer({
        full_name: fullName.trim(), email: email.trim(), phone: phone.trim(),
        address: address.trim(), city: city.trim(), state: state.trim(), pincode: pincode.trim(), password,
      });
      onRegistered?.(created);
      onNavigate(returnTo);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'We could not create your account. Please try again.');
    } finally {
      setBusy(false);
    }
  };

  const next = () => {
    setError('');
    if (mode === 'register' && page === 0 && (fullName.trim().length < 2 || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim()) || phone.trim().length < 8)) {
      setError('Enter your name, a valid email address and phone number to continue.');
      return;
    }
    if (mode === 'register' && page === 1 && (!address.trim() || !city.trim() || !state.trim() || !/^\d{6}$/.test(pincode.trim()))) {
      setError('Complete your delivery address and enter a six-digit PIN code.');
      return;
    }
    setPage((current) => Math.min(pages - 1, current + 1));
  };

  const passwordField = (label: string, value: string, setValue: (value: string) => void, visible: boolean, setVisible: (value: boolean) => void) => (
    <label className="account-password-label">{label}
      <span className="account-password-control">
        <input type={visible ? 'text' : 'password'} autoComplete="new-password" minLength={8} required value={value} onChange={event => setValue(event.target.value)} />
        <button type="button" className="account-password-toggle" aria-label={`${visible ? 'Hide' : 'Show'} ${label.toLowerCase()}`} aria-pressed={visible} onClick={() => setVisible(!visible)}>
          {visible ? <EyeOff size={18}/> : <Eye size={18}/>}<span>{visible ? 'Hide' : 'Show'}</span>
        </button>
      </span>
    </label>
  );

  return (
    <main className="account-book-world">
      <button className="account-back" onClick={() => onNavigate('/')}><ArrowLeft size={17}/> Storefront</button>
      <section className="account-book" aria-label={title}>
        <div className="account-book-spine" aria-hidden="true" />
        <article className="account-page">
          <header><span>Dotcom Publications</span><span>Reader account</span></header>
          {mode === 'register' ? (
            page === 0 ? <div className="account-page-content account-register-contact">
              <small>Registration · Page 1 of 3</small><UserRound/><h1>Your contact details</h1>
              <label>Full name<input autoComplete="name" required minLength={2} value={fullName} onChange={event=>setFullName(event.target.value)} /></label>
              <label>Email address<input type="email" autoComplete="email" required value={email} onChange={event=>setEmail(event.target.value)} /></label>
              <label>Phone number<input type="tel" autoComplete="tel" required minLength={8} value={phone} onChange={event=>setPhone(event.target.value)} /></label>
              {error && <p className="account-error" role="alert">{error}</p>}
              <button className="account-action" onClick={next}>Continue <ArrowRight size={17}/></button>
            </div> : page === 1 ? <div className="account-page-content">
              <small>Registration · Page 2 of 3</small><BookOpen/><h1>Delivery address</h1><p>Add the address you’d like us to use when you place an order.</p>
              <label>Street address<input autoComplete="street-address" required value={address} onChange={event=>setAddress(event.target.value)} /></label>
              <div className="account-field-row"><label>City<input autoComplete="address-level2" required value={city} onChange={event=>setCity(event.target.value)} /></label><label>State<input autoComplete="address-level1" required value={state} onChange={event=>setState(event.target.value)} /></label></div>
              <label>PIN code<input inputMode="numeric" autoComplete="postal-code" pattern="[0-9]{6}" maxLength={6} required value={pincode} onChange={event=>setPincode(event.target.value.replace(/\D/g, '').slice(0, 6))} /></label>
              {error && <p className="account-error" role="alert">{error}</p>}
              <div className="account-actions"><button type="button" className="account-secondary" onClick={()=>setPage(0)}><ArrowLeft size={16}/> Back</button><button className="account-action" onClick={next}>Continue <ArrowRight size={16}/></button></div>
            </div> : <form className="account-page-content" onSubmit={register}>
              <small>Registration · Page 3 of 3</small><BookOpen/><h1>Choose a password</h1><p>Use at least eight characters to protect your reader account.</p>
              {passwordField('Create password', password, setPassword, showPassword, setShowPassword)}
              {passwordField('Confirm password', confirmation, setConfirmation, showConfirmation, setShowConfirmation)}
              {error && <p className="account-error" role="alert">{error}</p>}
              <div className="account-actions"><button type="button" className="account-secondary" onClick={()=>setPage(1)}><ArrowLeft size={16}/> Back</button><button className="account-action" disabled={busy}>{busy?<LoaderCircle className="account-spinner" size={16}/>:null} Create account</button></div>
            </form>
          ) : <div className="account-page-content account-profile-content">
            <small>Reader account · Page {page + 1} of {pages}</small>
            {page === 0 ? <form onSubmit={updateProfile}><UserRound/><h1>Profile details</h1><p>Keep your contact details current for account and order updates.</p>
              <label>Full name<input autoComplete="name" required minLength={2} value={fullName} onChange={event=>setFullName(event.target.value)}/></label>
              <label>Email address<input type="email" autoComplete="email" required value={email} onChange={event=>setEmail(event.target.value)}/></label>
              <label>Phone number<input type="tel" autoComplete="tel" required minLength={8} value={phone} onChange={event=>setPhone(event.target.value)}/></label>
              {error && <p className="account-error" role="alert">{error}</p>}{notice && <p role="status" className="account-notice">{notice}</p>}
              <button className="account-action" disabled={busy}>{busy?<LoaderCircle className="account-spinner" size={16}/>:null} Save details</button>
            </form> : page === 1 ? <form onSubmit={updateProfile}><BookOpen/><h1>Delivery address</h1><p>Update the address saved for your orders.</p>
              <label>Street address<input autoComplete="street-address" required value={address} onChange={event=>setAddress(event.target.value)}/></label>
              <div className="account-field-row"><label>City<input autoComplete="address-level2" required value={city} onChange={event=>setCity(event.target.value)}/></label><label>State<input autoComplete="address-level1" required value={state} onChange={event=>setState(event.target.value)}/></label></div>
              <label>PIN code<input inputMode="numeric" autoComplete="postal-code" pattern="[0-9]{6}" maxLength={6} required value={pincode} onChange={event=>setPincode(event.target.value.replace(/\D/g, '').slice(0, 6))}/></label>
              {error && <p className="account-error" role="alert">{error}</p>}{notice && <p role="status" className="account-notice">{notice}</p>}
              <button className="account-action" disabled={busy}>{busy?<LoaderCircle className="account-spinner" size={16}/>:null} Save address</button>
            </form> : page === 2 ? <><BookOpen/><h1>Purchase history</h1>{ordersLoading?<p>Loading your orders…</p>:orders.length?<div className="account-order-list">{orders.map(order=><article key={order.id}><strong>{order.order_number}</strong><span>{new Date(order.created_at).toLocaleDateString()}</span><span>{order.status} · ₹{order.total_amount.toLocaleString('en-IN')}</span><small>{order.items?.map(item=>item.title).join(', ')}</small></article>)}</div>:<p>Your completed orders will appear here.</p>}</>
              : <><Heart/><h1>Liked books</h1>{favorites.length?<div className="account-liked-list">{favorites.map(book=><button key={book.id} onClick={()=>onNavigate('/books/'+book.id)}><ProductCover src={book.cover_image} title={book.title}/><span><strong>{book.title}</strong><small>{book.authors?.map(author=>author.name).join(', ')}</small></span><ArrowRight size={16}/></button>)}</div>:<p>Books you like will appear here.</p>}</>}
          </div>}
          <footer><span>{mode==='register'?'New reader registration':'Personal account'}</span>{mode === 'profile' && <button className="account-inline-logout" onClick={onLogout}>Sign out</button>}<b>{page+1}</b></footer>
        </article>
        <aside className="account-page-side">
          {mode === 'register' ? <>
            <small>Dotcom Publications · Reader services</small>
            <h2>{['A place for every title.', 'Orders, delivered thoughtfully.', 'Your account starts here.'][page]}</h2>
            <p>{[
              'Keep liked books and your purchases together, ready whenever you return.',
              'Save a delivery address now, then review and confirm it whenever you order.',
              'A secure account keeps your book list and purchase history in one place.',
            ][page]}</p>
            <small>Already have an account?</small>
            <button onClick={() => {
              const nextPath = new URLSearchParams(location.search).get('next');
              onNavigate(nextPath ? `/login?next=${encodeURIComponent(nextPath)}` : '/login');
            }}>Sign in <ArrowRight size={16}/></button>
          </> : <>
            <small>Reader account · {page + 1} of {pages}</small>
            <h2>{['Your details', 'Delivery address', 'Orders at a glance', 'A list for later'][page]}</h2>
            <p>{[
              'Manage the contact details connected to your reader account.',
              'Keep the address used for your orders accurate and up to date.',
              'Review order dates, titles and delivery status from your purchases.',
              `${favorites.length} ${favorites.length === 1 ? 'book is' : 'books are'} saved in your liked list.`,
            ][page]}</p>
            <button onClick={() => onNavigate('/books')}>Browse the bookstore <ArrowRight size={16}/></button>
          </>}
        </aside>
      </section>
      {mode === 'profile' && <nav className="account-page-turns" aria-label="Profile pages">
        <button disabled={page===0} onClick={()=>setPage(current=>Math.max(0,current-1))}><ArrowLeft size={17}/> Previous</button>
        <span>Page {page+1} of {pages}</span>
        <button disabled={page===pages-1} onClick={()=>setPage(current=>Math.min(pages-1,current+1))}>Next <ArrowRight size={17}/></button>
      </nav>}
    </main>
  );
}
