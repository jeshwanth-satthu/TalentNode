import { useEffect, useState } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import { Trash2 } from 'lucide-react';
import { api, ApiError } from '../lib/api';
import AppShell from '../components/AppShell';
import Loading from '../components/Loading';
import EmptyState from '../components/EmptyState';
import ErrorBanner from '../components/ErrorBanner';
import StatusPill from '../components/StatusPill';
import ScoreBadge from '../components/ScoreBadge';
import { Button } from '../components/Field';

export default function JobDetail() {
  const { jobId } = useParams();
  const navigate = useNavigate();
  const [job, setJob] = useState(null);
  const [candidates, setCandidates] = useState(null);
  const [teamUsers, setTeamUsers] = useState([]);
  const [assigning, setAssigning] = useState(false);
  const [error, setError] = useState('');
  const [deleting, setDeleting] = useState(false);

  const handleAssignRecruiter = async (recruiterId) => {
    setAssigning(true);
    try {
      const res = await api.updateJob(jobId, { assigned_recruiter_id: recruiterId });
      setJob(res.job);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not assign recruiter.');
    } finally {
      setAssigning(false);
    }
  };

  const handleDelete = async () => {
    if (!window.confirm(`Delete "${job?.job_title}"? This action cannot be undone.`)) return;
    setDeleting(true);
    try {
      await api.deleteJob(jobId);
      navigate('/dashboard');
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not delete this job.');
      setDeleting(false);
    }
  };

  useEffect(() => {
    let cancelled = false;
    setJob(null);
    setCandidates(null);
    setError('');

    Promise.all([
      api.getJob(jobId),
      api.listCandidates(jobId),
      api.listOrgUsers().catch(() => ({ users: [] })),
    ])
      .then(([jobData, candidatesData, usersData]) => {
        if (cancelled) return;
        setJob(jobData);
        setCandidates(candidatesData.candidates || []);
        setTeamUsers(usersData.users || []);
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof ApiError ? err.message : 'Could not load this job.');
      });

    return () => {
      cancelled = true;
    };
  }, [jobId]);

  if (error) {
    return (
      <AppShell>
        <ErrorBanner message={error} />
      </AppShell>
    );
  }

  if (!job) {
    return (
      <AppShell>
        <Loading label="Loading job…" />
      </AppShell>
    );
  }

  return (
    <AppShell>
      <Link to="/dashboard" className="text-sm text-slate hover:text-ink">← Back to jobs</Link>

      <div className="flex items-start justify-between gap-4 mt-3 mb-8">
        <div>
          <div className="flex items-center gap-3">
            <h1 className="font-display text-2xl font-semibold text-ink">{job.job_title}</h1>
            <StatusPill status={job.status} />
          </div>
          <p className="text-sm text-slate mt-1">
            {job.seniority_level} · {job.employment_type} · {job.location} · {job.min_experience_years}+ yrs
          </p>
          <p className="text-xs text-slate mt-1">
            Added by <strong className="text-ink">{job.created_by_name || 'HR Admin'}</strong>
            {job.assigned_recruiter_name ? (
              <> · Assigned Recruiter: <strong className="text-ink">{job.assigned_recruiter_name}</strong></>
            ) : (
              <> · <span className="text-amber-700">No recruiter assigned yet</span></>
            )}
          </p>
        </div>
        <div className="flex items-center gap-2.5 shrink-0">
          <button
            type="button"
            onClick={handleDelete}
            disabled={deleting}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-rose-200 bg-rose-50 hover:bg-rose-100 text-rose-700 text-xs font-semibold transition-colors disabled:opacity-50"
          >
            <Trash2 size={14} />
            {deleting ? 'Deleting…' : 'Delete job'}
          </button>
          <Link to={`/jobs/${jobId}/candidates/new`}>
            <Button>+ Add candidate</Button>
          </Link>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-1 flex flex-col gap-5">
          <section className="bg-surface rounded-lg border border-border-soft p-5">
            <h2 className="text-xs uppercase tracking-wide font-medium text-slate mb-2">Assigned Recruiter</h2>
            <select
              value={job.assigned_recruiter_id || ''}
              disabled={assigning}
              onChange={(e) => handleAssignRecruiter(e.target.value)}
              className="w-full rounded-lg border border-border-soft bg-paper px-3 py-2 text-xs text-ink"
            >
              <option value="">Unassigned</option>
              {teamUsers.map((u) => (
                <option key={u._id} value={u._id}>
                  {u.full_name} ({u.role?.replace('_', ' ')})
                </option>
              ))}
            </select>
          </section>

          <section className="bg-surface rounded-lg border border-border-soft p-5">
            <h2 className="text-xs uppercase tracking-wide font-medium text-slate mb-3">Required skills</h2>
            <div className="flex flex-wrap gap-1.5">
              {(job.required_skills || []).map((s) => (
                <span key={s} className="text-xs font-mono px-2 py-1 rounded bg-paper border border-border-soft text-ink">{s}</span>
              ))}
            </div>
          </section>

          {job.preferred_skills?.length > 0 && (
            <section className="bg-surface rounded-lg border border-border-soft p-5">
              <h2 className="text-xs uppercase tracking-wide font-medium text-slate mb-3">Preferred skills</h2>
              <div className="flex flex-wrap gap-1.5">
                {job.preferred_skills.map((s) => (
                  <span key={s} className="text-xs font-mono px-2 py-1 rounded bg-paper border border-border-soft text-slate">{s}</span>
                ))}
              </div>
            </section>
          )}

          <section className="bg-surface rounded-lg border border-border-soft p-5">
            <h2 className="text-xs uppercase tracking-wide font-medium text-slate mb-3">Responsibilities</h2>
            <ul className="text-sm text-ink space-y-1.5 list-disc list-inside">
              {(job.responsibilities || []).map((r, i) => <li key={i}>{r}</li>)}
            </ul>
          </section>

          {job.qualifications?.length > 0 && (
            <section className="bg-surface rounded-lg border border-border-soft p-5">
              <h2 className="text-xs uppercase tracking-wide font-medium text-slate mb-3">Qualifications</h2>
              <ul className="text-sm text-ink space-y-1.5 list-disc list-inside">
                {job.qualifications.map((q, i) => <li key={i}>{q}</li>)}
              </ul>
            </section>
          )}
        </div>

        <div className="lg:col-span-2">
          <h2 className="font-display text-lg font-semibold text-ink mb-3">
            Candidates {candidates && <span className="text-slate font-normal text-sm font-body">({candidates.length}, best match first)</span>}
          </h2>

          {candidates === null && <Loading label="Loading candidates…" />}

          {candidates && candidates.length === 0 && (
            <EmptyState
              title="No candidates yet"
              description="Upload a resume to run screening and generate interview questions automatically."
              action={
                <Link to={`/jobs/${jobId}/candidates/new`}>
                  <Button>+ Add candidate</Button>
                </Link>
              }
            />
          )}

          {candidates && candidates.length > 0 && (
            <div className="bg-surface rounded-lg border border-border-soft divide-y divide-border-soft overflow-hidden">
              {candidates.map((c) => (
                <Link
                  key={c._id}
                  to={`/candidates/${c._id}`}
                  className="flex items-center justify-between gap-4 px-5 py-4 hover:bg-paper/60 transition-colors"
                >
                  <div className="min-w-0">
                    <p className="font-medium text-ink truncate">{c.candidate_name}</p>
                    <p className="text-xs text-slate truncate mt-0.5">{c.candidate_email}</p>
                  </div>
                  <div className="flex items-center gap-3 shrink-0">
                    <StatusPill status={c.status} />
                    <ScoreBadge score={c.match_score} />
                  </div>
                </Link>
              ))}
            </div>
          )}
        </div>
      </div>
    </AppShell>
  );
}
