import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { motion } from 'motion/react';
import NetworkBackground from './NetworkBackground';

function InlinePill() {
  return (
    <span className="w-[16px] md:w-[38px] lg:w-[52px] h-[16px] md:h-[38px] lg:h-[52px] border-[2px] border-ink rounded-full inline-flex items-center justify-center align-middle mx-1 md:mx-1.5 translate-y-[2px] md:translate-y-[6px]">
      <span className="w-2 h-2 md:w-2.5 md:h-2.5 rounded-full bg-rail" />
    </span>
  );
}

export default function Hero() {
  const navigate = useNavigate();
  const [jdText, setJdText] = useState('');

  const handleTrySubmit = (e) => {
    e.preventDefault();
    navigate('/signup');
  };

  return (
    <section className="relative min-h-[100vh] sm:min-h-[105vh] w-full flex flex-col items-center justify-start overflow-hidden bg-paper">
      <div className="absolute top-[16vh] sm:top-[20vh] left-0 w-full h-[70vh] sm:h-[80vh] z-0 pointer-events-none">
        <NetworkBackground className="w-full h-full opacity-90" />
        <div className="absolute top-0 left-0 w-full h-24 sm:h-32 bg-gradient-to-b from-paper to-transparent" />
        <div className="absolute bottom-0 left-0 w-full h-40 sm:h-56 bg-gradient-to-t from-paper to-transparent" />
      </div>

      <div className="max-w-7xl w-full mx-auto px-6 md:px-16 lg:px-20 relative z-10 grid grid-cols-12 gap-x-4 md:gap-x-8 pt-36 sm:pt-48">
        <div className="col-span-12 md:col-span-10 md:col-start-2">
          <motion.h1
            initial={{ opacity: 0, y: 15 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.8 }}
            className="font-outfit font-medium text-[clamp(2rem,5vw,3.75rem)] leading-[1.08] tracking-tight"
          >
            <span className="text-ink">Recruitment, run by</span>{' '}
            <span className="text-rail">seven AI agents.</span>
            <br />
            <span className="text-slate">
              TalentNode parses job posts, screens resumes,
            </span>
            <br />
            <span className="text-slate">
              interviews candidates by voice, and decides the
            </span>
            <br />
            <span className="text-slate">
              next step<InlinePill />so your team hires on judgment, not busywork.
            </span>
          </motion.h1>

          <motion.form
            onSubmit={handleTrySubmit}
            initial={{ opacity: 0, y: 15 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.8, delay: 0.15 }}
            className="mt-9 max-w-xl"
          >
            <div className="bg-white rounded-[10px] border border-black/[0.06] p-1.5 pl-5 flex items-center shadow-sm">
              <input
                value={jdText}
                onChange={(e) => setJdText(e.target.value)}
                placeholder="Paste a job description to see it in action…"
                className="flex-1 bg-transparent outline-none text-sm text-ink placeholder:text-slate/60 py-2"
              />
              <button
                type="submit"
                aria-label="Try TalentNode"
                className="bg-ink text-white w-10 h-10 rounded-full relative flex items-center justify-center shrink-0 hover:bg-rail-dark transition-colors"
              >
                <svg width="16" height="16" viewBox="0 0 16 16" fill="none">
                  <path d="M3 8H13M13 8L9 4M13 8L9 12" stroke="white" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
                </svg>
              </button>
            </div>
            <p className="text-xs text-slate mt-2.5 ml-1">No account needed to see how it parses — signup starts when you're ready.</p>
          </motion.form>
        </div>
      </div>

      {/* edge anchors */}
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ duration: 0.6, delay: 0.6 }}
        className="hidden lg:flex absolute top-1/2 right-8 -translate-y-1/2 z-10"
      >
        <div className="flex items-center gap-2 bg-white/60 backdrop-blur-md border border-white/80 rounded-full pl-3 pr-1.5 py-1.5 shadow-sm">
          <span className="relative flex h-2 w-2">
            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-rail opacity-60"></span>
            <span className="relative inline-flex rounded-full h-2 w-2 bg-rail"></span>
          </span>
          <span className="text-[11px] font-mono text-ink pr-1">7 agents online</span>
        </div>
      </motion.div>

      <div className="absolute bottom-6 left-6 z-10 text-[11px] font-mono text-slate">2026</div>
      <div className="absolute bottom-6 right-6 z-10 text-[11px] font-mono text-slate">ai recruitment pipeline</div>
    </section>
  );
}
