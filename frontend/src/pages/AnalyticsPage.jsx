import { useEffect, useState } from 'react';
import { AlertTriangle, BarChart3, TrendingUp, Users, Briefcase, Clock } from 'lucide-react';
import { api, ApiError } from '../lib/api';
import AppShell from '../components/AppShell';
import Loading from '../components/Loading';
import ErrorBanner from '../components/ErrorBanner';

export default function AnalyticsPage() {
  const [overview, setOverview] = useState(null);
  const [bottlenecks, setBottlenecks] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    Promise.all([api.getAnalyticsOverview(), api.getAnalyticsBottlenecks()])
      .then(([ov, bn]) => {
        setOverview(ov);
        setBottlenecks(bn.bottlenecks || []);
      })
      .catch((err) => setError(err instanceof ApiError ? err.message : 'Could not load analytics.'))
      .finally(() => setLoading(false));
  }, []);

  const summary = overview?.summary || {};
  const funnel = overview?.funnel || [];
  const maxFunnel = Math.max(...funnel.map((f) => f.count), 1);

  return (
    <AppShell>
      <div className="mb-6">
        <h1 className="font-display text-2xl font-semibold text-ink">Recruitment Analytics</h1>
        <p className="text-sm text-slate mt-1">
          Real-time hiring funnel conversion, job-wise performance, and pipeline bottleneck analysis.
        </p>
      </div>

      <ErrorBanner message={error} />

      {loading ? (
        <Loading label="Computing recruitment analytics…" />
      ) : (
        <div className="flex flex-col gap-6">
          {/* KPI Grid */}
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="bg-surface rounded-xl border border-border-soft p-5">
              <div className="flex items-center justify-between text-slate text-xs font-medium">
                <span>Total Applications</span>
                <Users size={15} />
              </div>
              <p className="font-mono text-2xl font-bold text-ink mt-2">{summary.total_applications ?? 0}</p>
            </div>
            <div className="bg-surface rounded-xl border border-border-soft p-5">
              <div className="flex items-center justify-between text-slate text-xs font-medium">
                <span>Shortlisted / Ready</span>
                <Briefcase size={15} />
              </div>
              <p className="font-mono text-2xl font-bold text-ink mt-2">{summary.shortlisted_candidates ?? 0}</p>
            </div>
            <div className="bg-surface rounded-xl border border-border-soft p-5">
              <div className="flex items-center justify-between text-slate text-xs font-medium">
                <span>Interview Conversion</span>
                <TrendingUp size={15} />
              </div>
              <p className="font-mono text-2xl font-bold text-ink mt-2">{summary.interview_conversion_rate ?? 0}%</p>
            </div>
            <div className="bg-surface rounded-xl border border-border-soft p-5">
              <div className="flex items-center justify-between text-slate text-xs font-medium">
                <span>Avg Time-to-Hire</span>
                <Clock size={15} />
              </div>
              <p className="font-mono text-2xl font-bold text-ink mt-2">{summary.avg_time_to_hire_days ?? 14}d</p>
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            {/* Funnel Visualization */}
            <div className="lg:col-span-7 bg-surface rounded-xl border border-border-soft p-6">
              <div className="flex items-center gap-2 mb-4">
                <BarChart3 size={17} className="text-rail" />
                <h2 className="font-display font-semibold text-ink">Recruitment Funnel</h2>
              </div>
              <div className="space-y-3.5">
                {funnel.map((item) => {
                  const pct = Math.round((item.count / maxFunnel) * 100);
                  return (
                    <div key={item.stage}>
                      <div className="flex justify-between text-xs mb-1">
                        <span className="font-medium text-ink">{item.stage}</span>
                        <span className="font-mono font-semibold text-slate">{item.count}</span>
                      </div>
                      <div className="w-full h-3 rounded-full bg-paper overflow-hidden">
                        <div
                          className="h-full rounded-full bg-rail transition-all duration-500"
                          style={{ width: `${pct}%` }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>

            {/* Bottleneck Analysis */}
            <div className="lg:col-span-5 bg-surface rounded-xl border border-border-soft p-6">
              <div className="flex items-center gap-2 mb-4">
                <AlertTriangle size={17} className="text-amber-600" />
                <h2 className="font-display font-semibold text-ink">Bottleneck Analysis</h2>
              </div>
              {bottlenecks.length === 0 ? (
                <p className="text-xs text-slate">No pipeline bottlenecks detected right now.</p>
              ) : (
                <div className="space-y-3">
                  {bottlenecks.map((b, idx) => (
                    <div key={idx} className="p-3.5 rounded-xl bg-amber-50/70 border border-amber-200/80">
                      <div className="flex justify-between items-center">
                        <span className="text-xs font-semibold text-amber-950">{b.stage}</span>
                        <span className="text-xs font-mono font-bold text-amber-800">{b.count}</span>
                      </div>
                      <p className="text-xs text-amber-900/80 mt-1">{b.recommendation}</p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* Job-wise Stats Table */}
          <div className="bg-surface rounded-xl border border-border-soft overflow-hidden">
            <div className="p-5 border-b border-border-soft">
              <h2 className="font-display font-semibold text-ink">Job-wise Recruitment Statistics</h2>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-paper text-slate uppercase">
                  <tr>
                    <th className="px-5 py-3">Job Title</th>
                    <th className="px-5 py-3">Status</th>
                    <th className="px-5 py-3">Applicants</th>
                    <th className="px-5 py-3">Avg Match</th>
                    <th className="px-5 py-3">Interview Ready</th>
                    <th className="px-5 py-3">Advanced</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border-soft">
                  {(overview?.job_stats || []).map((j) => (
                    <tr key={j.job_id} className="hover:bg-paper/50">
                      <td className="px-5 py-3 font-medium text-ink">{j.job_title}</td>
                      <td className="px-5 py-3 capitalize text-slate">{j.status}</td>
                      <td className="px-5 py-3 font-mono">{j.applicants}</td>
                      <td className="px-5 py-3 font-mono">{j.avg_match_score}%</td>
                      <td className="px-5 py-3 font-mono">{j.interview_ready}</td>
                      <td className="px-5 py-3 font-mono">{j.advanced}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </AppShell>
  );
}

