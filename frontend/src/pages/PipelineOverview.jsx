import { useEffect, useState, useMemo } from 'react';
import { Link } from 'react-router-dom';
import {
  Search,
  Filter,
  Copy,
  Check,
  ExternalLink,
  Play,
  Briefcase,
  TrendingUp,
  Award,
  CheckCircle2,
  XCircle,
  Clock,
  ChevronDown,
  Layers,
  Sparkles,
  ArrowRight,
  User,
  SlidersHorizontal,
  Mail
} from 'lucide-react';
import { api, ApiError, INTERVIEW_LINK_HOST } from '../lib/api';
import AppShell from '../components/AppShell';
import Loading from '../components/Loading';
import EmptyState from '../components/EmptyState';
import ErrorBanner from '../components/ErrorBanner';
import ScoreBadge from '../components/ScoreBadge';

const STAGES = [
  {
    key: 'screened',
    label: 'Screened',
    agent: 'Agent 2',
    desc: 'Semantic resume match',
    accent: '#475569',
    badgeBg: '#f1f5f9',
    badgeText: '#334155',
  },
  {
    key: 'interview_ready',
    label: 'Interview Ready',
    agent: 'Agent 3 & 4',
    desc: 'Questions & voice link ready',
    accent: '#d97706',
    badgeBg: '#fef3c7',
    badgeText: '#92400e',
  },
  {
    key: 'evaluated',
    label: 'AI Evaluated',
    agent: 'Agent 5 & 6',
    desc: 'Voice answers rubric scored',
    accent: '#2563eb',
    badgeBg: '#dbeafe',
    badgeText: '#1e40af',
  },
  {
    key: 'advanced',
    label: 'Advanced',
    agent: 'Agent 7',
    desc: 'Progressed / scheduled',
    accent: '#059669',
    badgeBg: '#d1fae5',
    badgeText: '#065f46',
  },
  {
    key: 'rejected',
    label: 'Rejected',
    agent: 'Agent 7',
    desc: 'Disqualified / closed out',
    accent: '#dc2626',
    badgeBg: '#fee2e2',
    badgeText: '#991b1b',
  },
];

function getCandidateStage(candidate) {
  const status = (candidate.status || '').toLowerCase();
  const nextStep = (candidate.next_step || '').toLowerCase();

  if (status === 'rejected' || nextStep === 'reject') return 'rejected';
  if (status === 'advanced' || (candidate.next_step && nextStep !== 'reject')) return 'advanced';
  if (
    status === 'evaluated' ||
    (candidate.average_interview_score !== undefined && candidate.average_interview_score !== null)
  ) {
    return 'evaluated';
  }
  if (
    status === 'interview_ready' ||
    status === 'shortlisted' ||
    (candidate.interview_questions && (!candidate.qa_pairs || candidate.qa_pairs.length === 0))
  ) {
    return 'interview_ready';
  }
  return 'screened';
}

