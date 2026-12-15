const BASE_URL = (import.meta.env.VITE_API_URL || '').replace(/\/$/, '');

export const INTERVIEW_LINK_HOST =
  (import.meta.env.VITE_API_URL || '').replace(/\/$/, '') || 'http://127.0.0.1:5000';

class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

function getToken() {
  return localStorage.getItem('talentnode_token');
}

async function request(path, { method = 'GET', body, isMultipart = false, auth = true } = {}) {
  const headers = {};
  if (auth) {
    const token = getToken();
    if (token) headers['Authorization'] = `Bearer ${token}`;
  }

  let payload = body;
  if (body && !isMultipart) {
    headers['Content-Type'] = 'application/json';
    payload = JSON.stringify(body);
  }

  let res;
  try {
    res = await fetch(`${BASE_URL}${path}`, { method, headers, body: payload });
  } catch (networkErr) {
    const target = BASE_URL || 'http://127.0.0.1:5000';
    throw new ApiError(
      `Could not reach the TalentNode backend at ${target}. Please check that the server is awake and CORS is enabled.`,
      0
    );
  }

  let data = null;
  const text = await res.text();
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = null;
    }
  }

  if (!res.ok) {
    if (res.status === 401 && auth) {
      localStorage.removeItem('talentnode_token');
      localStorage.removeItem('talentnode_company');
      localStorage.removeItem('talentnode_candidate');
      localStorage.removeItem('talentnode_role');
      if (
        typeof window !== 'undefined' &&
        window.location.pathname !== '/login' &&
        window.location.pathname !== '/signup'
      ) {
        window.location.href = '/login';
      }
    }
    const message = data?.error || data?.msg || `Request failed (${res.status})`;
    throw new ApiError(message, res.status);
  }

  return data;
}

