import { useEffect, useState } from 'react';
import { Shield, Building2, Users, Briefcase, FileText } from 'lucide-react';
import { api, ApiError } from '../lib/api';
import AppShell from '../components/AppShell';
import Loading from '../components/Loading';
import ErrorBanner from '../components/ErrorBanner';

export default function SuperAdminPage() {
  const [metrics, setMetrics] = useState(null);
  const [orgs, setOrgs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    Promise.all([api.getAdminMetrics(), api.getAdminOrganizations()])
      .then(([m, o]) => {
        setMetrics(m);
        setOrgs(o.organizations || []);
      })
      .catch((err) => setError(err instanceof ApiError ? err.message : 'Access denied or failed to load metrics.'))
      .finally(() => setLoading(false));
  }, []);

  return (
    <AppShell>
      <div className="mb-6">
        <h1 className="font-display text-2xl font-semibold text-ink flex items-center gap-2">
          <Shield className="text-rail" size={22} /> Super Administrator Console
        </h1>
        <p className="text-sm text-slate mt-1">
          Platform-wide multi-tenant organization overview and system health metrics.
        </p>
      </div>

      <ErrorBanner message={error} />

      {loading ? (
        <Loading label="Loading platform telemetry…" />
      ) : (
        <div className="flex flex-col gap-6">
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="bg-surface rounded-xl border border-border-soft p-5">
              <p className="text-xs text-slate flex items-center justify-between">Organizations <Building2 size={14} /></p>
              <p className="font-mono text-2xl font-bold text-ink mt-2">{metrics?.total_organizations ?? 0}</p>
            </div>
            <div className="bg-surface rounded-xl border border-border-soft p-5">
              <p className="text-xs text-slate flex items-center justify-between">Total Users <Users size={14} /></p>
              <p className="font-mono text-2xl font-bold text-ink mt-2">{metrics?.total_users ?? 0}</p>
            </div>
            <div className="bg-surface rounded-xl border border-border-soft p-5">
              <p className="text-xs text-slate flex items-center justify-between">Total Jobs <Briefcase size={14} /></p>
              <p className="font-mono text-2xl font-bold text-ink mt-2">{metrics?.total_jobs ?? 0}</p>
            </div>
            <div className="bg-surface rounded-xl border border-border-soft p-5">
              <p className="text-xs text-slate flex items-center justify-between">Total Candidates <FileText size={14} /></p>
              <p className="font-mono text-2xl font-bold text-ink mt-2">{metrics?.total_candidates ?? 0}</p>
            </div>
          </div>

          <div className="bg-surface rounded-xl border border-border-soft overflow-hidden">
            <div className="p-5 border-b border-border-soft">
              <h2 className="font-display font-semibold text-ink">Tenant Organizations</h2>
            </div>
            <table className="w-full text-left text-xs">
              <thead className="bg-paper text-slate uppercase">
                <tr>
                  <th className="px-5 py-3">Organization</th>
                  <th className="px-5 py-3">Plan</th>
                  <th className="px-5 py-3">Users</th>
                  <th className="px-5 py-3">Jobs</th>
                  <th className="px-5 py-3">Candidates</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border-soft">
                {orgs.map((o) => (
                  <tr key={o._id}>
                    <td className="px-5 py-3 font-semibold text-ink">{o.name}</td>
                    <td className="px-5 py-3 capitalize text-slate">{o.plan || 'enterprise'}</td>
                    <td className="px-5 py-3 font-mono">{o.users_count ?? 0}</td>
                    <td className="px-5 py-3 font-mono">{o.jobs_count ?? 0}</td>
                    <td className="px-5 py-3 font-mono">{o.candidates_count ?? 0}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </AppShell>
  );
}

