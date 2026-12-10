import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Mic,
  Volume2,
  Clock,
  Sparkles,
  LogOut,
  ExternalLink,
  Copy,
  Check,
  CheckCircle2,
  AlertCircle,
  Briefcase,
  Building2,
  User,
  ShieldCheck,
  Headphones,
  Radio,
  FileCheck2,
  XCircle,
  Ban,
  Hourglass,
  Trophy,
  Upload,
  FileText,
} from 'lucide-react';
import { api, ApiError, INTERVIEW_LINK_HOST } from '../lib/api';
import { useAuth } from '../context/AuthContext';
import ScoreBadge from '../components/ScoreBadge';
import StatusPill from '../components/StatusPill';
import Loading from '../components/Loading';
import ErrorBanner from '../components/ErrorBanner';

export default function CandidatePortal() {
  const { candidate: authCandidate, logout } = useAuth();
  const navigate = useNavigate();
  const [profile, setProfile] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [copied, setCopied] = useState(false);
  const [openJobs, setOpenJobs] = useState([]);
  const [selectedJobId, setSelectedJobId] = useState('');
  const [resumeFile, setResumeFile] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState('');

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    Promise.all([api.getCandidateMe(), api.getOpenJobs().catch(() => ({ jobs: [] }))])
      .then(([data, jobsData]) => {
        if (!cancelled) {
          setProfile(data);
          const jobsList = jobsData?.jobs || [];
          setOpenJobs(jobsList);
          setSelectedJobId(data?.job_id || jobsList[0]?._id || '');
          setError('');
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(
            err instanceof ApiError ? err.message : 'Could not load your application details.'
          );
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, []);

  const handleResumeUpload = async (e) => {
    e.preventDefault();
    if (!resumeFile) {
      setUploadError('Please select a PDF, DOCX, or TXT resume file.');
      return;
    }
    setUploadError('');
    setUploading(true);
    try {
      const formData = new FormData();
      formData.append('file', resumeFile);
      if (selectedJobId) formData.append('job_id', selectedJobId);
      const updated = await api.uploadCandidateResume(formData);
      setProfile(updated);
      setResumeFile(null);
    } catch (err) {
      setUploadError(
        err instanceof ApiError ? err.message : 'Failed to upload and screen your resume.'
      );
    } finally {
      setUploading(false);
    }
  };

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  const candidateId = profile?._id || authCandidate?.candidate_id;
  const interviewUrl =
    profile?.interview_url ||
    (profile?.interview_eligible !== false && candidateId
      ? `${INTERVIEW_LINK_HOST}/interview/${candidateId}`
      : null);

  const handleCopyLink = () => {
    if (!interviewUrl) return;
    navigator.clipboard.writeText(interviewUrl);
    setCopied(true);
    setTimeout(() => setCopied(false), 2500);
  };

  const getInitials = (name) => {
    if (!name) return 'C';
    return name
      .split(' ')
      .map((part) => part[0])
      .join('')
      .toUpperCase()
      .slice(0, 2);
  };

  const candidateName = profile?.candidate_name || authCandidate?.candidate_name || 'Candidate';
  const candidateEmail = profile?.candidate_email || authCandidate?.candidate_email || '';
  const jobTitle = profile?.job_info?.job_title || 'Senior Full-Stack Engineer';
  const companyName = profile?.job_info?.company_name || 'TalentNode Demo Corp';
  const status = (profile?.status || 'screened').toLowerCase();

  const hasResume =
    Boolean(profile?.resume_text) ||
    (profile?.match_score !== null && profile?.match_score !== undefined);
  const isRejected = status === 'rejected' || status === 'closed';
  const isEvaluated = status === 'ai_evaluated' || status === 'evaluated';
  const isAdvanced = status === 'advanced';
  const isInterviewReady =
    (status === 'interview_ready' || status === 'shortlisted') &&
    profile?.interview_eligible !== false &&
    !isRejected;
  const isScreened = hasResume && status === 'screened' && !isInterviewReady && !isRejected;

  return (
    <div className="min-h-screen bg-[#f8fafc] text-slate-800 flex flex-col font-sans">
      {/* Top Navigation */}
      <header className="sticky top-0 z-40 bg-white/90 backdrop-blur-md border-b border-slate-200/80 px-4 sm:px-8 py-3.5 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div
            className={`h-9 w-9 rounded-xl flex items-center justify-center text-white font-bold shadow-sm ${
              isRejected
                ? 'bg-gradient-to-tr from-slate-600 to-slate-500'
                : 'bg-gradient-to-tr from-teal-600 to-emerald-500'
            }`}
          >
            <Radio className="w-5 h-5 text-white animate-pulse" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="font-display font-bold text-lg text-slate-900 tracking-tight">
                TalentNode
              </span>
              <span
                className={`text-[11px] font-semibold tracking-wide uppercase px-2 py-0.5 rounded-full border ${
                  isRejected
                    ? 'bg-rose-50 text-rose-700 border-rose-200'
                    : 'bg-teal-50 text-teal-700 border border-teal-200'
                }`}
              >
                {isRejected ? 'Application Concluded' : 'Candidate Portal'}
              </span>
            </div>
            <p className="text-[11px] text-slate-500 font-medium">Autonomous Interview Platform</p>
          </div>
        </div>

        <div className="flex items-center gap-3">
          <div className="hidden sm:flex items-center gap-2.5 px-3 py-1.5 rounded-lg bg-slate-50 border border-slate-200 text-left">
            <div
              className={`w-8 h-8 rounded-full font-semibold text-xs flex items-center justify-center border ${
                isRejected
                  ? 'bg-slate-100 text-slate-700 border-slate-200'
                  : 'bg-teal-100 text-teal-800 border-teal-200'
              }`}
            >
              {getInitials(candidateName)}
            </div>
            <div>
              <p className="text-xs font-semibold text-slate-900 leading-tight">{candidateName}</p>
              <p className="text-[11px] text-slate-500 truncate max-w-[160px]">{candidateEmail}</p>
            </div>
          </div>

          <button
            onClick={handleLogout}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-xs font-medium text-slate-600 hover:text-slate-900 transition-colors shadow-xs"
            title="Sign out of Candidate Portal"
          >
            <LogOut className="w-3.5 h-3.5" />
            <span>Sign out</span>
          </button>
        </div>
      </header>

      {/* Main Body */}
      <main className="flex-1 max-w-6xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-8 flex flex-col gap-8">
        {loading && <Loading label="Loading your application details…" />}

        <ErrorBanner message={error} />

        {!loading && profile && (
          <>
            {/* Hero / Greeting Header */}
            <div className="bg-white rounded-2xl border border-slate-200/90 p-6 sm:p-8 shadow-xs relative overflow-hidden">
              <div
                className={`absolute top-0 right-0 w-96 h-96 rounded-full -mr-20 -mt-20 pointer-events-none ${
                  isRejected
                    ? 'bg-gradient-to-bl from-rose-50/60 via-slate-50/40 to-transparent'
                    : 'bg-gradient-to-bl from-teal-50/80 via-emerald-50/40 to-transparent'
                }`}
              />

              <div className="relative z-10 flex flex-col md:flex-row md:items-center justify-between gap-6">
                <div>
                  <div className="flex items-center gap-2 mb-2">
                    <span
                      className={`text-xs font-medium px-2.5 py-0.5 rounded-full inline-flex items-center gap-1 border ${
                        isRejected
                          ? 'bg-rose-50 text-rose-800 border-rose-200'
                          : 'bg-teal-50 text-teal-700 border-teal-200/60'
                      }`}
                    >
                      {isRejected ? (
                        <>
                          <XCircle className="w-3 h-3 text-rose-600" />
                          Application Concluded
                        </>
                      ) : (
                        <>
                          <Sparkles className="w-3 h-3 text-teal-600" />
                          Active Candidate Application
                        </>
                      )}
                    </span>
                    <StatusPill status={status} />
                  </div>
                  <h1 className="text-2xl sm:text-3xl font-display font-bold text-slate-900 tracking-tight">
                    {isRejected ? `Application Update: ${candidateName}` : `Welcome, ${candidateName}`}
                  </h1>
                  <p className="text-sm text-slate-600 mt-1.5 flex items-center gap-2 flex-wrap">
                    <span>Opening:</span>
                    <strong className="text-slate-800 font-semibold">{jobTitle}</strong>
                    <span>at</span>
                    <span className="text-slate-800 font-medium">{companyName}</span>
                  </p>
                </div>

                <div className="flex items-center gap-3">
                  <div className="bg-slate-50 border border-slate-200 rounded-xl p-3 px-4 text-center">
                    <p className="text-[11px] uppercase font-semibold text-slate-500 tracking-wide">
                      Resume Screening Match
                    </p>
                    <div className="mt-1">
                      <ScoreBadge score={profile.match_score} size="lg" />
                    </div>
                  </div>
                </div>
              </div>

              {/* Status Alert Callout */}
              <div className="mt-6 pt-5 border-t border-slate-100 flex items-start gap-3 text-sm">
                {isRejected && (
                  <div className="flex items-start gap-3 p-4 rounded-xl bg-rose-50/80 border border-rose-200 text-rose-950 w-full">
                    <XCircle className="w-5 h-5 text-rose-600 shrink-0 mt-0.5" />
                    <div>
                      <p className="font-semibold text-xs sm:text-sm text-rose-900">
                        Application Status: Not Moving Forward
                      </p>
                      <p className="text-xs text-rose-800/90 mt-1 leading-relaxed">
                        Thank you for applying. After reviewing your resume against our core technical
                        requirements, this application has not met the threshold for the interview stage.
                        The automated interview session is not available for this role.
                      </p>
                    </div>
                  </div>
                )}

                {isInterviewReady && (
                  <div className="flex items-start gap-3 p-3.5 rounded-xl bg-amber-50/80 border border-amber-200/80 text-amber-900 w-full">
                    <AlertCircle className="w-5 h-5 text-amber-600 shrink-0 mt-0.5" />
                    <div>
                      <p className="font-semibold text-amber-900 text-xs sm:text-sm">
                        You're invited to complete your AI Voice Interview!
                      </p>
                      <p className="text-xs text-amber-800/90 mt-0.5">
                        Your resume matches the role requirements. Please review the checklist below
                        and launch the interview room when you are ready in a quiet environment.
                      </p>
                    </div>
                  </div>
                )}

                {!hasResume && !isRejected && (
                  <div className="flex items-start gap-3 p-3.5 rounded-xl bg-teal-50/80 border border-teal-200 text-teal-900 w-full">
                    <Upload className="w-5 h-5 text-teal-600 shrink-0 mt-0.5" />
                    <div>
                      <p className="font-semibold text-xs sm:text-sm text-teal-900">
                        Action Required: Upload Your Resume
                      </p>
                      <p className="text-xs text-teal-800/90 mt-0.5">
                        Select an open position below and upload your resume (PDF, DOCX, or TXT).
                        Our AI screener will evaluate your fit and unlock your voice interview if you qualify.
                      </p>
                    </div>
                  </div>
                )}

                {isScreened && (
                  <div className="flex items-start gap-3 p-3.5 rounded-xl bg-blue-50/80 border border-blue-200 text-blue-900 w-full">
                    <Hourglass className="w-5 h-5 text-blue-600 shrink-0 mt-0.5" />
                    <div>
                      <p className="font-semibold text-xs sm:text-sm text-blue-900">
                        Application Under Recruiter Review
                      </p>
                      <p className="text-xs text-blue-800/90 mt-0.5">
                        Your resume has been parsed and screened by our AI pipeline. The recruiting
                        team is reviewing candidate batches and will activate your voice interview
                        if shortlisted.
                      </p>
                    </div>
                  </div>
                )}

                {isEvaluated && (
                  <div className="flex items-start gap-3 p-3.5 rounded-xl bg-indigo-50 border border-indigo-200 text-indigo-900 w-full">
                    <CheckCircle2 className="w-5 h-5 text-indigo-600 shrink-0 mt-0.5" />
                    <div>
                      <p className="font-semibold text-xs sm:text-sm">
                        Voice Interview Completed & Evaluated
                      </p>
                      <p className="text-xs text-indigo-800/90 mt-0.5">
                        Your speech responses have been processed through TalentNode's automated
                        evaluation agents. The hiring team has received your detailed rubric.
                      </p>
                    </div>
                  </div>
                )}

                {isAdvanced && (
                  <div className="flex items-start gap-3 p-3.5 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-900 w-full">
                    <Trophy className="w-5 h-5 text-emerald-600 shrink-0 mt-0.5" />
                    <div>
                      <p className="font-semibold text-xs sm:text-sm">
                        Application Advanced to Next Stage
                      </p>
                      <p className="text-xs text-emerald-800/90 mt-0.5">
                        Congratulations! Your interview performance met the qualification criteria
                        and your profile has advanced to team review.
                      </p>
                    </div>
                  </div>
                )}
              </div>
            </div>

            {/* 2-Column Main Section */}
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-8">
              {/* Left Column: Contextual Card based on Candidate Status (7 cols) */}
              <div className="lg:col-span-7 flex flex-col gap-6">
                {/* CASE 1: CANDIDATE IS REJECTED -> NO INTERVIEW OPTION */}
                {isRejected && (
                  <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
                    <div className="bg-gradient-to-r from-slate-900 via-slate-800 to-rose-950 p-6 text-white relative">
                      <div className="flex items-center justify-between">
                        <div className="flex items-center gap-2">
                          <Ban className="w-4 h-4 text-rose-400" />
                          <span className="text-xs font-semibold tracking-wider uppercase text-rose-300">
                            Decision Notice · Application Concluded
                          </span>
                        </div>
                        <span className="text-xs bg-rose-950/80 text-rose-200 px-2.5 py-1 rounded-full border border-rose-800/60 font-medium">
                          Interview Disabled
                        </span>
                      </div>

                      <h2 className="text-xl font-bold font-display mt-3 text-white">
                        Application Closed for this Position
                      </h2>
                      <p className="text-xs sm:text-sm text-slate-300 mt-1 leading-relaxed">
                        Thank you for taking the time to apply for the <strong>{jobTitle}</strong>{' '}
                        opening at {companyName}.
                      </p>
                    </div>

                    <div className="p-6 bg-white flex flex-col gap-5">
                      {/* Interview Disabled Callout */}
                      <div className="p-4 rounded-xl bg-rose-50/70 border border-rose-200/80 flex items-start gap-3">
                        <Ban className="w-5 h-5 text-rose-600 shrink-0 mt-0.5" />
                        <div>
                          <p className="text-xs font-bold uppercase tracking-wider text-rose-900">
                            Interview Option Inactive
                          </p>
                          <p className="text-xs text-rose-800/90 mt-1 leading-relaxed">
                            The automated AI voice interview is only unlocked for candidates who meet
                            or exceed the qualification match threshold during initial screening.
                            Because this application was not selected to advance,{' '}
                            <strong>no interview session is scheduled or accessible</strong>.
                          </p>
                        </div>
                      </div>

                      {/* Feedback & Screening Reason */}
                      <div className="rounded-xl border border-slate-200 p-4 bg-slate-50">
                        <h4 className="text-xs font-bold uppercase tracking-wider text-slate-600 mb-2">
                          Screening Review Feedback
                        </h4>
                        <p className="text-xs text-slate-700 italic leading-relaxed">
                          "{profile.recommendation || 'Qualifications did not meet minimum threshold for this technical role.'}"
                        </p>
                        {profile.missing_skills?.length > 0 && (
                          <div className="mt-3 pt-3 border-t border-slate-200">
                            <p className="text-[11px] font-semibold text-slate-500 mb-1.5">
                              Key Role Requirements Not Matched on Resume:
                            </p>
                            <div className="flex flex-wrap gap-1.5">
                              {profile.missing_skills.map((skill) => (
                                <span
                                  key={skill}
                                  className="text-[11px] font-medium px-2 py-0.5 rounded bg-white text-slate-700 border border-slate-200"
                                >
                                  {skill}
                                </span>
                              ))}
                            </div>
                          </div>
                        )}
                      </div>

                      <div className="text-xs text-slate-500 leading-relaxed">
                        <p>
                          Your candidate profile remains stored in the talent database. If future
                          roles open that align with your skillset and background, the recruiting
                          team may invite you to interview.
                        </p>
                      </div>
                    </div>
                  </div>
                )}

                {/* CASE 2: CANDIDATE IS INTERVIEW READY -> SHOW ACTIVE VOICE INTERVIEW */}
                {isInterviewReady && (
                  <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
                    <div className="bg-gradient-to-r from-slate-900 via-slate-800 to-teal-950 p-6 text-white relative">
                      <div className="flex items-center justify-between">
                        <div className="flex items-center gap-2">
                          <span className="w-2.5 h-2.5 rounded-full bg-emerald-400 animate-ping" />
                          <span className="text-xs font-semibold tracking-wider uppercase text-teal-300">
                            Live Voice Room · Agent 6
                          </span>
                        </div>
                        <span className="text-xs bg-white/10 text-slate-200 px-2.5 py-1 rounded-full backdrop-blur-xs font-mono">
                          Gemini Voice AI
                        </span>
                      </div>

                      <h2 className="text-xl font-bold font-display mt-3 text-white">
                        Autonomous Technical Voice Interview
                      </h2>
                      <p className="text-xs sm:text-sm text-slate-300 mt-1 leading-relaxed">
                        Conducted in real-time by TalentNode's AI Interviewer. You will answer
                        technical architecture questions and situational problems using your voice.
                      </p>

                      <div className="grid grid-cols-3 gap-3 mt-5 pt-4 border-t border-white/10 text-center">
                        <div className="bg-white/5 rounded-xl p-2.5">
                          <Clock className="w-4 h-4 mx-auto text-teal-400 mb-1" />
                          <p className="text-[11px] text-slate-400 font-medium">Duration</p>
                          <p className="text-xs font-semibold text-white">10–15 Mins</p>
                        </div>
                        <div className="bg-white/5 rounded-xl p-2.5">
                          <Headphones className="w-4 h-4 mx-auto text-teal-400 mb-1" />
                          <p className="text-[11px] text-slate-400 font-medium">Interaction</p>
                          <p className="text-xs font-semibold text-white">Two-Way Voice</p>
                        </div>
                        <div className="bg-white/5 rounded-xl p-2.5">
                          <Mic className="w-4 h-4 mx-auto text-teal-400 mb-1" />
                          <p className="text-[11px] text-slate-400 font-medium">Questions</p>
                          <p className="text-xs font-semibold text-white">3–6 Scenarios</p>
                        </div>
                      </div>
                    </div>

                    {/* Launch CTA Section */}
                    <div className="p-6 bg-white flex flex-col gap-4">
                      <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-3">
                        <a
                          href={interviewUrl}
                          target="_blank"
                          rel="noreferrer"
                          className="flex-1 inline-flex items-center justify-center gap-2 px-6 py-3.5 rounded-xl bg-gradient-to-r from-teal-600 to-emerald-600 hover:from-teal-700 hover:to-emerald-700 text-white font-semibold text-sm shadow-md shadow-teal-700/20 hover:shadow-lg hover:shadow-teal-700/30 transition-all text-center group"
                        >
                          <Mic className="w-4 h-4 text-white group-hover:scale-110 transition-transform" />
                          <span>Start Voice Interview</span>
                          <ExternalLink className="w-4 h-4 text-white/80" />
                        </a>

                        <button
                          onClick={handleCopyLink}
                          className="inline-flex items-center justify-center gap-2 px-4 py-3.5 rounded-xl border border-slate-200 bg-slate-50 hover:bg-slate-100 text-slate-700 text-xs font-medium transition-colors"
                          title="Copy direct room link"
                        >
                          {copied ? (
                            <>
                              <Check className="w-4 h-4 text-emerald-600" />
                              <span className="text-emerald-700 font-semibold">Copied!</span>
                            </>
                          ) : (
                            <>
                              <Copy className="w-4 h-4 text-slate-500" />
                              <span>Copy Link</span>
                            </>
                          )}
                        </button>
                      </div>

                      <p className="text-[11px] text-slate-500 text-center">
                        Opens in a dedicated interview window. You can return to this portal at any
                        time.
                      </p>
                    </div>

                    {/* Checklist & Best Practices */}
                    <div className="p-6 bg-slate-50 border-t border-slate-200/80">
                      <h3 className="text-xs font-bold text-slate-900 uppercase tracking-wider flex items-center gap-1.5 mb-3">
                        <ShieldCheck className="w-4 h-4 text-teal-600" />
                        Candidate Preparation Checklist
                      </h3>
                      <ul className="space-y-2.5 text-xs text-slate-600">
                        <li className="flex items-start gap-2">
                          <div className="w-4 h-4 rounded-full bg-teal-100 text-teal-800 font-bold flex items-center justify-center text-[10px] shrink-0 mt-0.5">
                            1
                          </div>
                          <span>
                            <strong>Microphone Permission:</strong> When prompted by your browser,
                            click "Allow" to enable audio capture.
                          </span>
                        </li>
                        <li className="flex items-start gap-2">
                          <div className="w-4 h-4 rounded-full bg-teal-100 text-teal-800 font-bold flex items-center justify-center text-[10px] shrink-0 mt-0.5">
                            2
                          </div>
                          <span>
                            <strong>Quiet Space:</strong> Minimize background noise, fans, and echoes
                            so the speech model accurately transcribes your responses.
                          </span>
                        </li>
                        <li className="flex items-start gap-2">
                          <div className="w-4 h-4 rounded-full bg-teal-100 text-teal-800 font-bold flex items-center justify-center text-[10px] shrink-0 mt-0.5">
                            3
                          </div>
                          <span>
                            <strong>Conversational Flow:</strong> The AI interviewer listens and waits
                            for you to finish your answer before responding. You can pause to think.
                          </span>
                        </li>
                        <li className="flex items-start gap-2">
                          <div className="w-4 h-4 rounded-full bg-teal-100 text-teal-800 font-bold flex items-center justify-center text-[10px] shrink-0 mt-0.5">
                            4
                          </div>
                          <span>
                            <strong>Clarifications:</strong> You can ask the AI to repeat a question
                            or provide more details at any point.
                          </span>
                        </li>
                      </ul>
                    </div>
                  </div>
                )}

                {/* CASE 3: INTERVIEW ALREADY COMPLETED & EVALUATED */}
                {isEvaluated && (
                  <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm">
                    <div className="flex items-center gap-3 mb-4">
                      <div className="w-10 h-10 rounded-xl bg-indigo-100 text-indigo-700 flex items-center justify-center font-bold">
                        <CheckCircle2 className="w-6 h-6" />
                      </div>
                      <div>
                        <h3 className="text-base font-bold text-slate-900">
                          Interview Completed & Evaluated
                        </h3>
                        <p className="text-xs text-slate-500">
                          Agent 5 has processed your speech transcript
                        </p>
                      </div>
                    </div>
                    <p className="text-xs text-slate-600 leading-relaxed mb-4">
                      You have already completed your AI voice interview session. Your responses were
                      scored across technical knowledge, architecture depth, and communication
                      clarity. The recruiting team is currently reviewing your results.
                    </p>
                    <div className="p-3 bg-slate-50 rounded-xl border border-slate-200 text-xs text-slate-600 flex items-center justify-between">
                      <span className="font-medium">Interview Session Status:</span>
                      <span className="font-semibold text-indigo-700 bg-indigo-50 px-2 py-0.5 rounded border border-indigo-200">
                        Submitted & Evaluated
                      </span>
                    </div>
                  </div>
                )}

                {/* CASE 0: NO RESUME UPLOADED YET -> SHOW RESUME UPLOAD CARD */}
                {!hasResume && !isRejected && (
                  <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
                    <div className="bg-gradient-to-r from-slate-900 via-slate-800 to-teal-950 p-6 text-white">
                      <div className="flex items-center gap-2 mb-2">
                        <Upload className="w-4 h-4 text-teal-400" />
                        <span className="text-xs font-semibold tracking-wider uppercase text-teal-300">
                          Step 1 · Resume Screening (Agent 2)
                        </span>
                      </div>
                      <h2 className="text-xl font-bold font-display text-white">
                        Upload Your Resume to Apply
                      </h2>
                      <p className="text-xs sm:text-sm text-slate-300 mt-1 leading-relaxed">
                        Choose an open position and upload your resume. TalentNode will match your
                        skills and generate your personalized AI Voice Interview.
                      </p>
                    </div>

                    <form onSubmit={handleResumeUpload} className="p-6 flex flex-col gap-5">
                      {uploadError && <ErrorBanner message={uploadError} />}

                      {openJobs.length > 0 && (
                        <div>
                          <label
                            htmlFor="job_select"
                            className="block text-xs font-semibold text-slate-700 mb-1.5"
                          >
                            Select Open Position
                          </label>
                          <select
                            id="job_select"
                            value={selectedJobId}
                            onChange={(e) => setSelectedJobId(e.target.value)}
                            className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm text-slate-900 focus:outline-none focus:ring-2 focus:ring-teal-500/30 focus:border-teal-500"
                          >
                            {openJobs.map((job) => (
                              <option key={job._id} value={job._id}>
                                {job.job_title} · {job.company_name}
                                {job.seniority ? ` (${job.seniority})` : ''}
                              </option>
                            ))}
                          </select>
                        </div>
                      )}

                      <div>
                        <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                          Resume File (PDF, DOCX, or TXT)
                        </label>
                        <label className="flex flex-col items-center justify-center w-full border-2 border-dashed border-slate-300 hover:border-teal-500 rounded-xl p-6 bg-slate-50/70 hover:bg-teal-50/30 transition-colors cursor-pointer text-center">
                          <FileText className="w-8 h-8 text-teal-600 mb-2" />
                          {resumeFile ? (
                            <>
                              <p className="text-sm font-semibold text-slate-900">
                                {resumeFile.name}
                              </p>
                              <p className="text-xs text-slate-500 mt-0.5">
                                {(resumeFile.size / 1024).toFixed(1)} KB · Click to change file
                              </p>
                            </>
                          ) : (
                            <>
                              <p className="text-sm font-medium text-slate-800">
                                Click to choose your resume
                              </p>
                              <p className="text-xs text-slate-500 mt-0.5">
                                Supports PDF, DOCX, or TXT
                              </p>
                            </>
                          )}
                          <input
                            type="file"
                            accept=".pdf,.docx,.txt,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document,text/plain"
                            onChange={(e) => {
                              setResumeFile(e.target.files?.[0] || null);
                              setUploadError('');
                            }}
                            className="hidden"
                          />
                        </label>
                      </div>

                      <button
                        type="submit"
                        disabled={uploading || !resumeFile}
                        className="w-full inline-flex items-center justify-center gap-2 px-6 py-3.5 rounded-xl bg-gradient-to-r from-teal-600 to-emerald-600 hover:from-teal-700 hover:to-emerald-700 disabled:opacity-50 disabled:cursor-not-allowed text-white font-semibold text-sm shadow-md shadow-teal-700/20 transition-all"
                      >
                        <Upload className="w-4 h-4" />
                        <span>
                          {uploading
                            ? 'Analyzing Resume & Screening…'
                            : 'Submit Resume & Run AI Screening'}
                        </span>
                      </button>
                    </form>
                  </div>
                )}

                {/* CASE 4: SCREENED / UNDER REVIEW */}
                {!hasResume && !isRejected && (
                  <div className="flex items-start gap-3 p-3.5 rounded-xl bg-teal-50/80 border border-teal-200 text-teal-900 w-full">
                    <Upload className="w-5 h-5 text-teal-600 shrink-0 mt-0.5" />
                    <div>
                      <p className="font-semibold text-xs sm:text-sm text-teal-900">
                        Action Required: Upload Your Resume
                      </p>
                      <p className="text-xs text-teal-800/90 mt-0.5">
                        Select an open position below and upload your resume (PDF, DOCX, or TXT).
                        Our AI screener will evaluate your fit and unlock your voice interview if you qualify.
                      </p>
                    </div>
                  </div>
                )}

                {isScreened && (
                  <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm">
                    <div className="flex items-center gap-3 mb-4">
                      <div className="w-10 h-10 rounded-xl bg-blue-100 text-blue-700 flex items-center justify-center font-bold">
                        <Hourglass className="w-5 h-5 text-blue-600" />
                      </div>
                      <div>
                        <h3 className="text-base font-bold text-slate-900">
                          Resume Screened · Pending Recruiter Review
                        </h3>
                        <p className="text-xs text-slate-500">
                          Your profile is in the candidate screening pool
                        </p>
                      </div>
                    </div>
                    <p className="text-xs text-slate-600 leading-relaxed mb-4">
                      Your resume has been processed by our AI Screener against the role specifications.
                      If the recruiter moves your application to <strong>Interview Ready</strong>,
                      the interactive AI Voice Interview room will be enabled right here.
                    </p>
                    <div className="p-3 bg-slate-50 rounded-xl border border-slate-200 text-xs text-slate-600 flex items-center justify-between">
                      <span className="font-medium">Next Action:</span>
                      <span className="font-semibold text-blue-700 bg-blue-50 px-2 py-0.5 rounded border border-blue-200">
                        Awaiting Shortlist Selection
                      </span>
                    </div>
                  </div>
                )}

                {/* Tailored Focus Areas Card (Only shown if NOT rejected) */}
                {!isRejected && profile.interview_questions && (
                  <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-xs">
                    <div className="flex items-center gap-2 mb-3">
                      <FileCheck2 className="w-4 h-4 text-teal-600" />
                      <h3 className="text-sm font-bold text-slate-900">
                        Tailored Interview Focus Areas
                      </h3>
                    </div>
                    <p className="text-xs text-slate-500 mb-4 leading-relaxed">
                      Based on your resume and experience, the interview covers these key competency
                      domains:
                    </p>

                    <div className="space-y-3">
                      {profile.interview_questions.technical_questions?.length > 0 && (
                        <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200/80">
                          <p className="text-[11px] font-bold uppercase text-slate-500 tracking-wider mb-1.5">
                            Technical Architecture
                          </p>
                          <ul className="list-disc list-inside text-xs text-slate-700 space-y-1">
                            {profile.interview_questions.technical_questions
                              .slice(0, 2)
                              .map((q, idx) => (
                                <li key={idx} className="truncate">
                                  {q}
                                </li>
                              ))}
                          </ul>
                        </div>
                      )}

                      {profile.interview_questions.behavioral_questions?.length > 0 && (
                        <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200/80">
                          <p className="text-[11px] font-bold uppercase text-slate-500 tracking-wider mb-1.5">
                            Teamwork & Engineering Practices
                          </p>
                          <ul className="list-disc list-inside text-xs text-slate-700 space-y-1">
                            {profile.interview_questions.behavioral_questions
                              .slice(0, 2)
                              .map((q, idx) => (
                                <li key={idx} className="truncate">
                                  {q}
                                </li>
                              ))}
                          </ul>
                        </div>
                      )}
                    </div>
                  </div>
                )}
              </div>

              {/* Right Column: Role Overview & Application Progress (5 cols) */}
              <div className="lg:col-span-5 flex flex-col gap-6">
                {/* Target Role Card */}
                <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-xs">
                  <div className="flex items-center gap-2 mb-4">
                    <Briefcase className="w-4 h-4 text-teal-600" />
                    <h3 className="text-sm font-bold text-slate-900">Target Opportunity</h3>
                  </div>

                  <div className="space-y-3 text-xs">
                    <div className="flex items-center justify-between py-1.5 border-b border-slate-100">
                      <span className="text-slate-500">Position</span>
                      <span className="font-semibold text-slate-900">{jobTitle}</span>
                    </div>
                    <div className="flex items-center justify-between py-1.5 border-b border-slate-100">
                      <span className="text-slate-500">Hiring Organization</span>
                      <span className="font-medium text-slate-800">{companyName}</span>
                    </div>
                    <div className="flex items-center justify-between py-1.5 border-b border-slate-100">
                      <span className="text-slate-500">Seniority Level</span>
                      <span className="font-medium text-slate-800">
                        {profile.job_info?.seniority || 'Senior'}
                      </span>
                    </div>
                    <div className="flex items-center justify-between py-1.5 border-b border-slate-100">
                      <span className="text-slate-500">Experience Desired</span>
                      <span className="font-medium text-slate-800">
                        {profile.job_info?.experience_required || '4+ years'}
                      </span>
                    </div>
                    <div className="flex items-center justify-between py-1.5">
                      <span className="text-slate-500">Work Model</span>
                      <span className="font-medium text-slate-800">
                        {profile.job_info?.location || 'Remote / Hybrid'}
                      </span>
                    </div>
                  </div>
                </div>

                {/* Skills Match Card */}
                <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-xs">
                  <h3 className="text-sm font-bold text-slate-900 mb-2">Resume Fit & Skills</h3>
                  {profile.recommendation && (
                    <p className="text-xs text-slate-600 italic bg-teal-50/60 border border-teal-100 rounded-xl p-3 mb-4">
                      "{profile.recommendation}"
                    </p>
                  )}

                  {profile.matched_skills?.length > 0 && (
                    <div className="mb-4">
                      <p className="text-[11px] font-bold text-slate-500 uppercase tracking-wider mb-2">
                        Matched Skills
                      </p>
                      <div className="flex flex-wrap gap-1.5">
                        {profile.matched_skills.map((skill) => (
                          <span
                            key={skill}
                            className="inline-flex items-center gap-1 text-[11px] font-medium px-2 py-0.5 rounded-md bg-emerald-50 text-emerald-800 border border-emerald-200"
                          >
                            <Check className="w-3 h-3 text-emerald-600" />
                            {skill}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}

                  {profile.missing_skills?.length > 0 && (
                    <div>
                      <p className="text-[11px] font-bold text-slate-500 uppercase tracking-wider mb-2">
                        {isRejected ? 'Unmatched Required Skills' : 'Discussion Areas'}
                      </p>
                      <div className="flex flex-wrap gap-1.5">
                        {profile.missing_skills.map((skill) => (
                          <span
                            key={skill}
                            className={`text-[11px] font-medium px-2 py-0.5 rounded-md border ${
                              isRejected
                                ? 'bg-rose-50 text-rose-800 border-rose-200'
                                : 'bg-slate-100 text-slate-700 border-slate-200'
                            }`}
                          >
                            {skill}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}
                </div>

                {/* Application Process Timeline */}
                <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-xs">
                  <h3 className="text-sm font-bold text-slate-900 mb-4">Application Journey</h3>
                  <div className="space-y-4">
                    <div className="flex items-start gap-3">
                      <div className="w-6 h-6 rounded-full bg-emerald-100 text-emerald-700 flex items-center justify-center shrink-0 mt-0.5">
                        <Check className="w-3.5 h-3.5" />
                      </div>
                      <div>
                        <p className="text-xs font-semibold text-slate-900">
                          1. Resume Screening (Agent 2)
                        </p>
                        <p className="text-[11px] text-slate-500">
                          Skills and qualifications verified against role spec
                        </p>
                      </div>
                    </div>

                    <div className="flex items-start gap-3">
                      <div
                        className={`w-6 h-6 rounded-full flex items-center justify-center shrink-0 mt-0.5 ${
                          isRejected
                            ? 'bg-rose-100 text-rose-700'
                            : 'bg-emerald-100 text-emerald-700'
                        }`}
                      >
                        {isRejected ? <Ban className="w-3.5 h-3.5" /> : <Check className="w-3.5 h-3.5" />}
                      </div>
                      <div>
                        <p className="text-xs font-semibold text-slate-900">
                          2. Role Threshold & Shortlist
                        </p>
                        <p className="text-[11px] text-slate-500">
                          {isRejected
                            ? 'Screening threshold not met (Application Concluded)'
                            : 'Passed minimum benchmark qualification'}
                        </p>
                      </div>
                    </div>

                    <div className="flex items-start gap-3">
                      <div
                        className={`w-6 h-6 rounded-full flex items-center justify-center shrink-0 mt-0.5 ${
                          isRejected
                            ? 'bg-slate-100 text-slate-400'
                            : isInterviewReady
                              ? 'bg-amber-100 text-amber-700 ring-4 ring-amber-50'
                              : isEvaluated || isAdvanced
                                ? 'bg-emerald-100 text-emerald-700'
                                : 'bg-slate-100 text-slate-500'
                        }`}
                      >
                        {isRejected ? (
                          <span className="text-[10px] font-bold">⛔</span>
                        ) : isEvaluated || isAdvanced ? (
                          <Check className="w-3.5 h-3.5" />
                        ) : (
                          <Mic className="w-3.5 h-3.5 animate-pulse" />
                        )}
                      </div>
                      <div>
                        <p className="text-xs font-semibold text-slate-900">
                          3. AI Voice Interview (Agent 6)
                        </p>
                        <p className="text-[11px] text-slate-500">
                          {isRejected
                            ? 'Closed · Ineligible'
                            : isInterviewReady
                              ? 'Ready to begin — launch via the room button'
                              : isEvaluated || isAdvanced
                                ? 'Completed'
                                : 'Pending'}
                        </p>
                      </div>
                    </div>

                    <div className="flex items-start gap-3">
                      <div
                        className={`w-6 h-6 rounded-full flex items-center justify-center shrink-0 mt-0.5 ${
                          isRejected
                            ? 'bg-slate-100 text-slate-400'
                            : isEvaluated || isAdvanced
                              ? 'bg-emerald-100 text-emerald-700'
                              : 'bg-slate-100 text-slate-400'
                        }`}
                      >
                        <span className="text-[11px] font-bold">4</span>
                      </div>
                      <div>
                        <p className="text-xs font-semibold text-slate-900">
                          4. Multi-Rubric Evaluation (Agent 5)
                        </p>
                        <p className="text-[11px] text-slate-500">
                          {isRejected ? 'Skipped' : 'Technical depth and communication scored automatically'}
                        </p>
                      </div>
                    </div>

                    <div className="flex items-start gap-3">
                      <div
                        className={`w-6 h-6 rounded-full flex items-center justify-center shrink-0 mt-0.5 ${
                          isRejected
                            ? 'bg-rose-100 text-rose-700'
                            : isAdvanced
                              ? 'bg-emerald-100 text-emerald-700'
                              : 'bg-slate-100 text-slate-400'
                        }`}
                      >
                        {isRejected ? (
                          <XCircle className="w-3.5 h-3.5 text-rose-600" />
                        ) : (
                          <span className="text-[11px] font-bold">5</span>
                        )}
                      </div>
                      <div>
                        <p className="text-xs font-semibold text-slate-900">
                          5. Recruiter Decision & Next Steps
                        </p>
                        <p className="text-[11px] text-slate-500">
                          {isRejected
                            ? 'Decision recorded: Application concluded'
                            : isAdvanced
                              ? 'Advanced to team stage'
                              : 'Pending evaluation completion'}
                        </p>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </>
        )}
      </main>

      {/* Footer */}
      <footer className="mt-auto border-t border-slate-200 bg-white py-4 px-6 text-center text-xs text-slate-400">
        <p>TalentNode Candidate Experience · AI-Driven Autonomous Recruiting Pipeline</p>
      </footer>
    </div>
  );
}
