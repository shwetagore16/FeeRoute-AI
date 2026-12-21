import { lazy, Suspense, useState } from 'react'
import {
  HashRouter,
  Routes,
  Route,
  Link,
  useLocation,
  useNavigate,
  useSearchParams,
} from 'react-router-dom'
import {
  QueryClient,
  QueryClientProvider,
  useQueryClient,
} from '@tanstack/react-query'
import { motion } from 'framer-motion'
import {
  ArrowRight,
  Globe2,
  FileSearch,
  ShieldCheck,
  Scale,
  LogOut,
  Menu,
  X,
  FolderOpen,
} from 'lucide-react'
import App from './App'
import { RouteArt } from './RouteArt'
import { Auth } from './work/Auth'
import { CaseView } from './work/CaseView'
import {
  Dashboard,
  Forex,
  Notifications,
  Admin,
  Settings,
  Payments,
  Reports,
} from './work/Pages'
import { useAction, useData, api, Card, Status } from './work/shared'
import type { User } from './work/types'
import './work/platform.css'
const Private = lazy(() => import('./work/Private'))
const client = new QueryClient({
  defaultOptions: {
    queries: { retry: false, refetchOnWindowFocus: 'always', staleTime: 5000 },
  },
})
function Landing() {
  return (
    <motion.div
      initial={{ opacity: 0.7 }}
      animate={{ opacity: 1 }}
      transition={{ duration: 0.25 }}
    >
      <div className="hero landing-hero">
        <div className="hero-copy">
          <div className="hero-label">
            <span />
            INTERNATIONAL TUITION PAYMENTS
          </div>
          <h1>
            The right amount.
            <br />
            The right university.
            <br />
            <em>On time.</em>
          </h1>
          <p>
            Read the fee letter, compare what reaches the university, and review
            the decision with your family.
          </p>
          <div className="hero-actions">
            <Link className="primary" to="/register">
              Create an account
              <ArrowRight size={16} />
            </Link>
            <Link className="guest-link" to="/guest">
              Try the £5,000 guest case →
            </Link>
          </div>
        </div>
        <RouteArt />
      </div>
      <div className="landing-panels">
        {[
          [
            FileSearch,
            'Read your letter',
            'Review extracted amounts and deadlines alongside the original lines.',
          ],
          [
            Scale,
            'Compare bank offers',
            'Check net credit, arrival, charges and total rupee debit.',
          ],
          [
            ShieldCheck,
            'Review together',
            'Share the decision privately and keep a revision-specific family approval.',
          ],
        ].map(([Icon, title, copy]) => {
          const Glyph = Icon as typeof FileSearch
          return (
            <section className="panel work-card" key={String(title)}>
              <span className="tile-icon">
                <Glyph size={18} />
              </span>
              <h2>{String(title)}</h2>
              <p>{String(copy)}</p>
            </section>
          )
        })}
      </div>
    </motion.div>
  )
}
function Accept() {
  const [params] = useSearchParams(),
    a = useAction(),
    nav = useNavigate()
  return (
    <Card title="Accept family invitation">
      <p>
        This grants your signed-in parent account access to the shared fee
        summary.
      </p>
      <button
        className="primary"
        onClick={() =>
          void a.run(
            () =>
              api<{ id: string }>('/shares/accept', 'POST', {
                token: params.get('token'),
              }),
            (r) => nav('/case/' + r.id + '/family'),
          )
        }
      >
        Accept invitation
      </button>
      {a.feedback}
    </Card>
  )
}
function Shell() {
  const loc = useLocation(),
    nav = useNavigate(),
    cache = useQueryClient(),
    [menu, setMenu] = useState(false)
  const guest = loc.pathname === '/guest',
    publicPage = [
      '/',
      '/register',
      '/login',
      '/forgot',
        '/resend',
      '/verify',
      '/reset',
      '/guest',
    ].includes(loc.pathname)
  const me = useData<User>('/me', !publicPage),
    user = me.data
  if (guest)
    return (
      <>
        <App />
        <div className="guest-back shell">
          <Link to="/">← FeeRoute AI home</Link>
        </div>
      </>
    )
  const navItems = [
    ['/dashboard', 'Cases'],
    ['/forex', 'Exchange rates'],
    ['/private', 'Private comparison'],
    ['/payments', 'Payments'],
    ['/reports', 'Reports'],
    ['/notifications', 'Notifications'],
    ['/profile', 'Profile'],
    ...(user?.role === 'admin' ? [['/admin', 'Admin']] : []),
  ]
  return (
    <div className="platform">
      <header className="topbar">
        <div className="shell header-row">
          <Link className="brand" to="/">
            <img src="/route.svg" alt="" />
            FeeRoute <small>AI</small>
          </Link>
          <span className="header-route">
            <Globe2 size={15} />
            International education
          </span>
          <div className="header-tools">
            {!publicPage && user ? (
              <>
                <Link to="/profile">{user.name}</Link>
                <button
                  className="quiet"
                  aria-label="Sign out"
                  onClick={async () => {
                    await api('/auth/logout', 'POST')
                    cache.clear()
                    nav('/')
                  }}
                >
                  <LogOut size={16} />
                </button>
                <button
                  aria-label="Open navigation"
                  className="mobile-menu"
                  onClick={() => setMenu(!menu)}
                >
                  {menu ? <X /> : <Menu />}
                </button>
              </>
            ) : (
              <>
                <Link to="/guest">Guest sample</Link>
                <Link to="/login" className="outline">
                  Sign in
                </Link>
              </>
            )}
          </div>
        </div>
      </header>
      <main className="shell platform-main">
        {!publicPage && user && (
          <nav
            className={'app-nav ' + (menu ? 'opened' : '')}
            aria-label="Workspace pages"
          >
            {navItems.map(([to, label]) => (
              <Link
                key={to}
                to={to}
                onClick={() => setMenu(false)}
                className={loc.pathname === to ? 'active' : ''}
              >
                {label}
              </Link>
            ))}
          </nav>
        )}
        {publicPage ? (
          <Routes>
            <Route path="/" element={<Landing />} />
              {['login', 'register', 'forgot', 'resend', 'verify', 'reset'].map((p) => (
              <Route key={p} path={'/' + p} element={<Auth />} />
            ))}
          </Routes>
        ) : me.isLoading ? (
          <Status loading error={null} />
        ) : !user ? (
          <Auth forced />
        ) : (
          <Suspense fallback={<Status loading error={null} />}>
            <Routes>
              <Route path="/dashboard" element={<Dashboard user={user} />} />
              <Route
                path="/case/:id/:section"
                element={
                  <CaseView key={loc.pathname.split('/')[2]} user={user} />
                }
              />
              <Route path="/forex" element={<Forex />} />
              <Route path="/private" element={<Private user={user} />} />
              <Route path="/payments" element={<Payments />} />
              <Route path="/reports" element={<Reports />} />
              <Route path="/notifications" element={<Notifications />} />
              <Route path="/profile" element={<Settings user={user} />} />
              <Route
                path="/security"
                element={<Settings user={user} security />}
              />
              <Route
                path="/admin"
                element={
                  user.role === 'admin' ? (
                    <Admin />
                  ) : (
                    <Card title="Administrator access required">
                      <Link to="/dashboard">Return to cases</Link>
                    </Card>
                  )
                }
              />
              <Route path="/accept" element={<Accept />} />
              <Route
                path="*"
                element={
                  <Card title="Page unavailable">
                    <Link to="/dashboard">
                      <FolderOpen size={16} />
                      Open your workspace
                    </Link>
                  </Card>
                }
              />
            </Routes>
          </Suspense>
        )}
      </main>
      <footer className="shell">
        <div>
          <ShieldCheck size={15} />
          FeeRoute AI · Education payment assistance · Live transfers disabled
        </div>
        <span>Cross-Border and International · Mumbai</span>
      </footer>
    </div>
  )
}
export default function Platform() {
  return (
    <QueryClientProvider client={client}>
      <HashRouter>
        <Shell />
      </HashRouter>
    </QueryClientProvider>
  )
}
