import { useEffect, useState } from 'react';
import { Settings, Users, ShieldCheck, CheckCircle2, Briefcase } from 'lucide-react';
import { api, ApiError } from '../lib/api';
import AppShell from '../components/AppShell';
import Loading from '../components/Loading';
import ErrorBanner from '../components/ErrorBanner';
import { Button, Input, Label } from '../components/Field';

export default function SettingsPage() {
  const [org, setOrg] = useState(null);
  const [users, setUsers] = useState([]);
  const [teamActivity, setTeamActivity] = useState({ team: [], jobs: [] });
  const [logs, setLogs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const [newUser, setNewUser] = useState({ full_name: '', email: '', password: 'Welcome123!', role: 'recruiter' });

  const loadAll = async () => {
    setLoading(true);
    try {
      const [orgRes, uRes, lRes, actRes] = await Promise.all([
        api.getOrgSettings(),
        api.listOrgUsers(),
        api.getAuditLogs(25),
        api.getTeamActivity().catch(() => ({ team: [], jobs: [] })),
      ]);
      setOrg(orgRes.organization);
      setUsers(uRes.users || []);
      setLogs(lRes.logs || []);
      setTeamActivity(actRes || { team: [], jobs: [] });
      setError('');
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not load organization settings.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const handleSaveSettings = async (e) => {
    e.preventDefault();
    try {
      const res = await api.updateOrgSettings({
        name: org.name,
        settings: org.settings,
      });
      setOrg(res.organization);
      setNotice('Organization settings saved.');
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to update settings.');
    }
  };

  const handleAddUser = async (e) => {
    e.preventDefault();
    try {
      await api.createOrgUser(newUser);
      setNewUser({ full_name: '', email: '', password: 'Welcome123!', role: 'recruiter' });
      setNotice('Team member added.');
      loadAll();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to create user.');
    }
  };

  return (
    <AppShell>
      <div className="mb-6">
        <h1 className="font-display text-2xl font-semibold text-ink">Organization Settings & RBAC</h1>
        <p className="text-sm text-slate mt-1">
          Configure screening thresholds, manage team roles, and inspect security audit logs.
        </p>
      </div>

      <ErrorBanner message={error} />
      {notice && (
        <div className="mb-4 px-4 py-2.5 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs flex items-center gap-2">
          <CheckCircle2 size={15} /> {notice}
        </div>
      )}

      {loading ? (
        <Loading label="Loading settings…" />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          {/* Org Config */}
          <form onSubmit={handleSaveSettings} className="lg:col-span-5 bg-surface rounded-xl border border-border-soft p-6 flex flex-col gap-4 h-fit">
            <h2 className="font-display font-semibold text-ink flex items-center gap-2">
              <Settings size={17} className="text-rail" /> Organization & AI Thresholds
            </h2>
            <div>
              <Label>Organization Name</Label>
              <Input value={org?.name || ''} onChange={(e) => setOrg({ ...org, name: e.target.value })} />
            </div>
            <div>
              <Label>Minimum Interview Qualification Score (%)</Label>
              <Input
                type="number"
                min={0}
                max={100}
                value={org?.settings?.min_interview_score ?? 70}
                onChange={(e) =>
                  setOrg({ ...org, settings: { ...org.settings, min_interview_score: Number(e.target.value) } })
                }
              />
            </div>
            <label className="flex items-center gap-2 text-xs text-ink">
              <input
                type="checkbox"
                checked={org?.settings?.require_hr_approval_for_emails ?? true}
                onChange={(e) =>
                  setOrg({
                    ...org,
                    settings: { ...org.settings, require_hr_approval_for_emails: e.target.checked },
                  })
                }
              />
              Require Human HR Approval before sending candidate emails
            </label>
            <Button type="submit">Save Organization Settings</Button>
          </form>

          {/* Team Members */}
          <div className="lg:col-span-7 bg-surface rounded-xl border border-border-soft p-6 flex flex-col gap-4">
            <h2 className="font-display font-semibold text-ink flex items-center gap-2">
              <Users size={17} className="text-rail" /> Team & Role-Based Access
            </h2>

            <form onSubmit={handleAddUser} className="grid grid-cols-1 sm:grid-cols-4 gap-2">
              <Input required placeholder="Full name" value={newUser.full_name} onChange={(e) => setNewUser({ ...newUser, full_name: e.target.value })} />
              <Input required type="email" placeholder="Email" value={newUser.email} onChange={(e) => setNewUser({ ...newUser, email: e.target.value })} />
              <select
                value={newUser.role}
                onChange={(e) => setNewUser({ ...newUser, role: e.target.value })}
                className="rounded-lg border border-border-soft bg-paper px-2.5 py-2 text-xs text-ink"
              >
                <option value="recruiter">Recruiter</option>
                <option value="hiring_manager">Hiring Manager</option>
                <option value="hr_admin">HR Admin</option>
              </select>
              <Button type="submit">Invite User</Button>
            </form>

            <div className="divide-y divide-border-soft border-t border-border-soft pt-2">
              {users.map((u) => {
                const stats = (teamActivity.team || []).find((t) => t.user_id === u._id);
                return (
                  <div key={u._id} className="py-2.5 flex items-center justify-between gap-3 text-xs">
                    <div>
                      <p className="font-semibold text-ink">{u.full_name}</p>
                      <p className="text-slate">{u.email}</p>
                      {stats && (
                        <p className="text-[11px] text-slate mt-0.5">
                          Jobs added: <strong className="text-ink">{stats.jobs_added_count}</strong> · Assigned: <strong className="text-ink">{stats.jobs_assigned_count}</strong> · Candidates worked: <strong className="text-ink">{stats.candidates_worked_count}</strong>
                        </p>
                      )}
                    </div>
                    <span className="font-mono px-2.5 py-1 rounded-full bg-paper border border-border-soft text-ink capitalize shrink-0">
                      {u.role?.replace('_', ' ')}
                    </span>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Jobs Added by HR & Recruiter Assignments */}
          <div className="lg:col-span-12 bg-surface rounded-xl border border-border-soft p-6">
            <h2 className="font-display font-semibold text-ink flex items-center gap-2 mb-4">
              <Briefcase size={17} className="text-rail" /> Jobs Added by HR & Recruiter Workload
            </h2>
            {(teamActivity.jobs || []).length === 0 ? (
              <p className="text-xs text-slate">No jobs created yet.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="bg-paper text-slate uppercase">
                    <tr>
                      <th className="px-4 py-2.5">Job Title</th>
                      <th className="px-4 py-2.5">Added By (HR)</th>
                      <th className="px-4 py-2.5">Assigned Recruiter</th>
                      <th className="px-4 py-2.5">Status</th>
                      <th className="px-4 py-2.5">Candidates</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border-soft">
                    {teamActivity.jobs.map((j) => (
                      <tr key={j._id}>
                        <td className="px-4 py-2.5 font-medium text-ink">{j.job_title}</td>
                        <td className="px-4 py-2.5 text-slate">{j.created_by_name}</td>
                        <td className="px-4 py-2.5 text-ink font-medium">{j.assigned_recruiter_name}</td>
                        <td className="px-4 py-2.5 capitalize text-slate">{j.status}</td>
                        <td className="px-4 py-2.5 font-mono">{j.candidates_count}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          {/* Audit Logs */}
          <div className="lg:col-span-12 bg-surface rounded-xl border border-border-soft p-6">
            <h2 className="font-display font-semibold text-ink flex items-center gap-2 mb-4">
              <ShieldCheck size={17} className="text-rail" /> Security & Compliance Audit Logs
            </h2>
            {logs.length === 0 ? (
              <p className="text-xs text-slate">No audit events recorded yet.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="bg-paper text-slate uppercase">
                    <tr>
                      <th className="px-4 py-2.5">Action</th>
                      <th className="px-4 py-2.5">Actor Role</th>
                      <th className="px-4 py-2.5">Resource</th>
                      <th className="px-4 py-2.5">Timestamp</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border-soft">
                    {logs.map((l) => (
                      <tr key={l._id}>
                        <td className="px-4 py-2.5 font-mono text-ink">{l.action}</td>
                        <td className="px-4 py-2.5 text-slate">{l.actor_role}</td>
                        <td className="px-4 py-2.5 text-slate">{l.resource_type} ({l.resource_id || '—'})</td>
                        <td className="px-4 py-2.5 font-mono text-slate">{l.timestamp}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}
    </AppShell>
  );
}

