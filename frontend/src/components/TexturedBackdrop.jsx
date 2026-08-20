// Soft diamond-grid backdrop with a couple of blurred gradient accents,
// echoing the premium-SaaS look (diagonal light rays over a fine diamond
// lattice, with translucent color blobs floating behind foreground content).

export default function TexturedBackdrop({ className = '' }) {
  return (
    <div className={`absolute inset-0 overflow-hidden -z-10 ${className}`} aria-hidden="true">
      {/* base wash */}
      <div className="absolute inset-0 bg-paper" />

      {/* diamond lattice */}
      <svg className="absolute inset-0 w-full h-full opacity-[0.55]" preserveAspectRatio="none">
        <defs>
          <pattern id="tn-diamond-grid" width="46" height="46" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
            <line x1="23" y1="0" x2="23" y2="46" stroke="#c7cbe6" strokeWidth="1" />
            <line x1="0" y1="23" x2="46" y2="23" stroke="#c7cbe6" strokeWidth="1" />
          </pattern>
          <linearGradient id="tn-diamond-fade" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="white" stopOpacity="0" />
            <stop offset="45%" stopColor="white" stopOpacity="0.2" />
            <stop offset="100%" stopColor="white" stopOpacity="0.85" />
          </linearGradient>
        </defs>
        <rect width="100%" height="100%" fill="url(#tn-diamond-grid)" />
        <rect width="100%" height="100%" fill="url(#tn-diamond-fade)" />
      </svg>

      {/* diagonal light sheen */}
      <div
        className="absolute inset-0"
        style={{
          background:
            'repeating-linear-gradient(115deg, transparent 0px, transparent 120px, rgba(255,255,255,0.5) 120px, rgba(255,255,255,0.5) 180px)',
        }}
      />

      {/* floating gradient accents */}
      <div
        className="absolute -top-24 -right-24 w-[420px] h-[420px] rounded-full blur-3xl opacity-40"
        style={{ background: 'radial-gradient(circle, #7c4dff, transparent 70%)' }}
      />
      <div
        className="absolute top-1/3 -left-32 w-[360px] h-[360px] rounded-full blur-3xl opacity-30"
        style={{ background: 'radial-gradient(circle, #4a55d6, transparent 70%)' }}
      />
      <div
        className="absolute bottom-[-120px] right-1/4 w-[300px] h-[300px] rounded-full blur-3xl opacity-25"
        style={{ background: 'radial-gradient(circle, #b8a6ff, transparent 70%)' }}
      />
    </div>
  );
}
