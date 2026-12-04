import React, { useState, useEffect } from 'react';
import { Layout } from './components/layout/Layout';
import { DashboardPage } from './pages/DashboardPage';
import { BooksPage } from './pages/BooksPage';
import { AuthorsPage } from './pages/AuthorsPage';
import { CategoriesPage } from './pages/CategoriesPage';
import { PublishersPage } from './pages/PublishersPage';
import { MediaLibraryPage } from './pages/MediaLibraryPage';
import { LandingPageManager } from './pages/LandingPageManager';
import { SettingsPage } from './pages/SettingsPage';
import { DesignPage } from './pages/DesignPage';
import { themeVariables } from './themes';
import './customer-theme.css';
import { OrdersPage } from './pages/OrdersPage';
import { UsersPage } from './pages/UsersPage';

import { BookFormModal } from './components/books/BookFormModal';
import { BookPreviewModal } from './components/books/BookPreviewModal';
import { AuthorFormModal } from './components/authors/AuthorFormModal';
import { CategoryFormModal } from './components/categories/CategoryFormModal';
import { PortalLoginPage } from './components/auth/PortalLoginPage';

import { NavigationTab, DashboardStats, Book, Author, Category, Publisher, LandingPageContent, SiteSettings, User } from './types';
import { api } from './services/api';
import { ToastProvider, useToast } from './context/ToastContext';

const CustomerStorefront = React.lazy(() =>
  import('./components/customer/CustomerStorefront').then(module => ({ default: module.CustomerStorefront }))
);

const VALID_ADMIN_TABS: NavigationTab[] = [
  'dashboard',
  'orders',
  'books',
  'authors',
  'categories',
  'publishers',
  'media',
  'landing',
  'users',
  'settings',
  'design',
];

// Helper to normalize current browser URL path
function getNormalizedPath(): string {
  if (typeof window === 'undefined') return '/';
  const p = window.location.pathname.toLowerCase().replace(/\/+$/, '');
  return p || '/';
}

function getCustomerReturnPath(fallback = '/profile'): string {
  const requested = new URLSearchParams(window.location.search).get('next') || fallback;
  return ['/checkout', '/profile', '/books', '/cart', '/'].includes(requested) ? requested : fallback;
}

