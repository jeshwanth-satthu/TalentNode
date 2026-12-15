import { useState, useEffect } from 'react';
import { NavLink, Link, useNavigate } from 'react-router-dom';
import {
  Briefcase,
  Users,
  Workflow,
  CalendarClock,
  BarChart3,
  Bot,
  Settings,
  Shield,
  LogOut,
  Search,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { api } from '../lib/api';
import TexturedBackdrop from './TexturedBackdrop';

const NAV_ITEMS = [
  { to: '/dashboard', label: 'Jobs', icon: Briefcase },
  { to: '/candidates', label: 'Candidates', icon: Users },
  { to: '/pipeline', label: 'Pipeline', icon: Workflow },
  { to: '/interviews', label: 'Interviews', icon: CalendarClock },
  { to: '/analytics', label: 'Analytics', icon: BarChart3 },
  { to: '/assistant', label: 'AI Assistant', icon: Bot },
  { to: '/settings', label: 'Settings', icon: Settings },
];

export default function AppShell({ children, fullWidth = false }) {
  const { company, role, logout } = useAuth();
  const navigate = useNavigate();
  const [searchQuery, setSearchQuery] = useState('');
  const [searchResults, setSearchResults] = useState(null);

  useEffect(() => {
    const q = searchQuery.trim();
    if (!q) {
      setSearchResults(null);
      return;
    }
    const timer = setTimeout(() => {
      api
        .globalSearch(q)
        .then((res) => setSearchResults(res))
        .catch(() => setSearchResults(null));
    }, 220);
    return () => clearTimeout(timer);
  }, [searchQuery]);

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  const initial = (company?.company_name || 'C').charAt(0).toUpperCase();
  const navItems =
    role === 'super_admin'
      ? [...NAV_ITEMS, { to: '/admin', label: 'Super Admin', icon: Shield }]
      : NAV_ITEMS;

  return (
    <div className="relative min-h-screen flex">
      <TexturedBackdrop />

      <aside className="w-64 shrink-0 sticky top-3 h-[calc(100vh-1.5rem)] self-start overflow-y-auto flex flex-col justify-between px-4 py-6 m-3 rounded-2xl bg-white/70 backdrop-blur-xl border border-white/60 shadow-[0_8px_30px_rgba(74,85,214,0.08)]">
        <div>
          <div className="flex items-center gap-2.5 mb-8 px-2">
            <div className="w-9 h-9 rounded-lg bg-white flex items-center justify-center p-1 shrink-0 shadow-sm">
              <img src="/brand/talentnode-mark.png" alt="" className="w-full h-full object-contain" />
            </div>
            <div>
              <span className="font-display font-semibold text-ink text-lg tracking-tight block leading-none">
                TalentNode
              </span>
              <span className="text-[10px] font-mono uppercase tracking-wider text-slate">
                {(role || 'hr_admin').replace('_', ' ')}
              </span>
            </div>
          </div>

          <nav className="flex flex-col gap-1">
            {navItems.map(({ to, label, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                className={({ isActive }) =>
                  `flex items-center gap-2.5 px-3 py-2.5 rounded-xl text-sm font-medium transition-colors ${isActive ? 'bg-rail/10 text-rail' : 'text-slate hover:text-ink hover:bg-paper'
                  }`
                }
              >
                <Icon size={17} strokeWidth={2} />
                {label}
              </NavLink>
            ))}
          </nav>
        </div>

        <div>
          <div className="border-t border-border-soft pt-4 px-2">
            <div className="flex items-center gap-2.5">
              <div className="w-8 h-8 rounded-full bg-rail/10 text-rail flex items-center justify-center font-display font-semibold text-sm shrink-0">
                {initial}
              </div>
              <div className="min-w-0">
                <p className="text-sm text-ink font-medium truncate">
                  {company?.company_name || 'Organization'}
                </p>
                <button
                  onClick={handleLogout}
                  className="flex items-center gap-1 text-xs font-medium text-slate hover:text-ink transition-colors mt-0.5"
                >
                  <LogOut size={12} /> Log out
                </button>
              </div>
            </div>
          </div>
        </div>
      </aside>

      <main className="flex-1 min-w-0 relative z-10 flex flex-col">
        <div className={`w-full ${fullWidth ? 'max-w-[1720px]' : 'max-w-6xl'} mx-auto px-6 lg:px-8 pt-8`}>
          <div className="flex items-center gap-3 mb-6">
            <div className="relative flex-1 max-w-md">
              <Search size={16} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate/60" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search jobs, candidates, skills…"
                className="w-full rounded-full border border-white/60 bg-white/70 backdrop-blur-md pl-10 pr-4 py-2.5 text-sm text-ink placeholder:text-slate/60 outline-none focus:border-rail transition-colors shadow-sm"
              />
              {searchResults && (searchResults.jobs?.length > 0 || searchResults.candidates?.length > 0) && (
                <div className="absolute left-0 right-0 mt-2 bg-white rounded-xl border border-border-soft shadow-lg z-50 p-2 max-h-80 overflow-y-auto">
                  {searchResults.jobs?.length > 0 && (
                    <div className="mb-2">
                      <p className="text-[10px] font-semibold uppercase tracking-wider text-slate px-2 py-1">
                        Jobs
                      </p>
                      {searchResults.jobs.map((j) => (
                        <Link
                          key={j._id}
                          to={`/jobs/${j._id}`}
                          onClick={() => setSearchQuery('')}
                          className="block px-2.5 py-1.5 rounded-lg text-xs text-ink hover:bg-paper font-medium"
                        >
                          {j.job_title} <span className="text-slate">({j.status})</span>
                        </Link>
                      ))}
                    </div>
                  )}
                  {searchResults.candidates?.length > 0 && (
                    <div>
                      <p className="text-[10px] font-semibold uppercase tracking-wider text-slate px-2 py-1">
                        Candidates
                      </p>
                      {searchResults.candidates.map((c) => (
                        <Link
                          key={c._id}
                          to={`/candidates/${c._id}`}
                          onClick={() => setSearchQuery('')}
                          className="flex items-center justify-between px-2.5 py-1.5 rounded-lg text-xs text-ink hover:bg-paper"
                        >
                          <span className="font-medium">{c.candidate_name}</span>
                          <span className="font-mono text-slate">{c.match_score ?? '—'}%</span>
                        </Link>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>
        </div>
        <div className={`w-full ${fullWidth ? 'max-w-[1720px]' : 'max-w-6xl'} mx-auto px-6 lg:px-8 pb-8 flex-1 flex flex-col min-h-0`}>
          {children}
        </div>
      </main>
    </div>
  );
}
