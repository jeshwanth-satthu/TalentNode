import { useEffect, useState, useCallback } from 'react';
import { useParams, Link } from 'react-router-dom';
import { api, ApiError, INTERVIEW_LINK_HOST } from '../lib/api';
import AppShell from '../components/AppShell';
import Loading from '../components/Loading';
import ErrorBanner from '../components/ErrorBanner';
import StatusPill from '../components/StatusPill';
import ScoreBadge from '../components/ScoreBadge';
import PipelineRail from '../components/PipelineRail';
import { Button } from '../components/Field';

const QUESTION_GROUPS = [
  { key: 'technical_questions', label: 'Technical' },
  { key: 'behavioral_questions', label: 'Behavioral' },
  { key: 'gap_focused_questions', label: 'Gap-focused' },
];

function SkillPills({ skills, tone = 'neutral' }) {
  const style =
    tone === 'good'
      ? { color: 'var(--color-band-exceptional)', backgroundColor: 'var(--color-band-exceptional-bg)' }
      : tone === 'bad'
      ? { color: 'var(--color-band-weak)', backgroundColor: 'var(--color-band-weak-bg)' }
      : {};
  return (
    <div className="flex flex-wrap gap-1.5">
      {(skills || []).map((s) => (
        <span
          key={s}
          className={`text-xs font-mono px-2 py-1 rounded ${tone === 'neutral' ? 'bg-paper border border-border-soft text-ink' : ''}`}
          style={tone === 'neutral' ? undefined : style}
        >
          {s}
        </span>
      ))}
    </div>
  );
}

function CopyLinkButton({ candidateId }) {
  const [copied, setCopied] = useState(false);
  const link = `${INTERVIEW_LINK_HOST}/interview/${candidateId}`;

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(link);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // clipboard API unavailable — fall back to manual select via prompt
      window.prompt('Copy this interview link:', link);
    }
  };

  return (
    <div className="flex items-center gap-2">
      <Button variant="secondary" onClick={handleCopy} className="shrink-0">
        {copied ? 'Copied ✓' : 'Copy interview link'}
      </Button>
      <a href={link} target="_blank" rel="noreferrer" className="text-xs text-slate hover:text-ink truncate">
        {link}
      </a>
    </div>
  );
}

function PipelineLog({ candidateId }) {
  const [open, setOpen] = useState(false);
  const [events, setEvents] = useState(null);
  const [error, setError] = useState('');

  const load = useCallback(() => {
    if (events !== null) return;
    api
      .getPipelineLog(candidateId)
      .then((data) => setEvents(data.events || []))
      .catch((err) => setError(err instanceof ApiError ? err.message : 'Could not load the pipeline log.'));
  }, [candidateId, events]);

  const toggle = () => {
    setOpen((o) => !o);
    if (!open) load();
  };

  return (
    <section className="bg-surface rounded-lg border border-border-soft">
      <button
        onClick={toggle}
        className="w-full flex items-center justify-between px-5 py-4 text-left"
      >
        <h2 className="font-display font-semibold text-ink text-sm">Pipeline audit log</h2>
        <span className="text-slate text-sm">{open ? '−' : '+'}</span>
      </button>
      {open && (
        <div className="px-5 pb-5 border-t border-border-soft pt-4">
          <ErrorBanner message={error} />
          {events === null && !error && <Loading label="Loading audit trail…" />}
          {events && events.length === 0 && <p className="text-sm text-slate">No pipeline events recorded yet.</p>}
          {events && events.length > 0 && (
            <ol className="relative border-l border-border-soft ml-1.5 flex flex-col gap-4">
              {events.map((ev) => (
                <li key={ev._id} className="ml-4">
                  <div
                    className="absolute w-2 h-2 rounded-full -translate-x-[4.5px] mt-1.5"
                    style={{ backgroundColor: ev.status === 'completed' ? 'var(--color-rail)' : 'var(--color-signal)' }}
                  />
                  <p className="text-sm font-mono text-ink">
                    {ev.agent} <span className="text-slate">· {ev.status}</span>
                  </p>
                  {ev.details && <p className="text-xs text-slate mt-0.5">{ev.details}</p>}
                  <p className="text-[11px] text-slate/70 font-mono mt-0.5">{ev.timestamp}</p>
                </li>
              ))}
            </ol>
          )}
        </div>
      )}
    </section>
  );
}

