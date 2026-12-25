import { useState } from 'react';
import { KeyRound, Shield, UserCheck, X } from 'lucide-react';
import { apiFetch, setStoredAuth } from '../lib/api';
import type { UserProfile } from '../types/api';

interface AuthModalProps {
  open: boolean;
  user: UserProfile | null;
  onClose: () => void;
  onLoginSuccess: (user: UserProfile) => void;
}

const DEMO_ACCOUNTS = [
  { username: 'admin', role: 'ADMINISTRATOR', pass: 'Admin@TrafficIQ2026' },
  { username: 'manager', role: 'TRAFFIC MANAGER', pass: 'Manager@TrafficIQ2026' },
  { username: 'analyst', role: 'DATA ANALYST', pass: 'Analyst@TrafficIQ2026' },
  { username: 'operator', role: 'OPERATIONS STAFF', pass: 'Operator@TrafficIQ2026' },
];

export function AuthModal({ open, user, onClose, onLoginSuccess }: AuthModalProps) {
  const [username, setUsername] = useState('admin');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  if (!open) return null;

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const res = await apiFetch('/api/auth/login', {
        method: 'POST',
        body: JSON.stringify({ username, password }),
      });
      setStoredAuth(res.access_token, res.user);
      onLoginSuccess(res.user);
      onClose();
    } catch (err: any) {
      setError(err.message || 'Authentication failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#172033]/40 backdrop-blur-xs p-4">
      <div className="w-full max-w-md bg-white rounded-2xl p-6 border border-[#E5EAF0] shadow-2xl">
        <div className="flex items-center justify-between border-b border-[#E5EAF0] pb-3.5 mb-4">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-xl bg-[#EFF6FF] flex items-center justify-center">
              <Shield className="w-4 h-4 text-[#2563EB]" />
            </div>
            <h2 className="text-base font-semibold text-[#172033]">
              {user ? 'Operator Profile & RBAC' : 'NagaraX Platform Authentication'}
            </h2>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded-lg text-[#64748B] hover:bg-[#F0F4F8] hover:text-[#172033] cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {user && (
          <div className="mb-4 p-3 rounded-xl bg-[#F0FDF4] border border-[#BBF7D0] text-xs space-y-1">
            <div className="flex items-center gap-2 text-[#16A34A] font-semibold">
              <UserCheck className="w-4 h-4" /> Signed in as {user.full_name}
            </div>
            <div className="text-[#64748B]">
              Username: <span className="text-[#172033] font-mono-num font-medium">{user.username}</span>
            </div>
            <div className="text-[#64748B]">
              Role: <span className="text-[#2563EB] font-semibold">{user.role}</span>
            </div>
            <div className="text-[#64748B]">Email: {user.email}</div>
          </div>
        )}

        <form onSubmit={handleLogin} className="space-y-3.5">
          <div>
            <label className="block text-xs font-medium text-[#172033] mb-1">Username</label>
            <input
              type="text"
              data-testid="login-username"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              className="w-full px-3 py-2 mobility-input text-sm"
              required
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-[#172033] mb-1">Password</label>
            <input
              type="password"
              data-testid="login-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Enter operator password"
              className="w-full px-3 py-2 mobility-input text-sm"
              required
            />
          </div>

          {error && (
            <div className="text-xs text-[#EF4444] bg-[#FEF2F2] border border-[#FECACA] p-2.5 rounded-xl">
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={loading}
            data-testid="login-submit"
            className="w-full py-2.5 rounded-xl bg-[#2563EB] hover:bg-[#1D4ED8] text-white font-semibold text-sm transition cursor-pointer disabled:opacity-50 shadow-xs"
          >
            {loading ? 'Authenticating...' : user ? 'Switch Account' : 'Sign In to NagaraX'}
          </button>
        </form>

        <div className="mt-5 pt-4 border-t border-[#E5EAF0]">
          <div className="flex items-center gap-1.5 text-xs text-[#64748B] font-medium mb-2.5">
            <KeyRound className="w-3.5 h-3.5 text-[#2563EB]" /> Seeded Evaluation Roles (Click to fill)
          </div>
          <div className="grid grid-cols-2 gap-2">
            {DEMO_ACCOUNTS.map((acc) => (
              <button
                key={acc.username}
                type="button"
                onClick={() => {
                  setUsername(acc.username);
                  setPassword(acc.pass);
                }}
                className="text-left p-2.5 rounded-xl bg-[#F5F7FA] border border-[#E5EAF0] hover:border-[#2563EB] text-[11px] cursor-pointer transition"
              >
                <div className="font-semibold text-[#172033]">{acc.role}</div>
                <div className="text-[#64748B] font-mono-num">{acc.username}</div>
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
