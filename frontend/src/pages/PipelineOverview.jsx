import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api, ApiError } from '../lib/api';
import AppShell from '../components/AppShell';
import Loading from '../components/Loading';
import EmptyState from '../components/EmptyState';
import ErrorBanner from '../components/ErrorBanner';
import ScoreBadge from '../components/ScoreBadge';

const COLUMNS = [
  { key: 'screened', label: 'Screened', hint: 'Agent 2 · 3 complete' },
  { key: 'evaluated', label: 'Evaluated', hint: 'Agent 5 complete' },
  { key: 'advanced', label: 'Advanced', hint: 'Agent 7 · moving forward' },
  { key: 'rejected', label: 'Rejected', hint: 'Agent 7 · closed out' },
];

function CandidateCard({ candidate }) {
  return (
    <Link
      to={`/candidates/${candidate._id}`}
      className="block bg-surface rounded-lg border border-border-soft p-3.5 hover:shadow-sm hover:-translate-y-0.5 transition-all"
    >
      <div className="flex items-start justify-between gap-2">
        <p className="font-medium text-sm text-ink truncate">{candidate.candidate_name}</p>
        <ScoreBadge score={candidate.match_score} size="sm" showLabel={false} />
      </div>
      <p className="text-xs text-slate truncate mt-1">{candidate.job_title}</p>
      {candidate.next_step && (
        <p
          className="text-[11px] font-mono mt-2 inline-block px-1.5 py-0.5 rounded"
          style={
            candidate.next_step === 'Reject'
              ? { color: 'var(--color-band-weak)', backgroundColor: 'var(--color-band-weak-bg)' }
              : { color: 'var(--color-band-exceptional)', backgroundColor: 'var(--color-band-exceptional-bg)' }
          }
        >
          {candidate.next_step}
        </p>
      )}
    </Link>
  );
}

export default function PipelineOverview() {
  const [candidates, setCandidates] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    let cancelled = false;
    api
      .listAllCandidatesWithJobs()
      .then(({ candidates }) => {
        if (!cancelled) setCandidates(candidates);
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof ApiError ? err.message : 'Could not load the pipeline.');
      });
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <AppShell>
      <div className="mb-6">
        <h1 className="font-display text-2xl font-semibold text-ink">Pipeline</h1>
        <p className="text-sm text-slate mt-1">Every candidate, grouped by where they sit in the 7-agent pipeline.</p>
      </div>

      <ErrorBanner message={error} />

      {candidates === null && !error && <Loading label="Loading pipeline…" />}

      {candidates && candidates.length === 0 && (
        <EmptyState title="Nothing in the pipeline yet" description="Candidates will show up here once you start screening them." />
      )}

      {candidates && candidates.length > 0 && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {COLUMNS.map((col) => {
            const items = candidates.filter((c) => c.status === col.key);
            return (
              <div key={col.key} className="min-w-0">
                <div className="flex items-baseline justify-between mb-3 px-0.5">
                  <h2 className="text-sm font-semibold text-ink">{col.label}</h2>
                  <span className="text-xs font-mono text-slate">{items.length}</span>
                </div>
                <p className="text-[11px] text-slate/70 font-mono mb-3 px-0.5">{col.hint}</p>
                <div className="flex flex-col gap-2.5 min-h-[80px]">
                  {items.length === 0 ? (
                    <div className="rounded-lg border border-dashed border-border-soft py-6 text-center">
                      <p className="text-xs text-slate">Empty</p>
                    </div>
                  ) : (
                    items.map((c) => <CandidateCard key={c._id} candidate={c} />)
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </AppShell>
  );
}
