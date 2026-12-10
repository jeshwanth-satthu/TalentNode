import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Bot, Send, Sparkles } from 'lucide-react';
import { api, ApiError } from '../lib/api';
import AppShell from '../components/AppShell';
import ScoreBadge from '../components/ScoreBadge';
import StatusPill from '../components/StatusPill';
import { Button, Input } from '../components/Field';

const SUGGESTIONS = [
  'Find the top five Python candidates',
  'Show candidates with React experience',
  'Compare two shortlisted candidates',
  'Show recruitment statistics this month',
  'Generate interview questions for a backend developer',
];

export default function AssistantPage() {
  const [query, setQuery] = useState('');
  const [messages, setMessages] = useState([
    {
      role: 'assistant',
      text: 'Hello! I am your authorized TalentNode Recruitment Assistant. Ask me about candidates, skills, comparisons, recruitment stats, or interview questions.',
      candidates: [],
    },
  ]);
  const [loading, setLoading] = useState(false);

  const sendQuery = async (text) => {
    const q = (text ?? query).trim();
    if (!q || loading) return;
    setMessages((prev) => [...prev, { role: 'user', text: q }]);
    setQuery('');
    setLoading(true);
    try {
      const res = await api.queryAssistant(q);
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          text: res.answer,
          candidates: res.candidates || [],
          questions: res.questions || null,
        },
      ]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          text: err instanceof ApiError ? err.message : 'Assistant request failed.',
          candidates: [],
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <AppShell>
      <div className="mb-5">
        <h1 className="font-display text-2xl font-semibold text-ink flex items-center gap-2">
          <Bot className="text-rail" size={24} /> AI Recruitment Assistant
        </h1>
        <p className="text-sm text-slate mt-1">
          Grounded strictly in your organization's authorized candidate and job records.
        </p>
      </div>

      {/* Suggestion Chips */}
      <div className="flex flex-wrap gap-2 mb-4">
        {SUGGESTIONS.map((s) => (
          <button
            key={s}
            onClick={() => sendQuery(s)}
            className="text-xs px-3 py-1.5 rounded-full bg-surface border border-border-soft text-slate hover:text-ink hover:border-rail transition-colors flex items-center gap-1"
          >
            <Sparkles size={12} className="text-rail" /> {s}
          </button>
        ))}
      </div>

      {/* Chat Container */}
      <div className="flex-1 bg-surface rounded-2xl border border-border-soft flex flex-col overflow-hidden min-h-[420px]">
        <div className="flex-1 p-5 space-y-4 overflow-y-auto max-h-[540px]">
          {messages.map((m, idx) => (
            <div key={idx} className={`flex flex-col ${m.role === 'user' ? 'items-end' : 'items-start'}`}>
              <div
                className={`max-w-2xl rounded-2xl px-4 py-3 text-sm whitespace-pre-line ${
                  m.role === 'user' ? 'bg-rail text-white' : 'bg-paper text-ink border border-border-soft'
                }`}
              >
                {m.text}
              </div>

              {m.candidates?.length > 0 && (
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 mt-2 w-full max-w-2xl">
                  {m.candidates.map((c) => (
                    <Link
                      key={c._id}
                      to={`/candidates/${c._id}`}
                      className="bg-white rounded-xl border border-border-soft p-3 hover:border-rail transition-colors flex items-center justify-between gap-2"
                    >
                      <div className="min-w-0">
                        <p className="text-xs font-semibold text-ink truncate">{c.candidate_name}</p>
                        <p className="text-[11px] text-slate truncate">{c.job_title}</p>
                        <div className="mt-1">
                          <StatusPill status={c.status} />
                        </div>
                      </div>
                      <ScoreBadge score={c.match_score} showLabel={false} />
                    </Link>
                  ))}
                </div>
              )}

              {m.questions && (
                <div className="mt-2 max-w-2xl bg-white rounded-xl border border-border-soft p-3.5 text-xs space-y-2">
                  <p className="font-semibold text-ink">Technical Questions:</p>
                  <ul className="list-disc list-inside text-slate space-y-1">
                    {(m.questions.technical_questions || []).map((q, i) => (
                      <li key={i}>{q}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          ))}
          {loading && <p className="text-xs text-slate">Querying authorized recruitment data…</p>}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            sendQuery();
          }}
          className="p-3 border-t border-border-soft bg-paper/50 flex gap-2"
        >
          <Input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Ask about candidates, skills, comparisons, or stats…"
            className="flex-1"
          />
          <Button type="submit" disabled={loading} className="flex items-center gap-1.5">
            <Send size={14} /> Send
          </Button>
        </form>
      </div>
    </AppShell>
  );
}

