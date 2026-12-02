import { lazy, Suspense, useState, useMemo, useEffect, useRef } from 'react';
import type { Book, Category, LandingPageContent, SiteSettings, OrderItem, Order, User } from '../../types';
import { CheckCircle2 } from 'lucide-react';
import { api, ApiError } from '../../services/api';
import { useToast } from '../../context/ToastContext';
import { Modal } from '../ui/Modal';
import { Button } from '../ui/Button';

import { usableCover } from './BookMechanics';
import { EditorialStorefront } from './EditorialStorefront';
import { DetailBook, OrderClipboard, CheckoutSheet } from './PublicationOverlays';
import { CustomerAccountBook } from './CustomerAccountBook';
import './publication-overlays.css';

const InteractiveBookReader = lazy(() => import('../books/InteractiveBookReader').then(module => ({default: module.InteractiveBookReader})));

interface CartItem extends OrderItem {
  availability_status?: string;
  cover_image?: string | null;
  base_price?: number;
  stock_quantity?: number | null;
}

interface CustomerStorefrontProps {
  catalogueLoading: boolean;
  catalogueError: boolean;
  retryCatalogue: () => void;
  books: Book[];
  categories: Category[];
  landingContent: LandingPageContent | null;
  siteSettings: SiteSettings | null;
  onNavigate: (path: string) => void;
  isAdminLoggedIn?: boolean;
  currentPath?: string;
  customerUser?: User | null;
  onCustomerAuthenticated: (user: User) => void;
  onCustomerProfileUpdated: (user: User) => void;
  onCustomerLogout: () => void;
}

