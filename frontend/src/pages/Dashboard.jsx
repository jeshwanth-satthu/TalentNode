import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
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
                <StatusPill status={job.status} />
              </div>
              <p className="text-xs text-slate mt-1.5">{job.seniority_level} · {job.location}</p>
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
