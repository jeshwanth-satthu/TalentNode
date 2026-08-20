import { motion } from 'motion/react';

// A set of nodes loosely arranged like a hiring pipeline graph, connected by
// lines that draw themselves in on load and pulse gently — stands in for a
// hero video, and doubles as a literal nod to the "TalentNode" mark itself.
const NODES = [
  { id: 'jd', x: 12, y: 30, r: 5, color: '#171b2e' },
  { id: 'screen', x: 28, y: 18, r: 6, color: '#4a55d6' },
  { id: 'questions', x: 46, y: 34, r: 5, color: '#4a55d6' },
  { id: 'interview', x: 60, y: 14, r: 7, color: '#7c4dff' },
  { id: 'evaluate', x: 76, y: 30, r: 5, color: '#7c4dff' },
  { id: 'schedule', x: 90, y: 16, r: 6, color: '#4a55d6' },
  { id: 'a1', x: 20, y: 62, r: 3.5, color: '#c9cce8' },
  { id: 'a2', x: 40, y: 74, r: 4, color: '#c9cce8' },
  { id: 'a3', x: 64, y: 66, r: 3.5, color: '#c9cce8' },
  { id: 'a4', x: 82, y: 78, r: 4.5, color: '#c9cce8' },
];

const EDGES = [
  ['jd', 'screen'],
  ['screen', 'questions'],
  ['questions', 'interview'],
  ['interview', 'evaluate'],
  ['evaluate', 'schedule'],
  ['a1', 'a2'],
  ['a2', 'a3'],
  ['a3', 'a4'],
  ['a2', 'screen'],
  ['a4', 'schedule'],
];

function nodeById(id) {
  return NODES.find((n) => n.id === id);
}

export default function NetworkBackground({ className = '' }) {
  return (
    <div className={`pointer-events-none select-none ${className}`}>
      <svg viewBox="0 0 100 90" preserveAspectRatio="xMidYMid slice" className="w-full h-full">
        {EDGES.map(([from, to], i) => {
          const a = nodeById(from);
          const b = nodeById(to);
          return (
            <motion.line
              key={`${from}-${to}`}
              x1={a.x}
              y1={a.y}
              x2={b.x}
              y2={b.y}
              stroke="#4a55d6"
              strokeWidth="0.25"
              strokeOpacity="0.35"
              initial={{ pathLength: 0, opacity: 0 }}
              animate={{ pathLength: 1, opacity: 0.35 }}
              transition={{ duration: 1.4, delay: 0.15 * i, ease: 'easeInOut' }}
            />
          );
        })}

        {NODES.map((n, i) => (
          <motion.circle
            key={n.id}
            cx={n.x}
            cy={n.y}
            r={n.r / 4}
            fill={n.color}
            initial={{ scale: 0, opacity: 0 }}
            animate={{ scale: [0, 1.15, 1], opacity: 1 }}
            transition={{ duration: 0.6, delay: 0.15 * i + 0.3, ease: 'easeOut' }}
          />
        ))}

        {/* gentle ambient pulse on the two "active agent" nodes */}
        {['screen', 'evaluate'].map((id) => {
          const n = nodeById(id);
          return (
            <motion.circle
              key={`pulse-${id}`}
              cx={n.x}
              cy={n.y}
              r={n.r / 4}
              fill="none"
              stroke={n.color}
              strokeWidth="0.3"
              initial={{ opacity: 0.6, scale: 1 }}
              animate={{ opacity: 0, scale: 2.8 }}
              transition={{ duration: 2.2, repeat: Infinity, ease: 'easeOut', delay: id === 'evaluate' ? 1.1 : 0 }}
            />
          );
        })}
      </svg>
    </div>
  );
}