export default function CandidateDetail() {
  const { candidateId } = useParams();
  const [candidate, setCandidate] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    let cancelled = false;
    setCandidate(null);
    setError('');
    api
      .getCandidate(candidateId)
      .then((data) => {
        if (!cancelled) setCandidate(data);
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof ApiError ? err.message : 'Could not load this candidate.');
      });
    return () => {
      cancelled = true;
    };
  }, [candidateId]);

  if (error) {
    return (
      <AppShell>
        <ErrorBanner message={error} />
      </AppShell>
    );
  }

  if (!candidate) {
    return (
      <AppShell>
        <Loading label="Loading candidate…" />
      </AppShell>
    );
  }

  const hasEvaluation = candidate.average_interview_score !== undefined && candidate.average_interview_score !== null;
  const [wfState, setWfState] = useState(null);
  const [wfBusy, setWfBusy] = useState(false);
  const [wfError, setWfError] = useState('');

  const refreshCandidate = async () => {
    const fresh = await api.getCandidate(candidateId);
    setCandidate(fresh);
  };

  const handleRunScreeningGraph = async () => {
    setWfBusy(true);
    setWfError('');
    try {
      const res = await api.triggerScreeningWorkflow(candidateId);
      setWfState(res);
      await refreshCandidate();
    } catch (err) {
      setWfError(err instanceof ApiError ? err.message : 'LangGraph screening failed.');
    } finally {
      setWfBusy(false);
    }
  };

  const handleResumeGate = async (approved) => {
    if (!wfState?.thread_id) return;
    setWfBusy(true);
    setWfError('');
    try {
      const res = await api.resumeWorkflowGate(wfState.thread_id, {
        approved,
        notes: approved ? 'Approved via HR Review Gate' : 'Declined via HR Review Gate',
      });
      setWfState(res);
      await refreshCandidate();
    } catch (err) {
      setWfError(err instanceof ApiError ? err.message : 'Failed to resume workflow gate.');
    } finally {
      setWfBusy(false);
    }
  };

  const handleRunEvalGraph = async () => {
    setWfBusy(true);
    setWfError('');
    try {
      const res = await api.triggerEvaluationWorkflow(`eval-${candidateId}`, { candidate_id: candidateId });
      setWfState(res);
      await refreshCandidate();
    } catch (err) {
      setWfError(err instanceof ApiError ? err.message : 'Evaluation workflow failed.');
    } finally {
      setWfBusy(false);
    }
  };

  const handleHumanDecision = async (decision) => {
    setWfBusy(true);
    setWfError('');
    try {
      if (wfState?.thread_id?.startsWith('eval-') && wfState?.interrupted) {
        const res = await api.resumeWorkflowGate(wfState.thread_id, {
          graph_type: 'evaluation',
          decision,
        });
        setWfState(res);
      }
      await api.humanOverrideDecision(candidateId, {
        decision,
        reason: `HR decision recorded: ${decision}`,
      });
      await refreshCandidate();
    } catch (err) {
      setWfError(err instanceof ApiError ? err.message : 'Could not record human decision.');
    } finally {
      setWfBusy(false);
    }
  };

  return (
    <AppShell>
      <Link to={`/jobs/${candidate.job_id}`} className="text-sm text-slate hover:text-ink">← Back to job</Link>

      <div className="flex items-start justify-between gap-4 mt-3 mb-2">
        <div>
          <div className="flex items-center gap-3">
            <h1 className="font-display text-2xl font-semibold text-ink">{candidate.candidate_name}</h1>
            <StatusPill status={candidate.status} />
          </div>
          <p className="text-sm text-slate mt-1">{candidate.candidate_email}</p>
        </div>
        <ScoreBadge score={candidate.match_score} size="lg" />
      </div>

      <section className="bg-surface rounded-lg border border-border-soft px-5 mb-6 mt-6">
        <PipelineRail candidate={candidate} />
      </section>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 flex flex-col gap-5">
          <section className="bg-surface rounded-lg border border-border-soft p-5">
            <h2 className="text-xs uppercase tracking-wide font-medium text-slate mb-3">Screening result</h2>
            <p className="text-sm text-ink italic mb-4">"{candidate.recommendation}"</p>
            <div className="grid grid-cols-2 gap-4">
              <div>
                <h3 className="text-xs font-medium text-slate mb-2">Matched skills</h3>
                <SkillPills skills={candidate.matched_skills} tone="good" />
              </div>
              <div>
                <h3 className="text-xs font-medium text-slate mb-2">Missing skills</h3>
                <SkillPills skills={candidate.missing_skills} tone="bad" />
              </div>
            </div>
          </section>

          <section className="bg-surface rounded-lg border border-border-soft p-5">
            <h2 className="text-xs uppercase tracking-wide font-medium text-slate mb-4">Interview questions</h2>
            <div className="flex flex-col gap-5">
              {QUESTION_GROUPS.map((group) => {
                const qs = candidate.interview_questions?.[group.key];
                if (!qs || qs.length === 0) return null;
                return (
                  <div key={group.key}>
                    <h3 className="text-xs font-medium text-slate mb-2">{group.label}</h3>
                    <ol className="text-sm text-ink space-y-1.5 list-decimal list-inside">
                      {qs.map((q, i) => <li key={i}>{q}</li>)}
                    </ol>
                  </div>
                );
              })}
              {!candidate.interview_questions && (
                <p className="text-sm text-slate">Interview questions haven't been generated yet.</p>
              )}
            </div>
          </section>

          {hasEvaluation && (
            <section className="bg-surface rounded-lg border border-border-soft p-5">
              <h2 className="text-xs uppercase tracking-wide font-medium text-slate mb-3">Interview evaluation</h2>
              <div className="flex items-center gap-4 mb-3">
                <ScoreBadge score={candidate.average_interview_score} size="lg" />
                {candidate.next_step && (
                  <span
                    className="text-sm font-semibold px-3 py-1.5 rounded-md"
                    style={
                      candidate.next_step === 'Reject'
                        ? { color: 'var(--color-band-weak)', backgroundColor: 'var(--color-band-weak-bg)' }
                        : { color: 'var(--color-band-exceptional)', backgroundColor: 'var(--color-band-exceptional-bg)' }
                    }
                  >
                    Next: {candidate.next_step}
                  </span>
                )}
              </div>
              <p className="text-sm text-ink">{candidate.overall_recommendation}</p>
              {candidate.scheduling?.proposed_slot && (
                <p className="text-xs text-slate mt-2 font-mono">Proposed slot: {candidate.scheduling.proposed_slot}</p>
              )}
            </section>
          )}

          {!hasEvaluation && (
            <section className="bg-surface rounded-lg border border-border-soft p-5">
              <h2 className="text-xs uppercase tracking-wide font-medium text-slate mb-2">Interview evaluation</h2>
              <p className="text-sm text-slate">
                Not evaluated yet — this appears automatically once the candidate completes their AI interview.
              </p>
            </section>
          )}

          <PipelineLog candidateId={candidateId} />
        </div>

        <div className="lg:col-span-1 flex flex-col gap-5">
          <section className="bg-surface rounded-lg border border-border-soft p-5">
            <h2 className="text-xs uppercase tracking-wide font-medium text-slate mb-3">Candidate interview link</h2>
            <p className="text-sm text-slate mb-4">
              Send this link to the candidate. No login required — it opens a self-guided voice interview.
            </p>
            <CopyLinkButton candidateId={candidateId} />
          </section>

          <section className="bg-surface rounded-lg border border-border-soft p-5">
            <h2 className="text-xs uppercase tracking-wide font-medium text-slate mb-2">LangGraph HITL Workflow</h2>
            <p className="text-xs text-slate mb-3">
              Run stateful screening or evaluation graphs with human-in-the-loop approval gates.
            </p>
            {wfError && <p className="text-xs text-rose-600 mb-2">{wfError}</p>}

            <div className="flex flex-col gap-2">
              <Button variant="secondary" disabled={wfBusy} onClick={handleRunScreeningGraph} className="w-full text-xs">
                {wfBusy ? 'Running…' : 'Run LangGraph Screening'}
              </Button>
              {hasEvaluation && (
                <Button variant="secondary" disabled={wfBusy} onClick={handleRunEvalGraph} className="w-full text-xs">
                  Run Decision Support Graph
                </Button>
              )}
            </div>

            {wfState?.interrupted && wfState?.next_nodes?.includes('hr_review_gate') && (
              <div className="mt-3 p-3 rounded-lg bg-amber-50 border border-amber-200 text-xs">
                <p className="font-semibold text-amber-900 mb-2">Paused at HR Review Gate</p>
                <div className="flex gap-2">
                  <button
                    type="button"
                    disabled={wfBusy}
                    onClick={() => handleResumeGate(true)}
                    className="flex-1 py-1.5 rounded bg-emerald-600 text-white font-semibold"
                  >
                    Approve Interview
                  </button>
                  <button
                    type="button"
                    disabled={wfBusy}
                    onClick={() => handleResumeGate(false)}
                    className="flex-1 py-1.5 rounded bg-rose-600 text-white font-semibold"
                  >
                    Decline
                  </button>
                </div>
              </div>
            )}

            <div className="mt-4 pt-4 border-t border-border-soft">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-slate mb-2">
                Final Human Decision
              </p>
              <div className="grid grid-cols-3 gap-1.5">
                <button
                  type="button"
                  disabled={wfBusy}
                  onClick={() => handleHumanDecision('hire')}
                  className="py-1.5 rounded-md bg-emerald-50 text-emerald-800 border border-emerald-200 text-xs font-semibold hover:bg-emerald-100"
                >
                  Advance
                </button>
                <button
                  type="button"
                  disabled={wfBusy}
                  onClick={() => handleHumanDecision('hold')}
                  className="py-1.5 rounded-md bg-amber-50 text-amber-800 border border-amber-200 text-xs font-semibold hover:bg-amber-100"
                >
                  Hold
                </button>
                <button
                  type="button"
                  disabled={wfBusy}
                  onClick={() => handleHumanDecision('reject')}
                  className="py-1.5 rounded-md bg-rose-50 text-rose-800 border border-rose-200 text-xs font-semibold hover:bg-rose-100"
                >
                  Reject
                </button>
              </div>
            </div>
          </section>
        </div>
      </div>
    </AppShell>
  );
}
