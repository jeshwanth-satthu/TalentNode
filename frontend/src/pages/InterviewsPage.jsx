import { useEffect, useState } from 'react';
import { CalendarClock, Mail, Send, Bell, MessageSquarePlus, CheckCircle2 } from 'lucide-react';
import { api, ApiError } from '../lib/api';
import AppShell from '../components/AppShell';
import Loading from '../components/Loading';
import ErrorBanner from '../components/ErrorBanner';
import StatusPill from '../components/StatusPill';
import { Button, Input, Label } from '../components/Field';

export default function InterviewsPage() {
  const [tab, setTab] = useState('interviews');
  const [interviews, setInterviews] = useState([]);
  const [candidates, setCandidates] = useState([]);
  const [emails, setEmails] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  // Schedule form
  const [candId, setCandId] = useState('');
  const [mode, setMode] = useState('ai_voice');
  const [scheduledAt, setScheduledAt] = useState('');
  const [interviewer, setInterviewer] = useState('');

  // Feedback modal/inline state
  const [activeFeedbackId, setActiveFeedbackId] = useState(null);
  const [fbScores, setFbScores] = useState({ technical_score: 8, communication_score: 8, problem_solving_score: 8, comments: '', recommendation: 'advance' });
  const [summaries, setSummaries] = useState({});

  const loadData = async () => {
    setLoading(true);
    try {
      const [ivRes, cRes, emRes] = await Promise.all([
        api.listInterviews(),
        api.listAllCandidates(),
        api.listEmails(),
      ]);
      setInterviews(ivRes.interviews || []);
      setCandidates(cRes.candidates || []);
      setEmails(emRes.emails || []);
      if (cRes.candidates?.length && !candId) {
        setCandId(cRes.candidates[0]._id);
      }
      setError('');
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to load interview management data.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleSchedule = async (e) => {
    e.preventDefault();
    if (!candId) return;
    try {
      await api.scheduleInterview({
        candidate_id: candId,
        mode,
        scheduled_at: scheduledAt || new Date().toISOString(),
        interviewer_names: interviewer ? [interviewer] : [],
      });
      setNotice('Interview scheduled and candidate notified.');
      setInterviewer('');
      loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not schedule interview.');
    }
  };

  const handleSendReminder = async (id) => {
    try {
      await api.sendInterviewReminder(id);
      setNotice('Interview reminder queued.');
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to send reminder.');
    }
  };

  const handleSubmitFeedback = async (e, ivId) => {
    e.preventDefault();
    try {
      await api.submitInterviewFeedback(ivId, fbScores);
      setActiveFeedbackId(null);
      setNotice('Interviewer feedback submitted.');
      loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to submit feedback.');
    }
  };

  const handleSummarize = async (ivId) => {
    try {
      const res = await api.summarizeInterviewFeedback(ivId);
      setSummaries((prev) => ({ ...prev, [ivId]: res.summary }));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not summarize feedback.');
    }
  };

  const handleApproveEmail = async (emailId) => {
    try {
      await api.approveAndSendEmail(emailId);
      setNotice('Email authorized and sent.');
      loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not send email.');
    }
  };

  return (
    <AppShell>
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-6">
        <div>
          <h1 className="font-display text-2xl font-semibold text-ink">Interview & Communication Hub</h1>
          <p className="text-sm text-slate mt-1">
            Schedule AI or human interviews, collect structured feedback, and authorize candidate emails.
          </p>
        </div>

        <div className="flex gap-2 bg-surface p-1 rounded-xl border border-border-soft">
          <button
            onClick={() => setTab('interviews')}
            className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold flex items-center gap-1.5 ${
              tab === 'interviews' ? 'bg-rail text-white' : 'text-slate hover:text-ink'
            }`}
          >
            <CalendarClock size={14} /> Interviews ({interviews.length})
          </button>
          <button
            onClick={() => setTab('emails')}
            className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold flex items-center gap-1.5 ${
              tab === 'emails' ? 'bg-rail text-white' : 'text-slate hover:text-ink'
            }`}
          >
            <Mail size={14} /> Email Logs & Drafts ({emails.length})
          </button>
        </div>
      </div>

      <ErrorBanner message={error} />
      {notice && (
        <div className="mb-4 px-4 py-2.5 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs flex items-center gap-2">
          <CheckCircle2 size={15} /> {notice}
        </div>
      )}

      {loading ? (
        <Loading label="Loading interviews…" />
      ) : tab === 'interviews' ? (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          {/* Schedule Card */}
          <form onSubmit={handleSchedule} className="lg:col-span-4 bg-surface rounded-xl border border-border-soft p-5 flex flex-col gap-3.5 h-fit">
            <h2 className="font-display font-semibold text-ink text-base">Schedule Interview</h2>
            <div>
              <Label>Candidate</Label>
              <select
                value={candId}
                onChange={(e) => setCandId(e.target.value)}
                className="w-full rounded-lg border border-border-soft bg-paper px-3 py-2 text-sm text-ink"
              >
                {candidates.map((c) => (
                  <option key={c._id} value={c._id}>
                    {c.candidate_name} ({c.job_title})
                  </option>
                ))}
              </select>
            </div>
            <div>
              <Label>Mode</Label>
              <select
                value={mode}
                onChange={(e) => setMode(e.target.value)}
                className="w-full rounded-lg border border-border-soft bg-paper px-3 py-2 text-sm text-ink"
              >
                <option value="ai_voice">AI Voice Interview (Agent 6)</option>
                <option value="human">Human Technical Interview</option>
                <option value="panel">Hiring Panel</option>
              </select>
            </div>
            <div>
              <Label>Date & Time</Label>
              <Input type="datetime-local" value={scheduledAt} onChange={(e) => setScheduledAt(e.target.value)} />
            </div>
            <div>
              <Label>Assigned Interviewer (optional)</Label>
              <Input value={interviewer} onChange={(e) => setInterviewer(e.target.value)} placeholder="e.g. Alex Hiring Manager" />
            </div>
            <Button type="submit" className="w-full mt-1">Schedule Interview</Button>
          </form>

          {/* Interview List */}
          <div className="lg:col-span-8 flex flex-col gap-4">
            {interviews.map((iv) => (
              <div key={iv._id} className="bg-surface rounded-xl border border-border-soft p-5">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <h3 className="font-display font-semibold text-ink">{iv.candidate_name}</h3>
                      <StatusPill status={iv.status} />
                      <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-paper text-slate border border-border-soft">
                        {iv.mode}
                      </span>
                    </div>
                    <p className="text-xs text-slate mt-1">
                      {iv.job_title} · {iv.candidate_email}
                      {iv.interviewer_names?.length > 0 && ` · Interviewer: ${iv.interviewer_names.join(', ')}`}
                    </p>
                  </div>

                  <div className="flex items-center gap-2">
                    <button
                      onClick={() => handleSendReminder(iv._id)}
                      className="px-2.5 py-1.5 rounded-lg border border-border-soft text-xs font-medium text-slate hover:text-ink flex items-center gap-1"
                    >
                      <Bell size={13} /> Remind
                    </button>
                    <button
                      onClick={() => setActiveFeedbackId(activeFeedbackId === iv._id ? null : iv._id)}
                      className="px-2.5 py-1.5 rounded-lg border border-border-soft text-xs font-medium text-rail hover:bg-rail/5 flex items-center gap-1"
                    >
                      <MessageSquarePlus size={13} /> Add Feedback
                    </button>
                    <button
                      onClick={() => handleSummarize(iv._id)}
                      className="px-2.5 py-1.5 rounded-lg bg-paper text-xs font-medium text-ink border border-border-soft"
                    >
                      Summarize
                    </button>
                  </div>
                </div>

                {summaries[iv._id] && (
                  <p className="mt-3 text-xs bg-indigo-50 border border-indigo-200 text-indigo-900 rounded-lg p-3">
                    {summaries[iv._id]}
                  </p>
                )}

                {activeFeedbackId === iv._id && (
                  <form onSubmit={(e) => handleSubmitFeedback(e, iv._id)} className="mt-4 pt-4 border-t border-border-soft grid grid-cols-1 sm:grid-cols-3 gap-3">
                    <div>
                      <Label>Technical (1-10)</Label>
                      <Input type="number" min={1} max={10} value={fbScores.technical_score} onChange={(e) => setFbScores({ ...fbScores, technical_score: e.target.value })} />
                    </div>
                    <div>
                      <Label>Communication (1-10)</Label>
                      <Input type="number" min={1} max={10} value={fbScores.communication_score} onChange={(e) => setFbScores({ ...fbScores, communication_score: e.target.value })} />
                    </div>
                    <div>
                      <Label>Problem Solving (1-10)</Label>
                      <Input type="number" min={1} max={10} value={fbScores.problem_solving_score} onChange={(e) => setFbScores({ ...fbScores, problem_solving_score: e.target.value })} />
                    </div>
                    <div className="sm:col-span-2">
                      <Label>Comments</Label>
                      <Input value={fbScores.comments} onChange={(e) => setFbScores({ ...fbScores, comments: e.target.value })} placeholder="Strengths, concerns, hiring signal…" />
                    </div>
                    <div>
                      <Label>Recommendation</Label>
                      <select
                        value={fbScores.recommendation}
                        onChange={(e) => setFbScores({ ...fbScores, recommendation: e.target.value })}
                        className="w-full rounded-lg border border-border-soft bg-paper px-3 py-2 text-sm text-ink"
                      >
                        <option value="advance">Advance</option>
                        <option value="hold">Hold</option>
                        <option value="reject">Reject</option>
                      </select>
                    </div>
                    <div className="sm:col-span-3 flex justify-end">
                      <Button type="submit">Save Interview Feedback</Button>
                    </div>
                  </form>
                )}
              </div>
            ))}
          </div>
        </div>
      ) : (
        <div className="bg-surface rounded-xl border border-border-soft overflow-hidden">
          {emails.length === 0 ? (
            <p className="p-8 text-sm text-slate text-center">No email drafts or logs yet.</p>
          ) : (
            <div className="divide-y divide-border-soft">
              {emails.map((em) => (
                <div key={em._id} className="p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-sm text-ink">{em.subject}</span>
                      <StatusPill status={em.status === 'sent' ? 'advanced' : 'screened'} />
                    </div>
                    <p className="text-xs text-slate mt-0.5">To: {em.recipient} · Type: {em.template_type}</p>
                    <p className="text-xs text-slate mt-1 line-clamp-2">{em.body}</p>
                  </div>
                  {em.status !== 'sent' && (
                    <Button onClick={() => handleApproveEmail(em._id)} className="shrink-0 flex items-center gap-1.5">
                      <Send size={13} /> Approve & Send
                    </Button>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </AppShell>
  );
}

