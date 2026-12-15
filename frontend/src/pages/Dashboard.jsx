import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Trash2 } from 'lucide-react';
import { api, ApiError } from '../lib/api';
import AppShell from '../components/AppShell';
import Loading from '../components/Loading';
import EmptyState from '../components/EmptyState';
import ErrorBanner from '../components/ErrorBanner';
import StatusPill from '../components/StatusPill';
import { Button } from '../components/Field';

export default function Dashboard() {
  const [jobs, setJobs] = useState(null);
  const [error, setError] = useState('');
  const [deletingId, setDeletingId] = useState(null);

  const handleDeleteJob = async (e, job) => {
    e.preventDefault();
    e.stopPropagation();
    if (!window.confirm(`Delete "${job.job_title}"? This action cannot be undone.`)) return;
    setDeletingId(job._id);
    try {
      await api.deleteJob(job._id);
      setJobs((prev) => (prev ? prev.filter((j) => j._id !== job._id) : prev));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not delete job.');
    } finally {
      setDeletingId(null);
    }
  };

  useEffect(() => {
    let cancelled = false;
    api
      .listJobs()
      .then((data) => {
        if (!cancelled) setJobs(data.jobs || []);
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof ApiError ? err.message : 'Could not load jobs.');
      });
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <AppShell>
      <div className="flex items-center justify-between mb-8">
        <div>
          <h1 className="font-display text-2xl font-semibold text-ink">Jobs</h1>
          <p className="text-sm text-slate mt-1">Every job opening and where its pipeline stands.</p>
        </div>
        <Link to="/jobs/new">
          <Button>+ Create job</Button>
        </Link>
      </div>

      <ErrorBanner message={error} />

      {jobs === null && !error && <Loading label="Loading jobs…" />}

      {jobs && jobs.length === 0 && (
        <EmptyState
          title="No jobs yet"
          description="Create your first job posting to start screening candidates automatically."
          action={
            <Link to="/jobs/new">
              <Button>+ Create job</Button>
            </Link>
          }
        />
      )}

      {jobs && jobs.length > 0 && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {jobs.map((job) => (
            <Link
              key={job._id}
              to={`/jobs/${job._id}`}
              className="block bg-surface rounded-lg border border-border-soft p-5 hover:shadow-md hover:-translate-y-0.5 transition-all"
            >
              <div className="flex items-start justify-between gap-2">
                <h3 className="font-display font-semibold text-ink leading-snug">{job.job_title}</h3>
                <div className="flex items-center gap-1.5 shrink-0">
                  <StatusPill status={job.status} />
                  <button
                    type="button"
                    onClick={(e) => handleDeleteJob(e, job)}
                    disabled={deletingId === job._id}
                    title="Delete job"
                    className="p-1.5 rounded-md text-slate hover:text-rose-600 hover:bg-rose-50 transition-colors disabled:opacity-50"
                  >
                    <Trash2 size={14} />
                  </button>
                </div>
              </div>
              <p className="text-xs text-slate mt-1.5">{job.seniority_level} · {job.location}</p>
              <div className="mt-2.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-slate">
                <span>Added by <strong className="text-ink font-medium">{job.created_by_name || 'HR Admin'}</strong></span>
                <span>·</span>
                <span>Recruiter: <strong className="text-ink font-medium">{job.assigned_recruiter_name || 'Unassigned'}</strong></span>
              </div>
              <div className="flex items-center gap-4 mt-4 pt-4 border-t border-border-soft">
                <div>
                  <p className="font-mono text-lg font-semibold text-ink leading-none">{job.candidates_count ?? 0}</p>
                  <p className="text-[11px] text-slate mt-1">candidates</p>
                </div>
                <div className="flex-1 flex flex-wrap gap-1 justify-end">
                  {(job.required_skills || []).slice(0, 3).map((skill) => (
                    <span key={skill} className="text-[11px] font-mono px-1.5 py-0.5 rounded bg-paper text-slate border border-border-soft">
                      {skill}
                    </span>
                  ))}
                </div>
              </div>
            </Link>
          ))}
        </div>
      )}
    </AppShell>
  );
}