export const CustomerStorefront: React.FC<CustomerStorefrontProps> = ({
  books,
  categories: effectiveCategories, catalogueLoading, catalogueError, retryCatalogue,
  landingContent,
  siteSettings,
  onNavigate,
  isAdminLoggedIn = false,
  currentPath,
  customerUser,
  onCustomerAuthenticated,
  onCustomerProfileUpdated,
  onCustomerLogout,
}) => {
  const toast = useToast();

  const effectiveBooks = books;

  const [cart, setCart] = useState<CartItem[]>(() => {
    try {
      const saved = localStorage.getItem('dotcom_cart');
      const parsed = saved ? JSON.parse(saved) : [];
      return Array.isArray(parsed)
        ? parsed.filter(
            (i) => i && Number.isSafeInteger(i.quantity) && i.quantity > 0 && Number.isFinite(i.price),
          )
        : [];
    } catch {
      return [];
    }
  });
  const [guestLikes, setGuestLikes] = useState<number[]>(() => {
    try {
      const saved = JSON.parse(localStorage.getItem('dotcom_liked_books') || '[]');
      return Array.isArray(saved) ? saved.filter((id): id is number => Number.isSafeInteger(id) && id > 0) : [];
    } catch {
      return [];
    }
  });

  const [readerLikes, setReaderLikes] = useState<Book[]>([]);
  const [likesError, setLikesError] = useState(false);
  const [likesAttempt, retryLikes] = useState(0);
  const pendingLikes = useRef(new Set<number>());
  useEffect(() => {
    if (!customerUser) return;
    let live = true;
    api.getLikes().then(rows => { if (live) { setReaderLikes(rows); setLikesError(false); } })
      .catch(() => { if (live) setLikesError(true); });
    return () => { live = false; };
  }, [customerUser?.id, likesAttempt]);
  const likedBookIds = customerUser ? readerLikes.map(b => b.id) : guestLikes;
  const path = currentPath || '/';
  const productPath = path.match(/^\/books\/(\d+)$/);
  const isCartOpen = path === '/cart';
  const isCheckoutRoute = path === '/checkout';
  const isCheckoutOpen = isCheckoutRoute && customerUser?.role === 'customer';
  const foreground = !!productPath || isCartOpen || isCheckoutRoute;
  const background = foreground ? history.state?.publicationUnderlay || (productPath ? '/books' : '/') : path;
  const [entryProduct, setEntryProduct] = useState(() =>
    productPath && !matchMedia('(prefers-reduced-motion:reduce)').matches ? path : null,
  );
  const arriving = entryProduct === path;
  useEffect(() => {
    if (entryProduct && path !== entryProduct) setEntryProduct(null);
  }, [entryProduct, path]);
  const productId = Number(productPath?.[1] || (foreground && history.state?.publicationProduct));
  const [detail, setDetail] = useState<Book | null>(null);
  const [detailPending, setDetailPending] = useState(false);
  const [detailError, setDetailError] = useState(false);
  const [detailAttempt, retryDetail] = useState(0);
  const selectedBook = detail?.id === productId ? detail : effectiveBooks.find(b => b.id === productId);
  useEffect(() => {
    if (!productId || selectedBook) return;
    let live = true;
    setDetailPending(true);
    setDetailError(false);
    api.getBook(productId).then(b => { if (live && !b.is_draft) setDetail(b); })
      .catch(err => { if (live) setDetailError(!(err instanceof ApiError && err.status === 404)); })
      .finally(() => { if (live) setDetailPending(false); });
    return () => { live = false; };
  }, [productId, selectedBook?.id, detailAttempt]);
  useEffect(() => {
    if (!productId || !productPath || !selectedBook) {
      document.querySelectorAll('[data-publication-meta]').forEach(tag => tag.remove());
      document.title = 'Dotcom Publications — Editorial Publishing Platform';
      return;
    }
    const book = selectedBook;
    document.title = book.seo_title || book.title;
    const update = (selector: string, element: string, attrs: Record<string,string>) => {
      const tag = document.querySelector(selector) || document.createElement(element);
      Object.entries(attrs).forEach(([key, value]) => tag.setAttribute(key, value));
      tag.setAttribute('data-publication-meta','');
      document.head.appendChild(tag);
    };
    const origin = document.querySelector<HTMLMetaElement>('meta[name="publisher-origin"]')?.content || location.origin;
    const url = origin + '/books/' + book.id;
    const description = book.seo_description || book.short_description || book.full_description || '';
    update('link[rel="canonical"]','link',{rel:'canonical', href:url});
    update('meta[name="description"]','meta',{name:'description',content:description});
    for (const [property, content] of Object.entries({'og:title':document.title, 'og:type':'book', 'og:url':url,
      'og:description':description, 'og:image':new URL(usableCover(book.cover_image) ? book.cover_image! : '/logo.jpg', origin).href})) {
      update('meta[property="' + property + '"]','meta',{property,content});
    }
    const schema = document.querySelector('script[data-publication-meta]') || document.createElement('script');
    schema.setAttribute('type','application/ld+json');
    schema.setAttribute('data-publication-meta','');
    schema.textContent = JSON.stringify({'@context':'https://schema.org','@type':'Book', name:book.title, url, description,
      isbn:book.isbn?.toLowerCase() === "pending" ? undefined : book.isbn || undefined, author:book.authors.map(a => ({'@type':'Person', name:a.name}))});
    document.head.appendChild(schema);
    return () => { document.querySelectorAll('[data-publication-meta]').forEach(tag => tag.remove()); };

  }, [productId, selectedBook?.id, path]);
  const [readingBook, setReadingBook] = useState<Book | null>(null);
  const [orderConfirmed, setOrderConfirmed] = useState<Order | null>(null);
  const [isSubmittingOrder, setIsSubmittingOrder] = useState(false);
  const [orderError, setOrderError] = useState('');
  useEffect(() => {
    setReadingBook(null);
    setOrderError('');
    if (!isCheckoutOpen) setOrderConfirmed(null);
  }, [path, isCheckoutOpen]);

  const opener = useRef<HTMLElement | null>(null);
  useEffect(() => {
    if (foreground || !opener.current) return;
    const target = opener.current;
    const frame = requestAnimationFrame(() => {
      if (target.isConnected) target.focus({ preventScroll: true });
      opener.current = null;
    });
    return () => cancelAnimationFrame(frame);
  }, [foreground]);

  const openOverlay = (destination: string, bookId = productId) => {
    if (destination === '/checkout' && customerUser?.role !== 'customer') {
      toast.info('Sign in to purchase', 'Your cart is saved. Sign in or register to continue to checkout.');
      onNavigate('/login?next=%2Fcheckout');
      return;
    }
    if (!foreground && document.activeElement instanceof HTMLElement) opener.current = document.activeElement;
    if (destination === path) return;
    onNavigate(destination);
    history.replaceState(
      {
        ...history.state,
        publicationParent: path,
        publicationUnderlay: background,
        publicationProduct: bookId,
      },
      '',
    );
  };
  const closeOverlay = () => {
    if (history.state?.publicationParent) history.back();
    else onNavigate(background);
  };

  // Checkout Form State
  const [checkoutForm, setCheckoutForm] = useState({
    name: '',
    email: '',
    phone: '',
    address: '',
    city: '',
    state: '',
    pincode: '',
    payment_method: 'Cash on Delivery',
  });

  useEffect(() => {
    if (!customerUser) return;
    setCheckoutForm((previous) => ({
      ...previous,
      name: previous.name || customerUser.full_name,
      email: previous.email || customerUser.email,
      phone: previous.phone || customerUser.phone || '',
      address: previous.address || customerUser.address || '',
      city: previous.city || customerUser.city || '',
      state: previous.state || customerUser.state || '',
      pincode: previous.pincode || customerUser.pincode || '',
    }));
  }, [customerUser?.id, customerUser?.email, customerUser?.full_name, customerUser?.phone, customerUser?.address, customerUser?.city, customerUser?.state, customerUser?.pincode]);

  // Save cart to localStorage
  const [initialRevision] = useState(() => {
    try {
      const key = localStorage.getItem('dotcom_cart_revision') || crypto.randomUUID();
      localStorage.setItem('dotcom_cart_revision', key);
      return key;
    } catch { return crypto.randomUUID(); }
  });
  const checkoutRevision = useRef(initialRevision);
  const updateCart = (newCart: CartItem[]) => {
    checkoutRevision.current = crypto.randomUUID();
    setCart(newCart);
    try {
      localStorage.setItem('dotcom_cart_revision', checkoutRevision.current);
      localStorage.setItem('dotcom_cart', JSON.stringify(newCart));
    } catch {
      // ignore
    }
  };

  const toggleLike = async (book: Book) => {
    if (customerUser) {
      if (pendingLikes.current.has(book.id)) return;
      pendingLikes.current.add(book.id);
      const liked = !likedBookIds.includes(book.id);
      try {
        await api.setLike(book.id, liked);
        setReaderLikes(prev => liked ? [...prev.filter(b => b.id !== book.id), book] : prev.filter(b => b.id !== book.id));
      } catch { toast.error('Could not update liked books. Please try again.'); }
      finally { pendingLikes.current.delete(book.id); }
      return;
    }
    const next = likedBookIds.includes(book.id)
      ? likedBookIds.filter((id) => id !== book.id)
      : [...likedBookIds, book.id];
    setGuestLikes(next);
    try {
      localStorage.setItem('dotcom_liked_books', JSON.stringify(next));
    } catch {
      // Keep the in-memory list available for this visit.
    }
    toast.info(next.includes(book.id) ? 'Saved to liked books' : 'Removed from liked books', book.title);
  };

  const addToCart = (book: Book, quantity = 1) => {
    if (book.availability_status === 'out_of_stock' || (book.stock_quantity ?? 0) < quantity || !Number.isSafeInteger(quantity) || quantity < 1)
      return;
    const existingIndex = cart.findIndex((item) => item.book_id === book.id);
    let updated: CartItem[];
    if (existingIndex > -1) {
      if (cart[existingIndex].quantity + quantity > (book.stock_quantity ?? 0)) return;
      updated = [...cart];
      updated[existingIndex] = {
        ...updated[existingIndex],
        quantity: Math.min(99, updated[existingIndex].quantity + quantity),
      };
    } else {
      updated = [
        ...cart,
        {
          book_id: book.id,
          title: book.title,
          price: book.effective_price,
          base_price: book.selling_price,
          stock_quantity: book.stock_quantity,
          availability_status: book.availability_status,
          quantity,
          cover_image: book.cover_image,
        },
      ];
    }
    updateCart(updated);
    toast.success('Added to Cart', `"${book.title}" added to your academic cart.`);
  };

  const updateQuantity = (bookId: number, delta: number) => {
    const selectedBook = effectiveBooks.find((b) => b.id === bookId);
    const cartLine = cart.find((item) => item.book_id === bookId);
    if (delta > 0 && (selectedBook?.availability_status === 'out_of_stock' || (cartLine?.stock_quantity ?? selectedBook?.stock_quantity ?? 0) <= (cartLine?.quantity ?? 0)))
      return;
    const updated = cart
      .map((item) => {
        if (item.book_id === bookId) {
          const newQty = Math.min(99, item.quantity + delta);
          return newQty > 0 ? { ...item, quantity: newQty } : null;
        }
        return item;
      })
      .filter(Boolean) as CartItem[];
    updateCart(updated);
  };

  const removeFromCart = (bookId: number) => {
    const updated = cart.filter((item) => item.book_id !== bookId);
    updateCart(updated);
    toast.info('Item Removed', 'The item was removed from your cart.');
  };

  const cartTotal = useMemo(() => {
    return cart.reduce((sum, item) => sum + item.price * item.quantity, 0);
  }, [cart]);

  const cartCount = useMemo(() => {
    return cart.reduce((sum, item) => sum + item.quantity, 0);
  }, [cart]);

  // Filter published books only
  const publishedBooks = useMemo(() => {
    return effectiveBooks.filter((b) => !b.is_draft);
  }, [effectiveBooks]);

  // Handle Checkout Submit
  const handlePlaceOrder = async (e: React.FormEvent) => {
    e.preventDefault();
    if (customerUser?.role !== 'customer') {
      onNavigate('/login?next=%2Fcheckout');
      return;
    }
    if (!checkoutForm.name || !checkoutForm.phone || !checkoutForm.address) {
      toast.error(
        'Required Information Missing',
        'Please fill in your name, contact phone, and delivery address.',
      );
      return;
    }

    if (cart.length === 0) {
      toast.error('Cart Empty', 'Please select at least one title before placing an order.');
      return;
    }

    if (isSubmittingOrder) return;
    setOrderError('');
    setIsSubmittingOrder(true);
    try {
      const orderPayload = {
        customer_name: checkoutForm.name || customerUser.full_name,
        customer_email: customerUser.email,
        customer_phone: checkoutForm.phone,
        shipping_address: checkoutForm.address,
        city: checkoutForm.city,
        state: checkoutForm.state,
        pincode: checkoutForm.pincode,
        items: cart.map((i) => ({
          book_id: i.book_id,
          title: i.title,
          price: i.price,
          quantity: i.quantity,
          availability_status: i.availability_status,
          cover_image: i.cover_image,
        })),
        total_amount: cartTotal,
        payment_method: checkoutForm.payment_method,
      };

      const result = await api.createOrder({ ...orderPayload, checkout_key: checkoutRevision.current });
      if (!result.id || !result.order_number) throw new Error('Order acknowledgement missing.');
      setOrderConfirmed(result);
      updateCart([]);
      toast.success('Order Placed!', `Your order #${result.order_number} has been recorded.`);
    } catch (err) {
      if (err instanceof ApiError) {
        if (err.updates) updateCart(cart.map(line => {
          const update = err.updates?.find(b => b.book_id === line.book_id);
          return update ? { ...line, ...update } : line;
        }));
        setOrderError(err.message + ' Your cart has been kept.' + (err.updates ? ' ' + err.updates.map(u => u.title + ': ₹' + u.price + ' (' + u.availability_status.replace(/_/g, ' ') + ')').join(', ') : ''));
        return;
      }
      setOrderError('Your order could not be placed. Your cart has been kept. Please try again.');
    } finally {
      setIsSubmittingOrder(false);
    }
  };

  if (path === '/register' || path === '/profile') {
    const mode = path === '/register' ? 'register' : 'profile';
    return (
      <CustomerAccountBook
        key={mode}
        mode={mode}
        user={customerUser}
        likedBooks={readerLikes} likesError={likesError} retryLikes={() => retryLikes(n => n + 1)}
        onNavigate={onNavigate}
        onRegistered={onCustomerAuthenticated}
        onProfileUpdated={onCustomerProfileUpdated}
        onLogout={onCustomerLogout}
      />
    );
  }

  if (isCheckoutRoute && !customerUser) {
    return <div role="status" className="min-h-screen grid place-items-center bg-[#FAF8F3] text-[#514b42]">Taking you to reader sign-in…</div>;
  }

  // Maintenance Mode Guard
  if (siteSettings?.maintenance_mode && !isAdminLoggedIn) {
    return (
      <div className="min-h-screen bg-[#FAF9F5] flex flex-col items-center justify-center p-6 text-center text-[#181716] font-sans selection:bg-[#EED97A]">
        <div className="w-16 h-16 rounded-sm bg-white border border-[#EAE3DE] overflow-hidden shadow-sm p-1 mb-6">
          <img src="/logo.jpg" alt="Dotcom Publications" className="w-full h-full object-cover rounded-sm" />
        </div>
        <div className="max-w-md space-y-4">
          <span className="inline-block px-3 py-1 rounded-sm bg-[#FAF2BA] text-[#181716] text-xs font-bold tracking-wide border border-[#EED97A]">
            Scheduled maintenance
          </span>
          <h1 className="font-serif font-bold text-3xl text-[#181716]">Catalogue temporarily offline</h1>
          <p className="text-xs text-[#524B42] leading-relaxed">
            Dotcom Publications is currently performing scheduled infrastructure maintenance. Our bookstore,
            catalog, and reader will return shortly.
          </p>
          <div className="pt-4 border-t border-[#EAE3DE] flex justify-center gap-3">
            <button
              onClick={() => onNavigate('/admin')}
              className="text-xs font-semibold text-[#651C32] hover:underline"
            >
              Administrator sign in
            </button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div>
      {catalogueError && <div className="tb-service" role="alert">Catalogue unavailable. <button onClick={retryCatalogue}>Retry catalogue</button></div>}
      {catalogueLoading && <div className="tb-service" role="status">Loading catalogue…</div>}
      {!catalogueError && !catalogueLoading && !books.length && <div className="tb-service" role="status">No titles have been published yet.</div>}
      <EditorialStorefront catalogueLoading={catalogueLoading}
        books={publishedBooks}
        categories={effectiveCategories}
        landingContent={landingContent}
        siteSettings={siteSettings}
        currentPath={background}
        onNavigate={onNavigate}
        active={arriving || (!foreground && !readingBook)}
        onArrived={() => setEntryProduct(null)}
        onBookDetails={(b) => { setDetail(b); openOverlay('/books/' + b.id, b.id); }}
        cartCount={cartCount}
        onCart={() => openOverlay('/cart')}
        customerUser={customerUser}
        likedBookIds={likedBookIds}
        onToggleLike={toggleLike}
      />
      {selectedBook && (
        <DetailBook
          key={selectedBook.id}
          book={selectedBook}
          active={!!productPath && !readingBook && !arriving}
          close={closeOverlay}
          add={(n) => addToCart(selectedBook, n)}
          buy={(n) => {
            addToCart(selectedBook, n);
            openOverlay('/checkout');
          }}
          cart={() => openOverlay('/cart')}
          preview={() => setReadingBook(selectedBook)}
          count={cartCount}
          liked={likedBookIds.includes(selectedBook.id)}
          onToggleLike={toggleLike}
        />
      )}
      {productPath && !arriving && !detailPending && !selectedBook && (
        <Modal isOpen onClose={closeOverlay} title="Title unavailable">
          <p>{detailError ? "Book details could not be loaded." : "This title is unavailable in the current catalogue."}</p>
          {detailError && <button onClick={() => retryDetail(n => n + 1)}>Retry details</button>}
          <button className="tb-link" onClick={() => onNavigate('/books')}>
            Browse books
          </button>
        </Modal>
      )}
      {isCartOpen && (
        <OrderClipboard
          items={cart}
          change={updateQuantity}
          remove={removeFromCart}
          close={closeOverlay}
          checkout={() => openOverlay('/checkout')}
          browse={() => onNavigate('/books')}
        />
      )}
      {readingBook && (
        <Suspense
          fallback={
            <div role="status" className="fixed inset-0 grid place-items-center bg-stone-100">
              Opening preview…
            </div>
          }
        >
          <InteractiveBookReader
            book={readingBook}
            isOpen
            onClose={() => setReadingBook(null)}
            onAddToCart={addToCart}
            onViewDetails={() => setReadingBook(null)}
          />
        </Suspense>
      )}
      {/* Checkout / Order Placement Modal */}
      {isCheckoutOpen && (
        <CheckoutSheet
          close={() => {
            if (!isSubmittingOrder) {
              closeOverlay();
              setOrderConfirmed(null);
            }
          }}
          title={orderConfirmed ? 'Order confirmed' : 'Checkout details'}
          subtitle={
            orderConfirmed
              ? 'Order total ₹' + orderConfirmed.total_amount.toLocaleString('en-IN')
              : `Order Total: ₹${cartTotal.toLocaleString()} (${cartCount} ${cartCount === 1 ? 'copy' : 'copies'} of ${cart.length} ${cart.length === 1 ? 'title' : 'titles'})`
          }
        >
          {catalogueError && !orderConfirmed && <p role="alert">Catalogue unavailable. <button onClick={retryCatalogue}>Retry catalogue</button></p>}
          {orderConfirmed ? (
            <div className="text-center py-6 space-y-4">
              <div className="w-16 h-16 rounded-full bg-emerald-100 text-emerald-700 flex items-center justify-center mx-auto border-2 border-emerald-300">
                <CheckCircle2 className="w-10 h-10" />
              </div>

              <div>
                <h3 className="font-serif font-bold text-xl text-[#181716]">Order placed</h3>
                <p className="text-xs text-[#736B5E] mt-1">Your tracking order reference is:</p>
                <div className="inline-block px-4 py-1.5 rounded-sm bg-[#FAF2BA] border border-[#EED97A] font-mono font-bold text-sm text-[#181716] mt-2 shadow-xs">
                  {orderConfirmed.order_number}
                </div>
              </div>

              <p className="text-xs text-[#736B5E] max-w-sm mx-auto">
                Contact phone for this order: <strong>{orderConfirmed.customer_phone}</strong>.
              </p>

              <Button
                variant="primary"
                onClick={() => {
                  setOrderConfirmed(null);
                  onNavigate(background);
                }}
              >
                Continue browsing
              </Button>
            </div>
          ) : cart.length === 0 ? (
            <div className="tb-empty">
              <p>Your order sheet is empty.</p>
              <button className="tb-link" onClick={() => onNavigate('/books')}>
                Browse books
              </button>
            </div>
          ) : (
            <form onSubmit={handlePlaceOrder} className="space-y-4">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                <div>
                  <label
                    htmlFor="checkout-name"
                    className="block text-[11px] font-semibold text-[#181716] mb-1"
                  >
                    Full name *
                  </label>
                  <input
                    id="checkout-name"
                    autoComplete="name"
                    type="text"
                    required
                    placeholder="e.g. Dr. Rajesh Sharma"
                    value={checkoutForm.name}
                    onChange={(e) => setCheckoutForm({ ...checkoutForm, name: e.target.value })}
                    className="w-full min-h-[44px] px-3.5 py-2.5 rounded-sm border border-[#EAE3DE] bg-[#FAF9F5] focus:bg-white text-[#181716] focus:outline-none focus:ring-2 focus:ring-[#EED97A] text-xs sm:text-sm"
                  />
                </div>

                <div>
                  <label
                    htmlFor="checkout-phone"
                    className="block text-[11px] font-semibold text-[#181716] mb-1"
                  >
                    Contact phone *
                  </label>
                  <input
                    id="checkout-phone"
                    autoComplete="tel"
                    type="tel"
                    minLength={8}
                    required
                    placeholder="+91 98765 43210"
                    value={checkoutForm.phone}
                    onChange={(e) => setCheckoutForm({ ...checkoutForm, phone: e.target.value })}
                    className="w-full min-h-[44px] px-3.5 py-2.5 rounded-sm border border-[#EAE3DE] bg-[#FAF9F5] focus:bg-white text-[#181716] focus:outline-none focus:ring-2 focus:ring-[#EED97A] text-xs sm:text-sm"
                  />
                </div>
              </div>

              <div className="text-xs">
                <label
                  htmlFor="checkout-email"
                  className="block text-[11px] font-semibold text-[#181716] mb-1"
                >
                  Email address (for order receipt) *
                </label>
                <input
                  id="checkout-email" readOnly
                  autoComplete="email"
                  type="email"
                  placeholder="name@university.edu.in"
                  value={checkoutForm.email}
                  onChange={(e) => setCheckoutForm({ ...checkoutForm, email: e.target.value })}
                  className="w-full min-h-[44px] px-3.5 py-2.5 rounded-sm border border-[#EAE3DE] bg-[#FAF9F5] focus:bg-white text-[#181716] focus:outline-none focus:ring-2 focus:ring-[#EED97A] text-xs sm:text-sm"
                />
              </div>

              <div className="text-xs">
                <label
                  htmlFor="checkout-address"
                  className="block text-[11px] font-semibold text-[#181716] mb-1"
                >
                  Delivery address *
                </label>
                <textarea
                  minLength={5} id="checkout-address"
                  autoComplete="street-address"
                  rows={2}
                  required
                  placeholder="Department / Campus Address, Institutional Area..."
                  value={checkoutForm.address}
                  onChange={(e) => setCheckoutForm({ ...checkoutForm, address: e.target.value })}
                  className="w-full min-h-[44px] px-3.5 py-2.5 rounded-sm border border-[#EAE3DE] bg-[#FAF9F5] focus:bg-white text-[#181716] focus:outline-none focus:ring-2 focus:ring-[#EED97A] text-xs sm:text-sm"
                />
              </div>

              <div className="grid grid-cols-3 gap-2 text-xs">
                <div>
                  <label
                    htmlFor="checkout-city"
                    className="block text-[10px] font-semibold text-[#181716] mb-1"
                  >
                    City
                  </label>
                  <input
                    id="checkout-city" required
                    autoComplete="address-level2"
                    type="text"
                    placeholder="New Delhi"
                    value={checkoutForm.city}
                    onChange={(e) => setCheckoutForm({ ...checkoutForm, city: e.target.value })}
                    className="w-full min-h-[42px] px-2.5 py-2 rounded-sm border border-[#EAE3DE] bg-[#FAF9F5] text-[#181716] text-xs"
                  />
                </div>
                <div>
                  <label
                    htmlFor="checkout-state"
                    className="block text-[10px] font-semibold text-[#181716] mb-1"
                  >
                    State
                  </label>
                  <input
                    id="checkout-state" required
                    autoComplete="address-level1"
                    type="text"
                    placeholder="Delhi"
                    value={checkoutForm.state}
                    onChange={(e) => setCheckoutForm({ ...checkoutForm, state: e.target.value })}
                    className="w-full min-h-[42px] px-2.5 py-2 rounded-sm border border-[#EAE3DE] bg-[#FAF9F5] text-[#181716] text-xs"
                  />
                </div>
                <div>
                  <label
                    htmlFor="checkout-pincode"
                    className="block text-[10px] font-semibold text-[#181716] mb-1"
                  >
                    PIN Code
                  </label>
                  <input
                    id="checkout-pincode" required pattern="[1-9][0-9]{5}" maxLength={6}
                    autoComplete="postal-code"
                    type="text"
                    placeholder="110001"
                    value={checkoutForm.pincode}
                    onChange={(e) => setCheckoutForm({ ...checkoutForm, pincode: e.target.value })}
                    className="w-full min-h-[42px] px-2.5 py-2 rounded-sm border border-[#EAE3DE] bg-[#FAF9F5] text-[#181716] text-xs"
                  />
                </div>
              </div>

              {/* Payment Method */}
              <div className="text-xs pt-1">
                <label className="block text-[11px] font-semibold text-[#181716] mb-1">Payment method</label>
                <div className="grid grid-cols-2 gap-2">
                  <label className="flex items-center gap-2 p-2.5 min-h-[44px] rounded-sm border border-[#EAE3DE] bg-[#FAF9F5] cursor-pointer hover:border-[#EED97A]">
                    <input
                      type="radio"
                      name="payment_method"
                      value="Cash on Delivery"
                      checked={checkoutForm.payment_method === 'Cash on Delivery'}
                      onChange={(e) => setCheckoutForm({ ...checkoutForm, payment_method: e.target.value })}
                      className="text-[#EED97A] focus:ring-[#EED97A]"
                    />
                    <span className="font-semibold text-xs">Cash on delivery</span>
                  </label>
                  <label className="flex items-center gap-2 p-2.5 min-h-[44px] rounded-sm border border-[#EAE3DE] bg-[#FAF9F5] cursor-pointer hover:border-[#EED97A]">
                    <input
                      type="radio"
                      name="payment_method"
                      value="UPI on Delivery"
                      checked={checkoutForm.payment_method === 'UPI on Delivery'}
                      onChange={(e) => setCheckoutForm({ ...checkoutForm, payment_method: e.target.value })}
                      className="text-[#EED97A] focus:ring-[#EED97A]"
                    />
                    <span className="font-semibold text-xs">UPI on delivery</span>
                  </label>
                </div>
              </div>

              {orderError && (
                <p role="alert" className="tb-order-error">
                  {orderError}
                </p>
              )}
              {/* Submit Button */}
              <div className="pt-2">
                <Button
                  type="submit"
                  variant="primary"
                  size="lg"
                  disabled={isSubmittingOrder || catalogueError || catalogueLoading}
                  className="w-full min-h-[48px] flex items-center justify-center gap-2 font-bold"
                >
                  <CheckCircle2 className="w-4 h-4 text-[#181716]" />
                  <span>
                    {isSubmittingOrder
                      ? 'Confirming order...'
                      : `Confirm order (₹${cartTotal.toLocaleString()})`}
                  </span>
                </Button>
              </div>
            </form>
          )}
        </CheckoutSheet>
      )}
    </div>
  );
};
