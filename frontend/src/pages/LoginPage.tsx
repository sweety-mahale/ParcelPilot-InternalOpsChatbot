import React, { useState } from 'react';
import { useAuth } from '../lib/auth.tsx';
import { Package, Zap, Shield, BarChart3 } from 'lucide-react';

const DEMO_USERS = [
  { label: 'Support Agent (Rohit)', email: 'rohit@parcelpilot.com', password: 'rohit123' },
  { label: 'Operations (Maya)', email: 'maya@parcelpilot.com', password: 'maya123' },
  { label: 'Admin', email: 'admin@parcelpilot.com', password: 'admin123' },
];

export default function LoginPage() {
  const { login } = useAuth();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const handleLogin = async (e?: React.FormEvent, override?: { email: string; password: string }) => {
    e?.preventDefault();
    setError('');
    setLoading(true);
    try {
      await login(override?.email ?? email, override?.password ?? password);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Login failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#090b10] flex flex-col items-center justify-center p-4">
      {/* Background subtle radial gradient */}
      <div className="fixed inset-0 bg-[radial-gradient(ellipse_at_top,_var(--tw-gradient-stops))] from-slate-900/50 via-[#090b10] to-[#090b10] pointer-events-none" />

      <div className="relative w-full max-w-sm">
        {/* Logo + Title */}
        <div className="text-center mb-6">
          <div className="inline-flex items-center gap-2 mb-3">
            <div className="w-9 h-9 bg-slate-900 border border-slate-800 rounded-lg flex items-center justify-center shadow-md">
              <Package className="w-5 h-5 text-brand-500" />
            </div>
            <div className="text-left">
              <h1 className="text-lg font-bold text-white tracking-tight">ParcelPilot</h1>
              <p className="text-[10px] text-slate-500 font-medium uppercase tracking-wider">Internal Operations</p>
            </div>
          </div>
          <p className="text-slate-400 text-xs">Staff access portal. Sign in with authorized credentials.</p>
        </div>

        {/* Login card */}
        <div className="bg-[#0f121d] border border-slate-900 rounded-lg p-5 shadow-2xl shadow-black/80">
          <form onSubmit={handleLogin} className="space-y-4">
            <div>
              <label className="block text-[10px] uppercase tracking-wider font-semibold text-slate-500 mb-1">Email Address</label>
              <input
                type="email"
                value={email}
                onChange={e => setEmail(e.target.value)}
                placeholder="name@parcelpilot.com"
                className="w-full bg-[#141724] border border-slate-800 rounded-md text-sm text-slate-200 placeholder-slate-600 focus:outline-none focus:border-brand-500 focus:ring-1 focus:ring-brand-500 transition-all px-3 py-2"
                required
              />
            </div>
            <div>
              <label className="block text-[10px] uppercase tracking-wider font-semibold text-slate-500 mb-1">Password</label>
              <input
                type="password"
                value={password}
                onChange={e => setPassword(e.target.value)}
                placeholder="••••••••"
                className="w-full bg-[#141724] border border-slate-800 rounded-md text-sm text-slate-200 placeholder-slate-600 focus:outline-none focus:border-brand-500 focus:ring-1 focus:ring-brand-500 transition-all px-3 py-2"
                required
              />
            </div>

            {error && (
              <div className="text-red-400 text-xs bg-red-500/10 border border-red-500/20 rounded-md px-3 py-2">
                {error}
              </div>
            )}

            <button
              type="submit"
              className="w-full bg-brand-500 hover:bg-brand-600 active:scale-[0.98] text-white font-medium text-sm transition-all py-2 rounded-md focus:ring-2 focus:ring-brand-500 focus:ring-offset-2 focus:ring-offset-surface"
              disabled={loading}
            >
              {loading ? (
                <span className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
              ) : null}
              {loading ? 'Authenticating...' : 'Sign In'}
            </button>
          </form>

          {/* Divider */}
          <div className="relative my-4">
            <div className="absolute inset-0 flex items-center">
              <div className="w-full border-t border-slate-800/80" />
            </div>
            <div className="relative flex justify-center text-[10px] uppercase tracking-wider text-slate-600">
              <span className="px-2 bg-[#0f121d]">Quick demo login</span>
            </div>
          </div>

          {/* Demo buttons grid */}
          <div className="grid grid-cols-3 gap-1.5">
            {DEMO_USERS.map(u => (
              <button
                key={u.email}
                onClick={() => handleLogin(undefined, u)}
                disabled={loading}
                className="bg-slate-900/40 hover:bg-slate-900/85 border border-slate-950 hover:border-slate-800 rounded-md p-2 text-center transition-all duration-150"
              >
                <p className="font-semibold text-slate-200 text-[10px] leading-snug">{u.label.split(' ')[0]}</p>
                <p className="text-[9px] text-slate-500 font-medium leading-none mt-0.5">{u.label.includes('(') ? u.label.split('(')[1].replace(')', '') : 'Portal'}</p>
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
