import { useState } from 'react';
import { Link } from 'react-router-dom';
import { AnimatePresence, motion } from 'motion/react';

const NAV_LINKS = ['platform', 'how it works', 'pricing', 'about'];

function NodeMark() {
  return (
    <svg width="26" height="26" viewBox="0 0 40 40" fill="none" xmlns="http://www.w3.org/2000/svg">
      <circle cx="27" cy="9" r="4.5" fill="#4a55d6" />
      <circle cx="10" cy="14" r="3.5" fill="#4a55d6" />
      <circle cx="32" cy="20" r="3.5" fill="#7c4dff" />
      <circle cx="18" cy="19" r="4" fill="#171b2e" />
      <line x1="18" y1="19" x2="27" y2="9" stroke="#4a55d6" strokeWidth="2" />
      <line x1="18" y1="19" x2="10" y2="14" stroke="#4a55d6" strokeWidth="2" />
      <line x1="18" y1="19" x2="32" y2="20" stroke="#7c4dff" strokeWidth="2" />
      <line x1="27" y1="9" x2="32" y2="20" stroke="#7c4dff" strokeWidth="2" />
    </svg>
  );
}

function HamburgerIcon({ open }) {
  return (
    <div className="w-6 h-5 flex flex-col justify-between relative">
      <motion.span
        className="block h-[2px] w-full bg-ink rounded-full origin-center"
        animate={{ rotate: open ? 45 : 0, y: open ? 9 : 0 }}
        transition={{ duration: 0.25 }}
      />
      <motion.span
        className="block h-[2px] w-full bg-ink rounded-full"
        animate={{ opacity: open ? 0 : 1 }}
        transition={{ duration: 0.15 }}
      />
      <motion.span
        className="block h-[2px] w-full bg-ink rounded-full origin-center"
        animate={{ rotate: open ? -45 : 0, y: open ? -9 : 0 }}
        transition={{ duration: 0.25 }}
      />
    </div>
  );
}

export default function Navbar() {
  const [open, setOpen] = useState(false);

  return (
    <nav className="fixed top-0 left-0 w-full z-50 py-6 md:py-8 bg-gradient-to-b from-paper/85 to-transparent backdrop-blur-[2px]">
      <div className="grid grid-cols-12 max-w-7xl mx-auto px-6 md:px-10 items-center">
        <div className="col-span-6 md:col-span-3 flex items-center gap-2">
          <NodeMark />
          <span className="font-outfit font-semibold text-lg tracking-tight text-ink">TalentNode</span>
        </div>

        <div className="hidden md:flex md:col-span-6 items-center justify-center gap-8">
          {NAV_LINKS.map((link) => (
            <a
              key={link}
              href={`#${link.replace(/\s+/g, '-')}`}
              className="text-[13px] lowercase tracking-wide text-slate hover:text-ink transition-colors"
            >
              {link}
            </a>
          ))}
        </div>

        <div className="col-span-6 md:col-span-3 flex items-center justify-end gap-4">
          <Link to="/login" className="hidden sm:inline text-[13px] font-medium text-ink hover:opacity-70 transition-opacity">
            log in
          </Link>
          <Link
            to="/signup"
            className="hidden sm:inline-flex items-center gap-1.5 bg-ink text-white text-[13px] font-medium rounded-full px-4 py-2.5 hover:bg-rail-dark transition-colors"
          >
            get started <span aria-hidden>→</span>
          </Link>
          <button
            onClick={() => setOpen((o) => !o)}
            className="md:hidden p-1"
            aria-label="Toggle menu"
          >
            <HamburgerIcon open={open} />
          </button>
        </div>
      </div>

      <AnimatePresence>
        {open && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.25, ease: 'easeInOut' }}
            className="md:hidden overflow-hidden bg-paper/95 backdrop-blur-sm mt-4 mx-6 rounded-xl border border-border-soft"
          >
            <div className="flex flex-col gap-1 px-5 py-4">
              {NAV_LINKS.map((link) => (
                <a
                  key={link}
                  href={`#${link.replace(/\s+/g, '-')}`}
                  onClick={() => setOpen(false)}
                  className="py-2 text-sm lowercase text-slate hover:text-ink transition-colors"
                >
                  {link}
                </a>
              ))}
              <div className="flex items-center gap-3 mt-2 pt-3 border-t border-border-soft">
                <Link to="/login" className="text-sm font-medium text-ink">log in</Link>
                <Link
                  to="/signup"
                  className="inline-flex items-center gap-1.5 bg-ink text-white text-sm font-medium rounded-full px-4 py-2"
                >
                  get started →
                </Link>
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </nav>
  );
}
