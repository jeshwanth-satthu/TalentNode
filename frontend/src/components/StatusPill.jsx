const STYLES = {
  active: { fg: '#0e4f4a', bg: '#e4f0ee' },
  screened: { fg: '#5b6570', bg: '#eceeec' },
  shortlisted: { fg: '#0284c7', bg: '#e0f2fe' },
  interview_ready: { fg: '#b45309', bg: '#fef3c7' },
  evaluated: { fg: '#2f6fe0', bg: '#eaf1fd' },
  ai_evaluated: { fg: '#4338ca', bg: '#e0e7ff' },
  advanced: { fg: '#1e8f5f', bg: '#e9f6ef' },
  rejected: { fg: '#d64545', bg: '#fceaea' },
  closed: { fg: '#5b6570', bg: '#eceeec' },
};

export default function StatusPill({ status }) {
  const normalizedKey = (status || '').toLowerCase().replace(/[-\s]/g, '_');
  const style = STYLES[normalizedKey] || STYLES.screened;
  const displayText = (status || 'unknown').replace(/_/g, ' ');
  return (
    <span
      className="inline-flex items-center rounded-full px-2.5 py-1 text-xs font-medium capitalize"
      style={{ color: style.fg, backgroundColor: style.bg }}
    >
      {displayText}
    </span>
  );
}