function CandidateCard({ candidate, onMoveStage, onSimulateEvaluation }) {
  const [copied, setCopied] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const [evaluating, setEvaluating] = useState(false);

  const interviewLink = `${INTERVIEW_LINK_HOST}/interview/${candidate._id}`;
  const currentStage = getCandidateStage(candidate);

  const handleCopyLink = async (e) => {
    e.preventDefault();
    e.stopPropagation();
    try {
      await navigator.clipboard.writeText(interviewLink);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      window.prompt('Candidate interview link:', interviewLink);
    }
  };

  const handleSimulate = async (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (evaluating) return;
    setEvaluating(true);
    try {
      await onSimulateEvaluation(candidate);
    } finally {
      setEvaluating(false);
    }
  };

  // Avatar initials
  const initials = (candidate.candidate_name || 'C')
    .split(' ')
    .filter(Boolean)
    .map((n) => n[0])
    .slice(0, 2)
    .join('')
    .toUpperCase();

  const isEvaluated =
    candidate.average_interview_score !== undefined && candidate.average_interview_score !== null;

  return (
    <div className="group relative bg-white rounded-xl border border-border-soft p-3.5 shadow-sm hover:shadow-md hover:border-slate/40 transition-all duration-200 flex flex-col gap-2.5">
      {/* Top Header: Candidate Name, Job, Score */}
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-center gap-2.5 min-w-0">
          <div className="w-8 h-8 rounded-lg bg-rail/10 text-rail font-display font-semibold text-xs flex items-center justify-center shrink-0">
            {initials || 'C'}
          </div>
          <div className="min-w-0">
            <Link
              to={`/candidates/${candidate._id}`}
              className="font-semibold text-sm text-ink hover:text-rail transition-colors block leading-tight truncate"
              title={candidate.candidate_name}
            >
              {candidate.candidate_name}
            </Link>
            <p className="text-[11px] text-slate flex items-center gap-1 mt-0.5 leading-tight truncate" title={candidate.job_title}>
              <Briefcase size={11} className="shrink-0 text-slate/70" />
              <span className="truncate">{candidate.job_title || 'General Opening'}</span>
            </p>
          </div>
        </div>

        <div className="shrink-0 flex flex-col items-end">
          <ScoreBadge score={candidate.match_score} size="sm" showLabel={false} />
          <span className="text-[9px] text-slate/70 font-mono mt-0.5">match</span>
        </div>
      </div>

      {/* Skills Chips */}
      {candidate.matched_skills && candidate.matched_skills.length > 0 && (
        <div className="flex flex-wrap gap-1">
          {candidate.matched_skills.slice(0, 3).map((s) => (
            <span
              key={s}
              className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-paper text-slate border border-border-soft/80 truncate max-w-[140px]"
              title={s}
            >
              {s}
            </span>
          ))}
          {candidate.matched_skills.length > 3 && (
            <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-paper text-slate/80 font-medium">
              +{candidate.matched_skills.length - 3}
            </span>
          )}
        </div>
      )}

      {/* AI Evaluation Score if present */}
      {isEvaluated && (
        <div className="p-2 rounded-lg bg-blue-50/80 border border-blue-100 flex items-center justify-between text-xs">
          <span className="text-blue-900 font-medium flex items-center gap-1.5 text-[11px]">
            <Award size={13} className="text-blue-600" />
            Interview Score
          </span>
          <span className="font-mono font-bold text-blue-700 text-xs">
            {Math.round(candidate.average_interview_score)}/100
          </span>
        </div>
      )}

      {/* Next Step / Status Callout */}
      {candidate.next_step && (
        <div>
          <span
            className="text-[11px] font-medium px-2 py-0.5 rounded-full inline-flex items-center gap-1"
            style={
              candidate.next_step === 'Reject'
                ? { color: 'var(--color-band-weak)', backgroundColor: 'var(--color-band-weak-bg)' }
                : { color: 'var(--color-band-exceptional)', backgroundColor: 'var(--color-band-exceptional-bg)' }
            }
          >
            {candidate.next_step === 'Reject' ? <XCircle size={11} /> : <CheckCircle2 size={11} />}
            <span className="truncate max-w-[180px]">{candidate.next_step}</span>
          </span>
        </div>
      )}

      {/* Footer Action Controls */}
      <div className="pt-2 border-t border-border-soft/70 flex items-center justify-between gap-1 text-xs">
        <div className="flex items-center gap-1 flex-wrap">
          {/* Copy Link Button */}
          <button
            type="button"
            onClick={handleCopyLink}
            title="Copy candidate's unique interview URL"
            className="px-2 py-1 rounded bg-paper hover:bg-slate/10 text-slate hover:text-ink transition flex items-center gap-1 text-[11px] font-medium"
          >
            {copied ? <Check size={11} className="text-emerald-600" /> : <Copy size={11} />}
            <span>{copied ? 'Copied' : 'Link'}</span>
          </button>

          {/* Test / Voice Room */}
          <a
            href={interviewLink}
            target="_blank"
            rel="noreferrer"
            title="Open candidate AI voice interview room in a new tab"
            className="px-2 py-1 rounded bg-rail/10 hover:bg-rail/20 text-rail transition flex items-center gap-1 text-[11px] font-medium"
          >
            <Play size={10} className="fill-rail text-rail" />
            <span>Room</span>
          </a>

          {/* Fast-Track AI Eval Button (if not yet evaluated) */}
          {!isEvaluated && (
            <button
              type="button"
              onClick={handleSimulate}
              disabled={evaluating}
              title="Fast-track: evaluate sample responses with Agent 5 & schedule with Agent 7"
              className="px-1.5 py-1 rounded bg-blue-50 hover:bg-blue-100 text-blue-700 transition flex items-center gap-1 text-[11px] font-medium"
            >
              <Sparkles size={11} className="text-blue-600" />
              <span>{evaluating ? 'Eval…' : 'AI Eval'}</span>
            </button>
          )}
        </div>

        {/* Move Stage Dropdown */}
        <div className="relative shrink-0">
          <button
            type="button"
            onClick={() => setMenuOpen(!menuOpen)}
            className="flex items-center gap-1 px-2 py-1 rounded bg-paper hover:bg-slate/10 text-[11px] font-medium text-slate hover:text-ink transition"
          >
            <span>Move</span>
            <ChevronDown size={11} />
          </button>

          {menuOpen && (
            <>
              <div className="fixed inset-0 z-40" onClick={() => setMenuOpen(false)} />
              <div className="absolute right-0 bottom-full mb-1.5 w-44 bg-white rounded-xl shadow-xl border border-border-soft p-1.5 z-50 flex flex-col gap-0.5 text-xs">
                <div className="px-2 py-1 text-[10px] font-semibold uppercase text-slate/70 tracking-wider">
                  Move to Stage:
                </div>
                {STAGES.map((s) => (
                  <button
                    key={s.key}
                    type="button"
                    disabled={s.key === currentStage}
                    onClick={() => {
                      setMenuOpen(false);
                      onMoveStage(candidate._id, s.key);
                    }}
                    className={`flex items-center justify-between px-2.5 py-1.5 rounded-lg text-left transition ${
                      s.key === currentStage
                        ? 'bg-paper text-slate/40 cursor-default'
                        : 'hover:bg-paper text-ink'
                    }`}
                  >
                    <span>{s.label}</span>
                    <span className="w-2 h-2 rounded-full" style={{ backgroundColor: s.accent }} />
                  </button>
                ))}
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}

export default function PipelineOverview() {
  const [candidates, setCandidates] = useState(null);
  const [jobs, setJobs] = useState([]);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  // Filters
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedJob, setSelectedJob] = useState('ALL');
  const [scoreFilter, setScoreFilter] = useState('ALL');
  const [sortBy, setSortBy] = useState('score_desc');
  const [viewMode, setViewMode] = useState('kanban'); // 'kanban' | 'list'

  const loadPipeline = () => {
    api
      .listAllCandidatesWithJobs()
      .then((data) => {
        setCandidates(data.candidates || []);
        setJobs(data.jobs || []);
      })
      .catch((err) => {
        setError(err instanceof ApiError ? err.message : 'Could not load pipeline data.');
      });
  };

  useEffect(() => {
    loadPipeline();
  }, []);

  // Quick Move Candidate Stage Handler
  const handleMoveStage = async (candidateId, newStatus) => {
    // Optimistic UI update
    setCandidates((prev) =>
      prev.map((c) => (c._id === candidateId ? { ...c, status: newStatus } : c))
    );

    try {
      await api.updateCandidateStatus(candidateId, newStatus);
      const stageName = STAGES.find((s) => s.key === newStatus)?.label || newStatus;
      setNotice(`Candidate moved to "${stageName}".`);
      setTimeout(() => setNotice(''), 3000);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to update candidate status.');
      loadPipeline(); // Rollback
    }
  };

  // Fast-track / Simulate AI Evaluation (Agent 5 + Agent 7)
  const handleSimulateEvaluation = async (candidate) => {
    try {
      const qaPairs = [
        {
          question: 'Can you describe your experience with core backend architectures and APIs?',
          answer_text:
            'I have built and maintained scalable RESTful web APIs using Python, Flask, and microservices architecture. I implement clean separation of concerns, structured validation, and token authentication.',
          answer_type: 'speech',
        },
        {
          question: 'How do you approach team code review disagreements or priority shifts?',
          answer_text:
            'I focus on objective trade-offs, benchmarks, and team guidelines. During priority changes, I quickly re-estimate tasks and communicate blockers proactively.',
          answer_type: 'speech',
        },
      ];

      const res = await api.completeInterview(candidate._id, { qa_pairs: qaPairs });
      setNotice(
        `Agent 5 evaluated answers (${Math.round(res.average_interview_score)}/100). Advisory next step: ${res.advisory_next_step || res.next_step || 'Pending HR Review'}.`
      );
      setTimeout(() => setNotice(''), 5000);
      loadPipeline();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'AI Evaluation simulation failed.');
    }
  };

  // Filtered & Sorted Candidates
  const filteredCandidates = useMemo(() => {
    if (!candidates) return [];

    return candidates
      .filter((c) => {
        if (selectedJob !== 'ALL' && c.job_id !== selectedJob) return false;

        if (scoreFilter === 'HIGH' && (c.match_score || 0) < 80) return false;
        if (scoreFilter === 'MID' && ((c.match_score || 0) < 60 || (c.match_score || 0) >= 80)) return false;
        if (scoreFilter === 'LOW' && (c.match_score || 0) >= 60) return false;

        if (searchQuery.trim()) {
          const q = searchQuery.toLowerCase();
          const matchName = (c.candidate_name || '').toLowerCase().includes(q);
          const matchEmail = (c.candidate_email || '').toLowerCase().includes(q);
          const matchJob = (c.job_title || '').toLowerCase().includes(q);
          const matchSkills = (c.matched_skills || []).some((s) => s.toLowerCase().includes(q));
          return matchName || matchEmail || matchJob || matchSkills;
        }

        return true;
      })
      .sort((a, b) => {
        if (sortBy === 'score_desc') return (b.match_score || 0) - (a.match_score || 0);
        if (sortBy === 'score_asc') return (a.match_score || 0) - (b.match_score || 0);
        if (sortBy === 'eval_desc') return (b.average_interview_score || 0) - (a.average_interview_score || 0);
        if (sortBy === 'name') return (a.candidate_name || '').localeCompare(b.candidate_name || '');
        return new Date(b.created_at || 0) - new Date(a.created_at || 0);
      });
  }, [candidates, selectedJob, scoreFilter, searchQuery, sortBy]);

  // Overall Statistics
  const stats = useMemo(() => {
    if (!candidates || candidates.length === 0) {
      return { total: 0, avgMatch: 0, evaluatedCount: 0, advancedCount: 0, passRate: 0 };
    }
    const total = candidates.length;
    const scores = candidates.map((c) => c.match_score).filter((s) => typeof s === 'number');
    const avgMatch = scores.length > 0 ? Math.round(scores.reduce((a, b) => a + b, 0) / scores.length) : 0;

    const evaluated = candidates.filter(
      (c) => c.status === 'evaluated' || c.average_interview_score !== undefined
    );
    const advanced = candidates.filter(
      (c) => c.status === 'advanced' || (c.next_step && c.next_step !== 'Reject')
    );

    const passRate = evaluated.length > 0 ? Math.round((advanced.length / evaluated.length) * 100) : 0;

    return {
      total,
      avgMatch,
      evaluatedCount: evaluated.length,
      advancedCount: advanced.length,
      passRate,
    };
  }, [candidates]);

  return (
    <AppShell fullWidth={true}>
      {/* Top Header & View Toggle */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 mb-5">
        <div>
          <h1 className="font-display text-2xl font-bold text-ink tracking-tight flex items-center gap-2.5">
            <Layers className="text-rail" size={24} />
            Hiring Pipeline
          </h1>
          <p className="text-sm text-slate mt-0.5">
            Real-time multi-agent recruitment orchestration across all active job openings.
          </p>
        </div>

        {/* View Toggle */}
        <div className="flex items-center gap-2 self-start md:self-auto">
          <div className="bg-paper p-1 rounded-xl border border-border-soft flex items-center gap-1 text-xs font-medium shadow-sm">
            <button
              type="button"
              onClick={() => setViewMode('kanban')}
              className={`px-3 py-1.5 rounded-lg transition ${
                viewMode === 'kanban' ? 'bg-white shadow-sm text-ink font-semibold' : 'text-slate hover:text-ink'
              }`}
            >
              Kanban Board
            </button>
            <button
              type="button"
              onClick={() => setViewMode('list')}
              className={`px-3 py-1.5 rounded-lg transition ${
                viewMode === 'list' ? 'bg-white shadow-sm text-ink font-semibold' : 'text-slate hover:text-ink'
              }`}
            >
              List View
            </button>
          </div>
        </div>
      </div>

      {/* KPI Stats Ribbon */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3.5 mb-5">
        <div className="bg-white/80 backdrop-blur-sm rounded-xl border border-border-soft p-3.5 shadow-sm">
          <div className="flex items-center justify-between text-slate text-xs font-medium mb-1">
            <span>Candidates In Pipeline</span>
            <User size={15} className="text-slate/60" />
          </div>
          <div className="flex items-baseline gap-2">
            <span className="font-display text-2xl font-bold text-ink">{stats.total}</span>
            <span className="text-xs text-slate font-mono">across {jobs.length} jobs</span>
          </div>
        </div>

        <div className="bg-white/80 backdrop-blur-sm rounded-xl border border-border-soft p-3.5 shadow-sm">
          <div className="flex items-center justify-between text-slate text-xs font-medium mb-1">
            <span>Average Match Score</span>
            <TrendingUp size={15} className="text-emerald-600" />
          </div>
          <div className="flex items-baseline gap-2">
            <span className="font-display text-2xl font-bold text-ink">{stats.avgMatch}%</span>
            <span className="text-xs text-emerald-700 bg-emerald-50 px-1.5 py-0.5 rounded font-mono">
              Agent 2 Screener
            </span>
          </div>
        </div>

        <div className="bg-white/80 backdrop-blur-sm rounded-xl border border-border-soft p-3.5 shadow-sm">
          <div className="flex items-center justify-between text-slate text-xs font-medium mb-1">
            <span>AI Voice Interviews</span>
            <Play size={15} className="text-blue-600" />
          </div>
          <div className="flex items-baseline gap-2">
            <span className="font-display text-2xl font-bold text-ink">{stats.evaluatedCount}</span>
            <span className="text-xs text-slate font-mono">evaluated (Agent 5)</span>
          </div>
        </div>

        <div className="bg-white/80 backdrop-blur-sm rounded-xl border border-border-soft p-3.5 shadow-sm">
          <div className="flex items-center justify-between text-slate text-xs font-medium mb-1">
            <span>Advancement Pass Rate</span>
            <CheckCircle2 size={15} className="text-emerald-600" />
          </div>
          <div className="flex items-baseline gap-2">
            <span className="font-display text-2xl font-bold text-ink">{stats.passRate}%</span>
            <span className="text-xs text-slate font-mono">{stats.advancedCount} advanced</span>
          </div>
        </div>
      </div>

      {/* Filter & Search Bar */}
      <div className="bg-white/90 backdrop-blur-sm rounded-xl border border-border-soft p-3 mb-5 shadow-sm flex flex-col md:flex-row items-center gap-3">
        {/* Search Input */}
        <div className="relative flex-1 w-full">
          <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate/70" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search candidate name, email, or skill..."
            className="w-full pl-9 pr-3 py-2 text-xs rounded-lg border border-border-soft bg-paper/60 focus:bg-white focus:outline-none focus:ring-1 focus:ring-rail"
          />
        </div>

        {/* Filter Dropdowns */}
        <div className="flex items-center gap-2 w-full md:w-auto overflow-x-auto pb-1 md:pb-0 scrollbar-thin">
          <select
            value={selectedJob}
            onChange={(e) => setSelectedJob(e.target.value)}
            className="text-xs py-2 px-3 rounded-lg border border-border-soft bg-paper text-ink focus:outline-none shrink-0"
          >
            <option value="ALL">All Jobs ({jobs.length})</option>
            {jobs.map((j) => (
              <option key={j._id} value={j._id}>
                {j.job_title}
              </option>
            ))}
          </select>

          <select
            value={scoreFilter}
            onChange={(e) => setScoreFilter(e.target.value)}
            className="text-xs py-2 px-3 rounded-lg border border-border-soft bg-paper text-ink focus:outline-none shrink-0"
          >
            <option value="ALL">All Match Scores</option>
            <option value="HIGH">80%+ Exceptional Match</option>
            <option value="MID">60% - 79% Qualified</option>
            <option value="LOW">&lt; 60% Under Threshold</option>
          </select>

          <select
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value)}
            className="text-xs py-2 px-3 rounded-lg border border-border-soft bg-paper text-ink focus:outline-none shrink-0"
          >
            <option value="score_desc">Highest Match Score</option>
            <option value="eval_desc">Highest Interview Score</option>
            <option value="name">Candidate Name (A-Z)</option>
            <option value="recent">Most Recently Added</option>
          </select>
        </div>
      </div>

      {/* Notifications */}
      <ErrorBanner message={error} />
      {notice && (
        <div className="mb-4 px-4 py-2.5 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs font-medium flex items-center gap-2">
          <CheckCircle2 size={14} className="text-emerald-600 shrink-0" />
          <span>{notice}</span>
        </div>
      )}

      {/* Loading & Empty States */}
      {candidates === null && !error && <Loading label="Loading multi-agent pipeline…" />}

      {candidates && candidates.length === 0 && (
        <EmptyState
          title="No candidates in the pipeline"
          description="Screen a resume against any job opening to launch Agent 2 and enter candidates into the pipeline."
        />
      )}

      {/* MAIN VIEW: KANBAN BOARD WITH HORIZONTAL TRACK & MIN-WIDTH */}
      {candidates && candidates.length > 0 && viewMode === 'kanban' && (
        <div className="flex gap-4 overflow-x-auto pb-6 pt-1 items-start min-h-[560px] scrollbar-thin">
          {STAGES.map((col) => {
            const colCandidates = filteredCandidates.filter((c) => getCandidateStage(c) === col.key);

            return (
              <div
                key={col.key}
                className="w-[300px] min-w-[300px] max-w-[300px] bg-paper/60 backdrop-blur-sm rounded-2xl border border-border-soft/80 p-3 flex flex-col shrink-0 shadow-sm"
              >
                {/* Column Header */}
                <div className="mb-3 px-1">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: col.accent }} />
                      <h2 className="font-display font-semibold text-sm text-ink">{col.label}</h2>
                    </div>
                    <span
                      className="text-xs font-mono font-semibold px-2 py-0.5 rounded-full"
                      style={{ backgroundColor: col.badgeBg, color: col.badgeText }}
                    >
                      {colCandidates.length}
                    </span>
                  </div>
                  <div className="flex items-center justify-between text-[11px] text-slate/80 mt-1">
                    <span className="font-mono font-medium">{col.agent}</span>
                    <span className="text-[10px] text-slate/70 truncate">{col.desc}</span>
                  </div>
                </div>

                {/* Candidate Cards Stream with internal scroll */}
                <div className="flex flex-col gap-2.5 flex-1 overflow-y-auto max-h-[calc(100vh-340px)] pr-1 scrollbar-thin">
                  {colCandidates.length === 0 ? (
                    <div className="rounded-xl border border-dashed border-border-soft/80 flex flex-col items-center justify-center p-8 text-center text-slate">
                      <Clock size={18} className="text-slate/40 mb-1.5" />
                      <p className="text-xs font-medium text-slate/70">No candidates</p>
                      <p className="text-[10px] text-slate/50 mt-0.5">Move or screen candidate</p>
                    </div>
                  ) : (
                    colCandidates.map((c) => (
                      <CandidateCard
                        key={c._id}
                        candidate={c}
                        onMoveStage={handleMoveStage}
                        onSimulateEvaluation={handleSimulateEvaluation}
                      />
                    ))
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* ALTERNATIVE VIEW: LIST VIEW */}
      {candidates && candidates.length > 0 && viewMode === 'list' && (
        <div className="bg-white rounded-xl border border-border-soft overflow-hidden shadow-sm">
          <div className="overflow-x-auto scrollbar-thin">
            <table className="w-full text-left text-xs">
              <thead className="bg-paper border-b border-border-soft text-slate font-medium">
                <tr>
                  <th className="py-3 px-4">Candidate</th>
                  <th className="py-3 px-4">Job Role</th>
                  <th className="py-3 px-4">Stage</th>
                  <th className="py-3 px-4">Match Score</th>
                  <th className="py-3 px-4">Interview Score</th>
                  <th className="py-3 px-4">Next Step</th>
                  <th className="py-3 px-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border-soft">
                {filteredCandidates.map((c) => {
                  const stage = STAGES.find((s) => s.key === getCandidateStage(c));
                  const interviewLink = `${INTERVIEW_LINK_HOST}/interview/${c._id}`;

                  return (
                    <tr key={c._id} className="hover:bg-paper/50 transition">
                      <td className="py-3 px-4">
                        <Link to={`/candidates/${c._id}`} className="font-semibold text-ink hover:text-rail">
                          {c.candidate_name}
                        </Link>
                        <p className="text-[11px] text-slate">{c.candidate_email}</p>
                      </td>
                      <td className="py-3 px-4 text-slate">{c.job_title || '—'}</td>
                      <td className="py-3 px-4">
                        <span
                          className="px-2.5 py-1 rounded-full text-[11px] font-medium"
                          style={{ backgroundColor: stage?.badgeBg, color: stage?.badgeText }}
                        >
                          {stage?.label}
                        </span>
                      </td>
                      <td className="py-3 px-4">
                        <ScoreBadge score={c.match_score} size="sm" showLabel={false} />
                      </td>
                      <td className="py-3 px-4">
                        {c.average_interview_score != null ? (
                          <span className="font-mono font-semibold text-blue-700">
                            {Math.round(c.average_interview_score)}/100
                          </span>
                        ) : (
                          <span className="text-slate/60">—</span>
                        )}
                      </td>
                      <td className="py-3 px-4">
                        {c.next_step ? (
                          <span className="font-medium text-slate">{c.next_step}</span>
                        ) : (
                          <span className="text-slate/50">—</span>
                        )}
                      </td>
                      <td className="py-3 px-4 text-right">
                        <div className="flex items-center justify-end gap-2">
                          <a
                            href={interviewLink}
                            target="_blank"
                            rel="noreferrer"
                            className="p-1.5 rounded text-slate hover:text-rail hover:bg-paper transition"
                            title="Open interview room"
                          >
                            <Play size={13} />
                          </a>
                          <Link
                            to={`/candidates/${c._id}`}
                            className="p-1.5 rounded text-slate hover:text-ink hover:bg-paper transition"
                            title="View dossier"
                          >
                            <ExternalLink size={13} />
                          </Link>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </AppShell>
  );
}