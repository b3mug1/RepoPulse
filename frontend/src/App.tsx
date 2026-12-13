import { Link, Routes, Route, useLocation } from 'react-router-dom';
import { lazy, Suspense, useEffect, useState } from 'react';
import anime from 'animejs';
import { ArrowUpRight, Github, LogOut } from 'lucide-react';
import HomePage from './pages/HomePage';

const AnalysisPage = lazy(() => import('./pages/AnalysisPage'));
const HistoryPage = lazy(() => import('./pages/HistoryPage'));
const ComparePage = lazy(() => import('./pages/ComparePage'));
const WatchlistPage = lazy(() => import('./pages/WatchlistPage'));
const AuthCallbackPage = lazy(() => import('./pages/AuthCallbackPage'));
import BrandMark from './components/BrandMark';
import { useLocale } from './i18n';
import {
  AuthUser,
  getCurrentUser,
  getStoredAuthToken,
  getStoredAuthUser,
  setStoredAuthToken,
  setStoredAuthUser,
  startGitHubLogin,
} from './api/client';

export default function App() {
  const location = useLocation();
  const [serviceStatus, setServiceStatus] = useState<'checking' | 'ok' | 'degraded'>('checking');
  const [user, setUser] = useState<AuthUser | null>(() =>
    getStoredAuthToken() ? getStoredAuthUser() : null
  );
  const { locale, toggleLocale, t } = useLocale();

  useEffect(() => {
    const loadUser = () => {
      if (!getStoredAuthToken()) {
        setUser(null);
        return;
      }
      const cached = getStoredAuthUser();
      if (cached) {
        setUser(cached);
      }
      getCurrentUser()
        .then((freshUser) => {
          setStoredAuthUser(freshUser);
          setUser(freshUser);
        })
        .catch((err) => {
          // Only clear the session when the backend explicitly rejects the token (401).
          // Keep the token & cached user on transient 502/503/network errors.
          if (err?.response?.status === 401) {
            setStoredAuthToken(null);
            setUser(null);
          }
        });
    };
    loadUser();
    window.addEventListener('repopulse-auth-changed', loadUser);
    return () => window.removeEventListener('repopulse-auth-changed', loadUser);
  }, []);

  const handleGitHubSignIn = async () => {
    try {
      const { authorize_url } = await startGitHubLogin();
      window.location.href = authorize_url;
    } catch {
      // OAuth not configured on backend
    }
  };

  useEffect(() => {
    const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (reduceMotion) return;
    anime({
      targets: '.page-shell',
      opacity: [0, 1],
      translateY: [10, 0],
      duration: 500,
      easing: 'easeOutCubic',
    });
  }, [location.pathname]);

  useEffect(() => {
    const base = (import.meta.env.VITE_API_URL || '/api/v1').replace(/\/$/, '');
    fetch(`${base}/health`)
      .then(async (response) => {
        const data = await response.json();
        setServiceStatus(response.ok && data.status === 'ok' ? 'ok' : 'degraded');
      })
      .catch(() => setServiceStatus('degraded'));
  }, []);

  return (
    <div className="app-shell min-h-screen">
      <a href="#main-content" className="skip-link">{t.skipToContent}</a>
      <div className="ambient ambient-one" />
      <div className="ambient ambient-two" />
      <header className="topbar">
        <div className="topbar-inner">
          <Link to="/" className="brand-lockup" aria-label={t.homeAriaLabel}>
            <BrandMark />
            <span className="brand-name">repo<span>pulse</span></span>
          </Link>
          <nav className="topbar-nav" aria-label={t.mainNavLabel}>
            <Link to="/history" className={`nav-link ${location.pathname === '/history' ? 'active' : ''}`}>{t.history}</Link>
            <Link to="/compare" className={`nav-link ${location.pathname === '/compare' ? 'active' : ''}`}>{t.compare}</Link>
            <Link to="/watchlist" className={`nav-link ${location.pathname === '/watchlist' ? 'active' : ''}`}>{t.watchlist}</Link>
            <a href="https://github.com/b3mug1/RepoPulse" target="_blank" rel="noreferrer" className="nav-link">
              <Github size={14} /> <span>{t.openSource}</span> <ArrowUpRight size={12} />
            </a>
          </nav>
          <div className="topbar-actions">
            <span className={`status-pill ${serviceStatus}`} role="status" aria-live="polite" title={serviceStatus === 'ok' ? t.systemsOk : serviceStatus === 'degraded' ? t.systemsDegraded : t.systemsChecking}>
              <i /> <span className="status-label">{serviceStatus === 'ok' ? t.systemsOk : serviceStatus === 'degraded' ? t.systemsDegraded : t.systemsChecking}</span>
            </span>
            <span className="nav-divider" />
            <button type="button" onClick={toggleLocale} className="nav-chip" aria-label={t.switchLanguage}>
              {locale.toUpperCase()}
            </button>
            {user ? (
              <div className="user-pill">
                {user.avatar_url && (
                  <img src={user.avatar_url} alt={user.username} className="user-avatar" />
                )}
                <span className="user-handle">@{user.username}</span>
                <button
                  type="button"
                  onClick={() => setStoredAuthToken(null)}
                  className="user-logout"
                  aria-label={t.signOut}
                  title={t.signOut}
                >
                  <LogOut size={13} />
                </button>
              </div>
            ) : (
              <button type="button" onClick={handleGitHubSignIn} className="auth-btn" aria-label={t.signInGitHub}>
                <Github size={14} /> <span>{t.signInGitHub}</span>
              </button>
            )}
          </div>
        </div>
      </header>
      <main id="main-content" className="page-shell">
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/history" element={<Suspense fallback={<div className="analysis-page loading-copy">{t.loadingHistory}</div>}><HistoryPage /></Suspense>} />
          <Route path="/compare" element={<Suspense fallback={<div className="analysis-page loading-copy">{t.loadingComparison}</div>}><ComparePage /></Suspense>} />
          <Route path="/watchlist" element={<Suspense fallback={<div className="analysis-page loading-copy">{t.loadingWatchlist}</div>}><WatchlistPage /></Suspense>} />
          <Route path="/auth/callback" element={<Suspense fallback={<div className="analysis-page loading-copy">{t.signingIn}</div>}><AuthCallbackPage /></Suspense>} />
          <Route path="/analysis/:id" element={<Suspense fallback={<div className="analysis-page loading-copy">{t.openingReport}</div>}><AnalysisPage /></Suspense>} />
          <Route path="/shared/:token" element={<Suspense fallback={<div className="analysis-page loading-copy">{t.openingSharedReport}</div>}><AnalysisPage /></Suspense>} />
        </Routes>
      </main>
      <footer className="site-footer"><span>RepoPulse</span><span>{t.footerTagline}</span><span>{t.footerTeam} <b>✳</b></span></footer>
    </div>
  );
}
