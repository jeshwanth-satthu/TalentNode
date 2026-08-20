import { NavLink, useNavigate } from 'react-router-dom';
import { Briefcase, Users, Workflow, LogOut, Search } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import TexturedBackdrop from './TexturedBackdrop';

const NAV_ITEMS = [
  { to: '/dashboard', label: 'Jobs', icon: Briefcase },
  { to: '/candidates', label: 'Candidates', icon: Users },
  { to: '/pipeline', label: 'Pipeline', icon: Workflow },
];

export default function AppShell({ children }) {
  const { company, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  const initial = (company?.company_name || 'C').charAt(0).toUpperCase();

  return (
    <div className="relative min-h-screen flex">
      <TexturedBackdrop />

      <aside className="w-64 shrink-0 flex flex-col justify-between px-4 py-6 m-3 rounded-2xl bg-white/70 backdrop-blur-xl border border-white/60 shadow-[0_8px_30px_rgba(74,85,214,0.08)]">
        <div>
          <div className="flex items-center gap-2.5 mb-8 px-2">
            <div className="w-9 h-9 rounded-lg bg-white flex items-center justify-center p-1 shrink-0 shadow-sm">
              <img src="/brand/talentnode-mark.png" alt="" className="w-full h-full object-contain" />
            </div>
            <span className="font-display font-semibold text-ink text-lg tracking-tight">TalentNode</span>
          </div>

          <nav className="flex flex-col gap-1">
            {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                className={({ isActive }) =>
                  `flex items-center gap-2.5 px-3 py-2.5 rounded-xl text-sm font-medium transition-colors ${
                    isActive ? 'bg-rail/10 text-rail' : 'text-slate hover:text-ink hover:bg-paper'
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
                <p className="text-sm text-ink font-medium truncate">{company?.company_name || 'Company'}</p>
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

      <main className="flex-1 min-w-0 relative z-10">
        <div className="max-w-6xl mx-auto px-8 pt-8">
          <div className="flex items-center gap-3 mb-6">
            <div className="relative flex-1 max-w-md">
              <Search size={16} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate/60" />
              <input
                type="text"
                placeholder="Search jobs, candidates…"
                className="w-full rounded-full border border-white/60 bg-white/70 backdrop-blur-md pl-10 pr-4 py-2.5 text-sm text-ink placeholder:text-slate/60 outline-none focus:border-rail transition-colors shadow-sm"
              />
            </div>
          </div>
        </div>
        <div className="max-w-6xl mx-auto px-8 pb-8">{children}</div>
      </main>
    </div>
  );
}
