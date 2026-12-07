
import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../../lib/auth';
import { api } from '../../lib/api';

export default function Login() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const navigate = useNavigate();
  const { login } = useAuth();

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError('');

    try {
      // Backend expects form data: username and password
      const formData = new URLSearchParams();
      formData.append('username', email);
      formData.append('password', password);

      const response = await api.post('/auth/login', formData, {
        headers: {
          'Content-Type': 'application/x-www-form-urlencoded',
        },
      });

      const { access_token, user } = response.data;

      if (!access_token) {
        throw new Error('The login API did not return an access token.');
      }

      let profile = user;

      if (!profile?.id || !profile?.role) {
        localStorage.setItem('access_token', access_token);

        const meResponse = await api.get('/auth/me');
        profile = meResponse.data;
      }

      if (!profile?.id || !profile?.role) {
        localStorage.removeItem('access_token');
        localStorage.removeItem('user_role');

        throw new Error(
          'Login succeeded, but the authenticated user profile is incomplete. Please contact the administrator.'
        );
      }

      login(access_token, profile);
      navigate('/dashboard');

    } catch (err: any) {
      localStorage.removeItem('access_token');
      localStorage.removeItem('user_role');

      setError(
        err.response?.data?.detail ||
        err.message ||
        'Login failed. Please check your credentials.'
      );

    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center', background: 'var(--paper)', padding: '20px' }}>
      <div style={{ background: '#fff', padding: '40px', borderRadius: '12px', boxShadow: '0 4px 20px rgba(0,0,0,0.08)', width: '100%', maxWidth: '400px' }}>
        <div style={{ textAlign: 'center', marginBottom: '32px' }}>
          <div style={{ fontSize: '24px', fontWeight: 700, letterSpacing: '-0.5px', marginBottom: '8px' }}>
            SYS <span style={{ color: 'var(--indigo)' }}>AI</span>
          </div>
          <p style={{ color: 'var(--ink-light)', fontSize: '14px' }}>Sign in to your account</p>
        </div>

        {error && (
          <div style={{ background: '#FEE2E2', color: '#991B1B', padding: '12px', borderRadius: '8px', fontSize: '13px', marginBottom: '20px' }}>
            {error}
          </div>
        )}

        <form onSubmit={handleLogin} style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
          <div>
            <label style={{ display: 'block', fontSize: '13px', fontWeight: 600, color: 'var(--ink)', marginBottom: '6px' }}>Email Address</label>
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
              style={{ width: '100%', padding: '10px 14px', borderRadius: '8px', border: '1px solid var(--hairline)', fontSize: '14px', outline: 'none' }}
              placeholder="name@company.com"
            />
          </div>

          <div>
            <label style={{ display: 'block', fontSize: '13px', fontWeight: 600, color: 'var(--ink)', marginBottom: '6px' }}>Password</label>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              style={{ width: '100%', padding: '10px 14px', borderRadius: '8px', border: '1px solid var(--hairline)', fontSize: '14px', outline: 'none' }}
              placeholder="••••••••"
            />
          </div>

          <button
            type="submit"
            disabled={loading}
            style={{
              background: 'var(--indigo)',
              color: '#fff',
              border: 'none',
              padding: '12px',
              borderRadius: '8px',
              fontWeight: 600,
              fontSize: '14px',
              cursor: loading ? 'not-allowed' : 'pointer',
              opacity: loading ? 0.7 : 1,
              marginTop: '10px'
            }}
          >
            {loading ? 'Signing in...' : 'Sign In'}
          </button>
        </form>

        <div style={{ marginTop: '24px', paddingTop: '20px', borderTop: '1px solid var(--hairline, #e2e8f0)', textAlign: 'center' }}>
          <div style={{ fontSize: '11px', textTransform: 'uppercase', letterSpacing: '0.8px', color: '#64748b', fontWeight: 600, marginBottom: '12px' }}>
            {import.meta.env.DEV ? 'Development Test Mode' : 'Candidate Portal'}
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
            {import.meta.env.DEV && <button
              type="button"
              onClick={() => {
                login('demo-token-hr', { id: 'demo-hr', email: 'admin@sysai.com', full_name: 'SysIntelli HR Admin', role: 'HR_ADMIN' });
                navigate('/dashboard');
              }}
              style={{
                width: '100%',
                padding: '10px 14px',
                background: 'linear-gradient(135deg, #00A3E0 0%, #0284C7 100%)',
                color: '#fff',
                border: 'none',
                borderRadius: '8px',
                fontWeight: 600,
                fontSize: '13px',
                cursor: 'pointer',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                gap: '8px',
                boxShadow: '0 2px 6px rgba(0,163,224,0.25)'
              }}
            >
              <span>💼</span> Launch HR Demo (Development Only)
            </button>}

            <button
              type="button"
              onClick={() => {
                navigate('/candidate-view');
              }}
              style={{
                width: '100%',
                padding: '10px 14px',
                background: '#0F172A',
                color: '#38BDF8',
                border: '1px solid #1E293B',
                borderRadius: '8px',
                fontWeight: 600,
                fontSize: '13px',
                cursor: 'pointer',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                gap: '8px'
              }}
            >
              <span>🎓</span> Open Candidate Application Portal
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
