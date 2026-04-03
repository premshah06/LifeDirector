import { Routes, Route, NavLink, useLocation } from 'react-router-dom';
import { Suspense, lazy } from 'react';
import { AnimatePresence } from 'framer-motion';
import { WanderingCharacter } from '@/components/WanderingCharacter';

const Home      = lazy(() => import('./pages/Home'));
const Journal   = lazy(() => import('./pages/Journal'));
const Narrative = lazy(() => import('./pages/Narrative'));
const Timeline  = lazy(() => import('./pages/Timeline'));
const Settings  = lazy(() => import('./pages/Settings'));

function PageSkeleton() {
  return (
    <div className="flex items-center justify-center min-h-[60vh]">
      <div className="space-y-3 text-center">
        <div className="w-8 h-8 border-2 border-amber-film/30 border-t-amber-film rounded-full animate-spin mx-auto" />
        <p className="text-amber-film/50 font-mono text-sm">Loading scene…</p>
      </div>
    </div>
  );
}

const navItems = [
  { to: '/',          label: 'Home',      exact: true },
  { to: '/journal',   label: 'Journal' },
  { to: '/narrative', label: 'Narrative' },
  { to: '/timeline',  label: 'Timeline' },
  { to: '/settings',  label: 'Settings' },
];

export default function App() {
  const location = useLocation();

  return (
    <div className="min-h-screen flex flex-col">
      {/* Wandering character — lives outside page transitions */}
      <WanderingCharacter />

      {/* ── Top navigation ── */}
      <nav className="border-b border-navy-800 bg-navy-950/90 backdrop-blur-md sticky top-0 z-50">
        <div className="max-w-6xl mx-auto px-4 py-3 flex items-center justify-between">
          <NavLink to="/" className="group">
            <span className="font-display text-2xl text-amber-film tracking-wide group-hover:text-amber-glow transition-colors">
              LifeDirector
            </span>
          </NavLink>

          <ul className="flex gap-0.5">
            {navItems.map(({ to, label, exact }) => (
              <li key={to}>
                <NavLink
                  to={to}
                  end={exact}
                  className={({ isActive }) =>
                    `px-3 py-1.5 text-sm font-mono rounded-md transition-all duration-150 ${
                      isActive
                        ? 'text-amber-film bg-navy-800'
                        : 'text-slate-400 hover:text-slate-200 hover:bg-navy-900'
                    }`
                  }
                >
                  {label}
                </NavLink>
              </li>
            ))}
          </ul>
        </div>
      </nav>

      {/* ── Page content with transitions ── */}
      <main className="flex-1">
        <AnimatePresence mode="wait" initial={false}>
          <Suspense fallback={<PageSkeleton />}>
            <Routes location={location} key={location.pathname}>
              <Route path="/"          element={<Home />} />
              <Route path="/journal"   element={<Journal />} />
              <Route path="/narrative" element={<Narrative />} />
              <Route path="/timeline"  element={<Timeline />} />
              <Route path="/settings"  element={<Settings />} />
            </Routes>
          </Suspense>
        </AnimatePresence>
      </main>

      {/* ── Footer ── */}
      <footer className="border-t border-navy-900 py-4">
        <p className="text-center text-slate-700 font-mono text-xs">
          LifeDirector · AI-powered personal narrative engine
        </p>
      </footer>
    </div>
  );
}
