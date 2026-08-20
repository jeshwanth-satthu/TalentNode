import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { api, ApiError } from '../lib/api';
import AppShell from '../components/AppShell';
import Loading from '../components/Loading';
import EmptyState from '../components/EmptyState';
import ErrorBanner from '../components/ErrorBanner';
import StatusPill from '../components/StatusPill';
import ScoreBadge from '../components/ScoreBadge';
import { Input } from '../components/Field';

const STATUS_FILTERS = ['all', 'screened', 'evaluated', 'advanced', 'rejected'];

export default function AllCandidates() {
  const [candidates, setCandidates] = useState(null);
  const [error, setError] = useState('');
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');

  useEffect(() => {
    let cancelled = false;
    api
      .listAllCandidatesWithJobs()
      .then(({ candidates }) => {
        if (!cancelled) {
          // best match first, same convention as the per-job candidate list
          const sorted = [...candidates].sort((a, b) => (b.match_score ?? 0) - (a.match_score ?? 0));
          setCandidates(sorted);
        }
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof ApiError ? err.message : 'Could not load candidates.');
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const filtered = useMemo(() => {
    if (!candidates) return null;
    return candidates.filter((c) => {
      const matchesStatus = statusFilter === 'all' || c.status === statusFilter;
      const q = search.trim().toLowerCase();
      const matchesSearch =
        !q ||
        c.candidate_name?.toLowerCase().includes(q) ||
        c.candidate_email?.toLowerCase().includes(q) ||
        c.job_title?.toLowerCase().includes(q);
      return matchesStatus && matchesSearch;
    });
  }, [candidates, search, statusFilter]);

  return (
    <AppShell>
      <div className="flex items-start justify-between gap-4 mb-6">
        <div>
          <h1 className="font-display text-2xl font-semibold text-ink">Candidates</h1>
          <p className="text-sm text-slate mt-1">Every candidate across every job, best match first.</p>
        </div>
      </div>

      <ErrorBanner message={error} />

      {candidates === null && !error && <Loading label="Loading candidates…" />}

      {candidates && candidates.length === 0 && (
        <EmptyState
          title="No candidates yet"
          description="Add candidates to a job to see them show up here."
        />
      )}

      {candidates && candidates.length > 0 && (
        <>
          <div className="flex items-center gap-3 mb-4">
            <Input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search by name, email, or job…"
              className="max-w-xs"
            />
            <div className="flex gap-1 bg-white border border-border-soft rounded-md p-1">
              {STATUS_FILTERS.map((s) => (
                <button
                  key={s}
                  onClick={() => setStatusFilter(s)}
                  className={`px-2.5 py-1 text-xs font-medium rounded capitalize transition-colors ${
                    statusFilter === s ? 'bg-paper text-ink' : 'text-slate hover:text-ink'
                  }`}
                >
                  {s}
                </button>
              ))}
            </div>
          </div>

          {filtered.length === 0 ? (
            <EmptyState title="No matches" description="Try a different search term or status filter." />
          ) : (
            <div className="bg-surface rounded-lg border border-border-soft divide-y divide-border-soft overflow-hidden">
              {filtered.map((c) => (
                <Link
                  key={c._id}
                  to={`/candidates/${c._id}`}
                  className="flex items-center justify-between gap-4 px-5 py-4 hover:bg-paper/60 transition-colors"
                >
                  <div className="min-w-0">
                    <p className="font-medium text-ink truncate">{c.candidate_name}</p>
                    <p className="text-xs text-slate truncate mt-0.5">
                      {c.candidate_email} <span className="text-slate/50">·</span> {c.job_title}
                    </p>
                  </div>
                  <div className="flex items-center gap-3 shrink-0">
                    <StatusPill status={c.status} />
                    <ScoreBadge score={c.match_score} />
                  </div>
                </Link>
              ))}
            </div>
          )}
        </>
      )}
    </AppShell>
  );
}