export const api = {
  // Auth
  signup: (body) => request('/api/auth/signup', { method: 'POST', body, auth: false }),
  verifyOtp: (body) => request('/api/auth/verify-otp', { method: 'POST', body, auth: false }),
  resendOtp: (body) => request('/api/auth/resend-otp', { method: 'POST', body, auth: false }),
  login: (body) => request('/api/auth/login', { method: 'POST', body, auth: false }),

  // Jobs
  createJob: (body, isMultipart) => request('/api/jobs', { method: 'POST', body, isMultipart }),
  aiGenerateJob: (body) => request('/api/jobs/ai-generate', { method: 'POST', body }),
  listJobs: () => request('/api/jobs'),
  getJob: (jobId) => request(`/api/jobs/${jobId}`),
  updateJob: (jobId, body) => request(`/api/jobs/${jobId}`, { method: 'PATCH', body }),
  deleteJob: (jobId, archive = false) =>
    request(`/api/jobs/${jobId}${archive ? '?archive=true' : ''}`, { method: 'DELETE' }),

  // Candidates
  addCandidate: (jobId, formData) =>
    request(`/api/jobs/${jobId}/candidates`, { method: 'POST', body: formData, isMultipart: true }),
  bulkUploadResumes: (jobId, formData) =>
    request(`/api/jobs/${jobId}/resumes/bulk`, { method: 'POST', body: formData, isMultipart: true }),
  getBulkBatchStatus: (jobId, batchId) => request(`/api/jobs/${jobId}/resumes/bulk/${batchId}`),
  listCandidates: (jobId) => request(`/api/jobs/${jobId}/candidates`),
  getCandidate: (candidateId) => request(`/api/candidates/${candidateId}`),
  getCandidateMe: () => request('/api/candidates/me'),
  getOpenJobs: () => request('/api/candidates/open-jobs'),
  uploadCandidateResume: (formData) =>
    request('/api/candidates/me/resume', { method: 'POST', body: formData, isMultipart: true }),
  listAllCandidates: () => request('/api/candidates'),
  updateCandidateStatus: (candidateId, status, nextStep) =>
    request(`/api/candidates/${candidateId}/status`, {
      method: 'PATCH',
      body: { status, next_step: nextStep },
    }),
  updateCandidateNotes: (candidateId, body) =>
    request(`/api/candidates/${candidateId}/notes`, { method: 'PATCH', body }),
  humanOverrideDecision: (candidateId, body) =>
    request(`/api/candidates/${candidateId}/decision`, { method: 'PATCH', body }),
  bulkCandidateAction: (candidateIds, status) =>
    request('/api/candidates/bulk-action', { method: 'POST', body: { candidate_ids: candidateIds, status } }),

  // LangGraph Workflows
  triggerScreeningWorkflow: (candidateId) =>
    request('/api/workflows/screen', { method: 'POST', body: { candidate_id: candidateId } }),
  resumeWorkflowGate: (threadId, body) =>
    request(`/api/workflows/${threadId}/resume`, { method: 'POST', body }),
  triggerEvaluationWorkflow: (threadId, body) =>
    request(`/api/workflows/${threadId}/evaluate`, { method: 'POST', body }),
  getWorkflowState: (threadId) => request(`/api/workflows/${threadId}/state`),

  // Interviews, Feedback & Emails
  listInterviews: () => request('/api/interviews'),
  scheduleInterview: (body) => request('/api/interviews', { method: 'POST', body }),
  sendInterviewReminder: (interviewId) =>
    request(`/api/interviews/${interviewId}/reminder`, { method: 'POST' }),
  submitInterviewFeedback: (interviewId, body) =>
    request(`/api/interviews/${interviewId}/feedback`, { method: 'POST', body }),
  summarizeInterviewFeedback: (interviewId) =>
    request(`/api/interviews/${interviewId}/summarize`, { method: 'POST' }),
  listEmails: () => request('/api/emails'),
  createEmailDraft: (body) => request('/api/emails/draft', { method: 'POST', body }),
  approveAndSendEmail: (emailId) => request(`/api/emails/${emailId}/approve-send`, { method: 'POST' }),

  // Analytics, Search & AI Assistant
  getAnalyticsOverview: () => request('/api/analytics/overview'),
  getAnalyticsBottlenecks: () => request('/api/analytics/bottlenecks'),
  globalSearch: (q) => request(`/api/search?q=${encodeURIComponent(q)}`),
  queryAssistant: (query) => request('/api/assistant/query', { method: 'POST', body: { query } }),

  // Organization, RBAC, Audit & Super Admin
  getOrgSettings: () => request('/api/org/settings'),
  updateOrgSettings: (body) => request('/api/org/settings', { method: 'PATCH', body }),
  listOrgUsers: () => request('/api/users'),
  createOrgUser: (body) => request('/api/users', { method: 'POST', body }),
  updateOrgUserRole: (userId, role) =>
    request(`/api/users/${userId}/role`, { method: 'PATCH', body: { role } }),
  getTeamActivity: () => request('/api/team/activity'),
  getAuditLogs: (limit = 50) => request(`/api/audit-logs?limit=${limit}`),
  getAdminOrganizations: () => request('/api/admin/organizations'),
  getAdminMetrics: () => request('/api/admin/metrics'),

  // Aggregate: there is no single "all candidates" backend endpoint --
  // candidates are only listable per-job (GET /api/jobs/<id>/candidates).
  // This fetches every job, then every job's candidates in parallel, and
  // merges them client-side, tagging each candidate with its job's title
  // so cross-job views (the Candidates and Pipeline pages) have context.
  listAllCandidatesWithJobs: async () => {
    try {
      const { candidates = [] } = await request('/api/candidates');
      const { jobs = [] } = await request('/api/jobs');
      return { jobs, candidates };
    } catch {
      const { jobs = [] } = await request('/api/jobs');
      const results = await Promise.all(
        jobs.map(async (job) => {
          try {
            const { candidates = [] } = await request(`/api/jobs/${job._id}/candidates`);
            return candidates.map((c) => ({ ...c, job_title: job.job_title, job_id: job._id }));
          } catch {
            return [];
          }
        })
      );
      return { jobs, candidates: results.flat() };
    }
  },

  // Pipeline
  completeInterview: (candidateId, body) =>
    request(`/api/candidates/${candidateId}/complete-interview`, { method: 'POST', body }),
  getPipelineLog: (candidateId) => request(`/api/candidates/${candidateId}/pipeline-log`),

  // Health
  health: () => request('/health', { auth: false }),
};

export { ApiError, getToken };