export function DotcomPlatform() {
  const toast = useToast();

  // 1. Browser URL Routing: '/', '/books', '/cart', '/checkout', '/admin', '/admin/dashboard', etc.
  const [currentPath, setCurrentPath] = useState<string>(getNormalizedPath);

  // 2. Current Authenticated Admin User
  const [currentUser, setCurrentUser] = useState<User | null>(null);
  const [authChecking, setAuthChecking] = useState<boolean>(true);

  // Navigation listener for browser back/forward buttons
  useEffect(() => {
    const handlePopState = () => {
      setCurrentPath(getNormalizedPath());
    };
    window.addEventListener('popstate', handlePopState);
    return () => window.removeEventListener('popstate', handlePopState);
  }, []);

  const navigate = (path: string) => {
    const requested = new URL(path, window.location.origin);
    if (requested.origin !== window.location.origin) return;
    const cleanPath = requested.pathname.toLowerCase().replace(/\/+$/, '') || '/';
    const destination = `${cleanPath}${requested.search}${requested.hash}`;
    if (`${window.location.pathname}${window.location.search}${window.location.hash}` !== destination) {
      window.history.pushState({}, '', destination);
    }
    setCurrentPath(cleanPath);
    window.requestAnimationFrame(() => {
      if (requested.hash) {
        document.getElementById(decodeURIComponent(requested.hash.slice(1)))?.scrollIntoView({ behavior: 'smooth' });
      } else {
        window.scrollTo({ top: 0, behavior: 'smooth' });
      }
    });
  };

  // Verify authentication token on mount
  useEffect(() => {
    const checkAuth = async () => {
      const token = api.getAuthToken();
      if (!token) {
        setCurrentUser(null);
        setAuthChecking(false);
        return;
      }
      try {
        const user = await api.getProfile();
        setCurrentUser(user);
      } catch (err) {
        // Token invalid or expired
        api.clearAuthToken();
        setCurrentUser(null);
      } finally {
        setAuthChecking(false);
      }
    };
    checkAuth();
  }, []);

  const [currentTab, setCurrentTab] = useState<NavigationTab>('dashboard');

  // Shared Core Data
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [authors, setAuthors] = useState<Author[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [publishers, setPublishers] = useState<Publisher[]>([]);
  const [booksList, setBooksList] = useState<Book[]>([]);
  const [landingContent, setLandingContent] = useState<LandingPageContent | null>(null);
  const [siteSettings, setSiteSettings] = useState<SiteSettings | null>(null);
  const [ordersCount, setOrdersCount] = useState<number>(0);
  const [usersCount, setUsersCount] = useState<number>(0);
  const [loading, setLoading] = useState(true);

  // Global Quick Action Modals
  const [isAddBookOpen, setIsAddBookOpen] = useState(false);
  const [isAddAuthorOpen, setIsAddAuthorOpen] = useState(false);
  const [isAddCategoryOpen, setIsAddCategoryOpen] = useState(false);
  const [previewBook, setPreviewBook] = useState<Book | null>(null);

  // Global search
  const [globalSearch, setGlobalSearch] = useState('');

  // Determine if path belongs to the Admin Portal namespace
  const isAdminPath =
    currentPath === '/admin' ||
    currentPath.startsWith('/admin/') ||
    currentPath === '/super-admin' ||
    currentPath.startsWith('/super-admin/');
  const isAdminUser = currentUser?.role === 'admin' || currentUser?.role === 'super-admin';
  const customerUser = currentUser?.role === 'customer' ? currentUser : null;

  useEffect(() => {
    document.documentElement.dataset.customerTheme = isAdminPath ? 'off' : 'on';
    for (const [key, value] of Object.entries(themeVariables(siteSettings?.customer_theme))) {
      document.documentElement.style.setProperty(key, value);
    }
  }, [isAdminPath, siteSettings?.customer_theme]);

  useEffect(() => {
    if (isAdminPath) return;
    const refreshTheme = () => { if (!document.hidden) api.getSettings().then(setSiteSettings).catch(() => {}); };
    window.addEventListener('focus', refreshTheme);
    const timer = window.setInterval(refreshTheme, 60000);
    return () => { window.removeEventListener('focus', refreshTheme); window.clearInterval(timer); };
  }, [isAdminPath]);

  const [catalogueError, setCatalogueError] = useState(false);
  const generation = React.useRef(0);
  const loadAllData = async () => {
    const request = ++generation.current;
    setLoading(true);
    setCatalogueError(false);
    const shouldLoadAdminData = isAdminPath && isAdminUser;
    try {
      const [
        statsData,
        authorsData,
        categoriesData,
        publishersData,
        booksData,
        landingData,
        settingsData,
        usersData,
      ] = await Promise.all([
        shouldLoadAdminData ? api.getDashboardStats().catch(() => null) : Promise.resolve(null),
        shouldLoadAdminData ? api.getAuthors().catch(() => []) : [],
        api.getCategories(false).catch(() => []),
        shouldLoadAdminData ? api.getPublishers().catch(() => []) : [],
        (shouldLoadAdminData ? api.getBooks({limit: 100}) : api.getShowcase()).catch(() => null),
        api.getLandingPage().catch(() => null),
        api.getSettings().catch(() => null),
        shouldLoadAdminData ? api.getUsers().catch(() => []) : Promise.resolve([]),
      ]);

      if (request !== generation.current) return;
      setCatalogueError(!booksData);
      setStats(statsData);
      setAuthors(authorsData || []);
      setCategories(categoriesData || []);
      setPublishers(publishersData || []);
      setBooksList(booksData?.items || []);
      if (landingData) setLandingContent(landingData);
      if (settingsData) setSiteSettings(settingsData);
      if (statsData) setOrdersCount(statsData.total_orders);
      if (usersData) setUsersCount(Array.isArray(usersData) ? usersData.length : 0);
    } catch (err: any) {
      console.warn('Backend data load note:', err);
    } finally {
      if (request === generation.current) setLoading(false);
    }
  };

  useEffect(() => {
    if (!authChecking) loadAllData();
    return () => { generation.current++; };
  }, [authChecking, isAdminPath, isAdminUser]);

  // When authenticated, auto-redirect /admin or /super-admin to /admin/dashboard
  useEffect(() => {
    if (isAdminUser && (currentPath === '/admin' || currentPath === '/super-admin')) {
      navigate('/admin/dashboard');
    }
  }, [isAdminUser, currentPath]);

  useEffect(() => {
    if (!authChecking && isAdminPath && !isAdminUser) {
      if (customerUser) {
        toast.error('Administrator access required', 'Reader accounts cannot open the publishing workspace.');
        navigate('/');
      } else {
        navigate('/login');
      }
    }
    if (isAdminUser && currentPath === '/login') navigate('/admin/dashboard');
    if (customerUser && currentPath === '/login') navigate(getCustomerReturnPath('/profile'));
    if (!authChecking && currentPath === '/profile' && !customerUser) {
      navigate('/login?next=%2Fprofile');
    }
    if (!authChecking && currentPath === '/checkout' && !customerUser) {
      navigate('/login?next=%2Fcheckout');
    }
  }, [authChecking, currentPath, customerUser, isAdminPath, isAdminUser]);

  // Extract active tab from URL (/admin/:tab)
  const pathSegments = currentPath.split('/').filter(Boolean);
  let activeTab: NavigationTab = 'dashboard';
  if (pathSegments.length > 1) {
    const sub = pathSegments[1] as NavigationTab;
    if (VALID_ADMIN_TABS.includes(sub)) {
      activeTab = sub;
    }
  }

  const handleTabChange = (tab: NavigationTab) => {
    navigate('/admin/' + tab);
  };

  const handleGlobalSearch = (query: string) => {
    setGlobalSearch(query);
    if (query && activeTab !== 'books') {
      navigate('/admin/books');
    }
  };

  // The shared sign-in page sends each account to its permitted area.
  const handleLoginSuccess = (user: User) => {
    if (user.role === 'admin' || user.role === 'super-admin') {
      setCurrentUser(user);
      toast.success('Signed in', 'Welcome back to the publishing workspace.');
      navigate('/admin/dashboard');
      return;
    }
    if (user.role === 'customer') {
      setCurrentUser(user);
      toast.success('Signed in', `Welcome back, ${user.full_name}.`);
      navigate(getCustomerReturnPath('/profile'));
      return;
    }
    {
      api.clearAuthToken();
      toast.error('Account access unavailable', 'This account does not have a supported role.');
    }
  };

  const handleCustomerRegistered = (user: User) => {
    setCurrentUser(user);
    toast.success('Reader account created', 'Your saved books and purchase history are ready.');
  };

  const handleCustomerProfileUpdated = (user: User) => setCurrentUser(user);

  const handleCustomerLogout = async () => {
    await api.logout();
    setCurrentUser(null);
    toast.info('Signed out', 'Your reader account has been signed out.');
    navigate('/');
  };

  // Logout handler
  const handleLogout = async () => {
    try {
      await api.logout();
    } catch {
      // Continue client cleanup
    }
    api.clearAuthToken();
    setCurrentUser(null);
    toast.info('Signed Out', 'Administrator session ended.');
    navigate('/admin');
  };

  // ==========================================
  // ROUTE: Admin Portal (/admin or /admin/*)
  // ==========================================
  if (isAdminPath) {
    if (authChecking) {
      return (
        <div className="min-h-screen bg-[#FAF8F3] flex items-center justify-center">
          <div className="text-center space-y-3">
            <div className="w-10 h-10 border-3 border-[#651C32] border-t-transparent rounded-full animate-spin mx-auto" />
            <p className="text-xs text-[#82777A] font-medium">Verifying administrator credentials...</p>
          </div>
        </div>
      );
    }

    if (!isAdminUser) {
      return <div role="status" className="min-h-screen grid place-items-center bg-[#FAF8F3] text-[#514b42]">Taking you to shared sign-in…</div>;
    }

    return (
      <Layout
        currentUser={currentUser}
        currentTab={activeTab}
        onTabChange={handleTabChange}
        counts={{
          books: stats?.total_books ?? booksList.length,
          authors: stats?.total_authors ?? authors.length,
          categories: stats?.total_categories ?? categories.length,
          publishers: stats?.total_publishers ?? publishers.length,
          orders: ordersCount,
          users: usersCount,
        }}
        searchQuery={globalSearch}
        onSearchChange={handleGlobalSearch}
        onLogoutClick={handleLogout}
        onSwitchToCustomer={() => navigate('/')}
      >
        {activeTab === 'dashboard' && (
          <DashboardPage onRetry={loadAllData}
            stats={stats}
            loading={loading}
            onNavigate={handleTabChange}
            onAddBook={() => setIsAddBookOpen(true)}
            onAddAuthor={() => setIsAddAuthorOpen(true)}
            onAddCategory={() => setIsAddCategoryOpen(true)}
            onViewBook={(book) => setPreviewBook(book)}
          />
        )}

        {activeTab === 'orders' && <OrdersPage />}

        {activeTab === 'books' && (
          <BooksPage search={globalSearch} setSearch={setGlobalSearch}
            authors={authors}
            categories={categories}
            publishers={publishers}
            onRefreshStats={loadAllData}
            onRefreshAuthors={loadAllData}
            onRefreshCategories={loadAllData}
            onRefreshPublishers={loadAllData}
          />
        )}

        {activeTab === 'authors' && (
          <AuthorsPage
            onRefreshStats={loadAllData}
            onViewBook={(book) => setPreviewBook(book)}
          />
        )}

        {activeTab === 'categories' && (
          <CategoriesPage onRefreshStats={loadAllData} />
        )}

        {activeTab === 'publishers' && (
          <PublishersPage onRefreshStats={loadAllData} />
        )}

        {activeTab === 'media' && <MediaLibraryPage />}

        {activeTab === 'landing' && (
          <LandingPageManager books={booksList} categories={categories} />
        )}

        {activeTab === 'users' && (
          <UsersPage
            currentUser={currentUser}
            onRefreshCounts={loadAllData}
          />
        )}

        {activeTab === 'settings' && <SettingsPage />}
        {activeTab === 'design' && <DesignPage settings={siteSettings} onSaved={setSiteSettings} />}

        {/* Global Quick Modals */}
        <BookFormModal
          isOpen={isAddBookOpen}
          onClose={() => setIsAddBookOpen(false)}
          onSuccess={() => {
            loadAllData();
            setIsAddBookOpen(false);
          }}
          authors={authors}
          categories={categories}
          publishers={publishers}
          onRefreshAuthors={loadAllData}
          onRefreshCategories={loadAllData}
          onRefreshPublishers={loadAllData}
        />

        <AuthorFormModal
          isOpen={isAddAuthorOpen}
          onClose={() => setIsAddAuthorOpen(false)}
          onSuccess={() => {
            loadAllData();
            setIsAddAuthorOpen(false);
          }}
        />

        <CategoryFormModal
          isOpen={isAddCategoryOpen}
          onClose={() => setIsAddCategoryOpen(false)}
          onSuccess={() => {
            loadAllData();
            setIsAddCategoryOpen(false);
          }}
          parentCategories={categories}
        />

        <BookPreviewModal
          book={previewBook}
          isOpen={!!previewBook}
          onClose={() => setPreviewBook(null)}
        />
      </Layout>
    );
  }

  if (currentPath === '/login') {
    if (authChecking || currentUser) {
      return <div role="status" className="min-h-screen grid place-items-center bg-[#FAF8F3] text-[#514b42]">Opening your account…</div>;
    }
    return <PortalLoginPage onSuccess={handleLoginSuccess} onNavigate={navigate} />;
  }

  if (currentPath === '/profile' && !customerUser) {
    return authChecking ? (
      <div role="status" className="min-h-screen grid place-items-center bg-[#FAF8F3]">Checking your reader account…</div>
    ) : (
      <div role="status" className="min-h-screen grid place-items-center bg-[#FAF8F3] text-[#514b42]">Taking you to sign-in…</div>
    );
  }

  // ==========================================
  // ROUTE: Customer Storefront (Default at '/')
  // ==========================================
  return (
    <React.Suspense fallback={<div role="status" className="p-6">Opening bookstore…</div>}>
      <CustomerStorefront key={customerUser?.id ?? "guest"} catalogueLoading={loading} catalogueError={catalogueError} retryCatalogue={loadAllData}
        books={booksList}
        categories={categories}
        landingContent={landingContent}
        siteSettings={siteSettings}
        onNavigate={navigate}
        isAdminLoggedIn={isAdminUser}
        currentPath={currentPath}
        customerUser={customerUser}
        onCustomerAuthenticated={handleCustomerRegistered}
        onCustomerProfileUpdated={handleCustomerProfileUpdated}
        onCustomerLogout={handleCustomerLogout}
      />
    </React.Suspense>
  );
}

export default function App() {
  return (
    <ToastProvider>
      <DotcomPlatform />
    </ToastProvider>
  );
}
