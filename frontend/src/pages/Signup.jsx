import { useState } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { Building2, User } from 'lucide-react';
import { api, ApiError } from '../lib/api';
import { useAuth } from '../context/AuthContext';
import AuthLayout from '../components/AuthLayout';
import { Label, Input, Button } from '../components/Field';
import ErrorBanner from '../components/ErrorBanner';

export default function Signup() {
  const navigate = useNavigate();
  const { login } = useAuth();
  const [role, setRole] = useState('company');
  const [form, setForm] = useState({ full_name: '', company_name: '', email: '', password: '' });
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const update = (key) => (e) => setForm((f) => ({ ...f, [key]: e.target.value }));

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const payload =
        role === 'candidate'
          ? { role: 'candidate', full_name: form.full_name, email: form.email, password: form.password }
          : { role: 'company', ...form };

      await api.signup(payload);
      try {
        const data = await login(form.email, form.password);
        if (data?.role === 'candidate' || role === 'candidate') {
          navigate('/portal');
          return;
        }
        navigate('/dashboard');
      } catch {
        navigate('/login', { state: { justVerified: true } });
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Something went wrong. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  const isCandidate = role === 'candidate';

  return (
    <AuthLayout
      title={isCandidate ? 'Create your candidate account' : 'Create your company account'}
      subtitle={
        isCandidate
          ? 'Track your application status and access your AI voice interviews.'
          : 'Automate your recruitment pipeline in minutes.'
      }
    >
      {/* Role Selector */}
      <div className="grid grid-cols-2 gap-1.5 p-1 rounded-xl bg-slate-100 border border-slate-200 mb-5">
        <button
          type="button"
          onClick={() => {
            setRole('company');
            setError('');
          }}
          className={`flex items-center justify-center gap-2 py-2 px-3 rounded-lg text-xs font-semibold transition-all ${
            !isCandidate
              ? 'bg-white text-slate-900 shadow-xs border border-slate-200/80'
              : 'text-slate-500 hover:text-slate-800'
          }`}
        >
          <Building2 className="w-3.5 h-3.5" />
          <span>Company / HR</span>
        </button>
        <button
          type="button"
          onClick={() => {
            setRole('candidate');
            setError('');
          }}
          className={`flex items-center justify-center gap-2 py-2 px-3 rounded-lg text-xs font-semibold transition-all ${
            isCandidate
              ? 'bg-white text-slate-900 shadow-xs border border-slate-200/80'
              : 'text-slate-500 hover:text-slate-800'
          }`}
        >
          <User className="w-3.5 h-3.5" />
          <span>Candidate</span>
        </button>
      </div>

      <form onSubmit={handleSubmit} className="flex flex-col gap-4">
        <ErrorBanner message={error} />
        <div>
          <Label htmlFor="full_name">Full name</Label>
          <Input
            id="full_name"
            required
            value={form.full_name}
            onChange={update('full_name')}
            placeholder={isCandidate ? 'Alex Morgan' : 'Jane HR'}
          />
        </div>
        {!isCandidate && (
          <div>
            <Label htmlFor="company_name">Company name</Label>
            <Input
              id="company_name"
              required
              value={form.company_name}
              onChange={update('company_name')}
              placeholder="Acme Corp"
            />
          </div>
        )}
        <div>
          <Label htmlFor="email">{isCandidate ? 'Email' : 'Work email'}</Label>
          <Input
            id="email"
            type="email"
            required
            value={form.email}
            onChange={update('email')}
            placeholder={isCandidate ? 'you@example.com' : 'hr@company.com'}
          />
        </div>
        <div>
          <Label htmlFor="password">Password</Label>
          <Input
            id="password"
            type="password"
            required
            minLength={6}
            value={form.password}
            onChange={update('password')}
            placeholder="••••••••"
          />
        </div>
        <Button type="submit" disabled={loading} className="w-full mt-2">
          {loading
            ? 'Creating account…'
            : isCandidate
              ? 'Create candidate account'
              : 'Create company account'}
        </Button>
      </form>
      <p className="text-sm text-slate mt-6 text-center">
        Already have an account?{' '}
        <Link to="/login" className="font-medium" style={{ color: 'var(--color-rail)' }}>
          Log in
        </Link>
      </p>
    </AuthLayout>
  );
}
