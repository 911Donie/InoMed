import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Activity, Globe, Lock, ShieldCheck, Stethoscope, UserCheck } from 'lucide-react';
import { useAccessibility } from '../contexts/AccessibilityContext';
import { roleHomePath, useAuth } from '../contexts/AuthContext';
import { api } from '../services/api';
import { Alert, Badge, Button, Card, Input, Select } from '../components/ui/Primitives';

const DEMO_ACCOUNTS = [
  { label: 'Patient (DEMO)', email: 'patient.demo@unifiedcare.example', role: 'patient' },
  { label: 'Verified Doctor (DEMO)', email: 'doctor.verified@unifiedcare.example', role: 'doctor' },
  { label: 'Unverified Doctor (DEMO)', email: 'doctor.unverified@unifiedcare.example', role: 'doctor' },
  { label: 'Hospital Admin (DEMO)', email: 'hospital.demo@unifiedcare.example', role: 'hospital_admin' },
  { label: 'System Admin (DEMO)', email: 'admin.demo@unifiedcare.example', role: 'admin' },
];

export const AuthPage: React.FC = () => {
  const { login, verifyMfa } = useAuth();
  const { language, setLanguage, t } = useAccessibility();
  const navigate = useNavigate();

  const [mode, setMode] = useState<'login' | 'register' | 'reset'>('login');
  const [regRole, setRegRole] = useState<'patient' | 'doctor' | 'hospital'>('patient');

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [fullName, setFullName] = useState('');
  const [phone, setPhone] = useState('');
  const [licenseNo, setLicenseNo] = useState('');
  const [authority, setAuthority] = useState('');
  const [specialisation, setSpecialisation] = useState('General Medicine');
  const [qualifications, setQualifications] = useState('MBBS');

  const [hospitalName, setHospitalName] = useState('');
  const [hospRegNo, setHospRegNo] = useState('');
  const [hospAddress, setHospAddress] = useState('');
  const [hospCity, setHospCity] = useState('');
  const [hospState, setHospState] = useState('Tamil Nadu');

  const [mfaToken, setMfaToken] = useState<string | null>(null);
  const [mfaCode, setMfaCode] = useState('');
  const [resetToken, setResetToken] = useState('');
  const [newPassword, setNewPassword] = useState('');

  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setInfo(null);
    setSubmitting(true);
    try {
      const res = await login(email, password);
      if (res.mfa_required && res.mfa_token) {
        setMfaToken(res.mfa_token);
        setInfo('Multi-factor authentication is enabled. Enter the 6-digit authenticator code.');
      } else if (res.user) {
        navigate(roleHomePath(res.user.role));
      }
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Login failed. Verify your credentials.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleMfaSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!mfaToken) return;
    setError(null);
    setSubmitting(true);
    try {
      const res = await verifyMfa(mfaToken, mfaCode);
      if (res.user) navigate(roleHomePath(res.user.role));
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Invalid MFA code.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setInfo(null);
    setSubmitting(true);
    try {
      if (regRole === 'patient') {
        await api.post('/auth/register/patient', {
          email,
          password,
          full_name: fullName,
          phone_number: phone || null,
          preferred_language: language,
        });
      } else if (regRole === 'doctor') {
        await api.post('/auth/register/doctor', {
          email,
          password,
          full_name: fullName,
          phone_number: phone || null,
          preferred_language: language,
          medical_license_number: licenseNo,
          licensing_authority: authority,
          specialisation,
          qualifications,
          years_of_experience: 1,
        });
      } else {
        await api.post('/auth/register/hospital', {
          email,
          password,
          full_name: fullName,
          phone_number: phone || null,
          hospital_name: hospitalName,
          registration_number: hospRegNo,
          address: hospAddress,
          city: hospCity,
          state: hospState,
          hospital_phone: phone || '+91-422-0000000',
          hospital_email: email,
        });
      }
      setInfo('Registration successful. You may now sign in.');
      setMode('login');
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Registration failed.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleResetRequest = async () => {
    setError(null);
    setInfo(null);
    try {
      const res = await api.post('/auth/password-reset/request', { email });
      setInfo(
        res.data.dev_reset_token
          ? `Development reset token issued: ${res.data.dev_reset_token}`
          : res.data.message
      );
      if (res.data.dev_reset_token) setResetToken(res.data.dev_reset_token);
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Could not request reset.');
    }
  };

  const handleResetConfirm = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await api.post('/auth/password-reset/confirm', { token: resetToken, new_password: newPassword });
      setInfo('Password updated. Please sign in.');
      setMode('login');
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Reset failed.');
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-sky-50 via-white to-teal-50 px-4 py-8">
      <div className="mx-auto max-w-5xl">
        <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-sky-700 text-white shadow">
              <Activity className="h-6 w-6" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-slate-900">{t('appTitle')}</h1>
              <p className="text-xs text-slate-600">{t('tagline')}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => setLanguage(language === 'en' ? 'ta' : 'en')}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 shadow-sm hover:bg-slate-50"
          >
            <Globe className="h-4 w-4 text-sky-700" />
            {language === 'en' ? 'தமிழ் (Tamil)' : 'English'}
          </button>
        </div>

        <div className="grid gap-6 lg:grid-cols-12">
          {/* Left Panel: Auth Form */}
          <Card className="lg:col-span-7">
            <div className="mb-5 flex gap-2 border-b border-slate-200 pb-3">
              <Button variant={mode === 'login' ? 'primary' : 'ghost'} size="sm" onClick={() => { setMode('login'); setMfaToken(null); }}>
                Sign In
              </Button>
              <Button variant={mode === 'register' ? 'primary' : 'ghost'} size="sm" onClick={() => setMode('register')}>
                Register Account
              </Button>
              <Button variant={mode === 'reset' ? 'primary' : 'ghost'} size="sm" onClick={() => setMode('reset')}>
                Password Reset
              </Button>
            </div>

            {error && <div className="mb-4"><Alert tone="danger">{error}</Alert></div>}
            {info && <div className="mb-4"><Alert tone="info">{info}</Alert></div>}

            {mode === 'login' && !mfaToken && (
              <form onSubmit={handleLogin} className="space-y-4">
                <Input
                  id="login-email"
                  label="Email Address"
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="name@example.org"
                />
                <Input
                  id="login-password"
                  label="Password"
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••••••"
                />
                <Button type="submit" className="w-full" disabled={submitting}>
                  <Lock className="h-4 w-4" />
                  {submitting ? 'Signing in...' : 'Secure Sign In'}
                </Button>
              </form>
            )}

            {mode === 'login' && mfaToken && (
              <form onSubmit={handleMfaSubmit} className="space-y-4">
                <Input
                  id="mfa-code"
                  label="Authenticator 6-Digit Code"
                  required
                  value={mfaCode}
                  onChange={(e) => setMfaCode(e.target.value)}
                  placeholder="123456"
                />
                <Button type="submit" className="w-full" disabled={submitting}>
                  Verify MFA & Continue
                </Button>
              </form>
            )}

            {mode === 'register' && (
              <form onSubmit={handleRegister} className="space-y-3.5">
                <Select
                  id="reg-role"
                  label="Account Type"
                  value={regRole}
                  onChange={(e) => setRegRole(e.target.value as any)}
                >
                  <option value="patient">Patient</option>
                  <option value="doctor">Doctor (Requires Credential Verification)</option>
                  <option value="hospital">Hospital / Community Clinic</option>
                </Select>
                <div className="grid gap-3 sm:grid-cols-2">
                  <Input id="reg-name" label="Full Name" required value={fullName} onChange={(e) => setFullName(e.target.value)} />
                  <Input id="reg-phone" label="Phone Number" value={phone} onChange={(e) => setPhone(e.target.value)} />
                </div>
                <div className="grid gap-3 sm:grid-cols-2">
                  <Input id="reg-email" label="Email" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
                  <Input id="reg-pass" label="Password (min 8 chars)" type="password" required minLength={8} value={password} onChange={(e) => setPassword(e.target.value)} />
                </div>

                {regRole === 'doctor' && (
                  <div className="grid gap-3 rounded-lg border border-sky-100 bg-sky-50/50 p-3 sm:grid-cols-2">
                    <Input id="doc-lic" label="Medical License Number" required value={licenseNo} onChange={(e) => setLicenseNo(e.target.value)} />
                    <Input id="doc-auth" label="Licensing Authority" required value={authority} onChange={(e) => setAuthority(e.target.value)} />
                    <Input id="doc-spec" label="Specialisation" required value={specialisation} onChange={(e) => setSpecialisation(e.target.value)} />
                    <Input id="doc-qual" label="Qualifications" required value={qualifications} onChange={(e) => setQualifications(e.target.value)} />
                  </div>
                )}

                {regRole === 'hospital' && (
                  <div className="grid gap-3 rounded-lg border border-teal-100 bg-teal-50/50 p-3 sm:grid-cols-2">
                    <Input id="hosp-name" label="Hospital Name" required value={hospitalName} onChange={(e) => setHospitalName(e.target.value)} />
                    <Input id="hosp-reg" label="Registration Number" required value={hospRegNo} onChange={(e) => setHospRegNo(e.target.value)} />
                    <Input id="hosp-addr" label="Address" required value={hospAddress} onChange={(e) => setHospAddress(e.target.value)} />
                    <Input id="hosp-city" label="City" required value={hospCity} onChange={(e) => setHospCity(e.target.value)} />
                    <Input id="hosp-state" label="State" required value={hospState} onChange={(e) => setHospState(e.target.value)} />
                  </div>
                )}

                <Button type="submit" variant="secondary" className="w-full" disabled={submitting}>
                  Create Account
                </Button>
              </form>
            )}

            {mode === 'reset' && (
              <div className="space-y-4">
                <div className="flex gap-2 items-end">
                  <div className="flex-1">
                    <Input id="reset-email" label="Account Email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} />
                  </div>
                  <Button type="button" variant="outline" onClick={handleResetRequest}>
                    Request Token
                  </Button>
                </div>
                <form onSubmit={handleResetConfirm} className="space-y-3 border-t border-slate-200 pt-3">
                  <Input id="reset-tok" label="Single-Use Reset Token" required value={resetToken} onChange={(e) => setResetToken(e.target.value)} />
                  <Input id="reset-newpw" label="New Password" type="password" required minLength={8} value={newPassword} onChange={(e) => setNewPassword(e.target.value)} />
                  <Button type="submit" className="w-full">Confirm Password Reset</Button>
                </form>
              </div>
            )}
          </Card>

          {/* Right Panel: Synthetic Demo Environment & Security Pillars */}
          <div className="space-y-4 lg:col-span-5">
            <Card>
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-bold text-slate-900">Synthetic Demo Accounts</h2>
                <Badge tone="amber">DEMO ONLY</Badge>
              </div>
              <p className="mt-1 text-xs text-slate-600">
                Select any synthetic account below to explore role-isolated portals (password auto-filled for demonstration: <code className="rounded bg-slate-100 px-1">DemoPass#2026</code>).
              </p>
              <div className="mt-3 space-y-2">
                {DEMO_ACCOUNTS.map((acc) => (
                  <button
                    key={acc.email}
                    type="button"
                    onClick={() => {
                      setMode('login');
                      setMfaToken(null);
                      setEmail(acc.email);
                      setPassword('DemoPass#2026');
                    }}
                    className="flex w-full items-center justify-between rounded-lg border border-slate-200 px-3 py-2 text-left text-xs hover:border-sky-400 hover:bg-sky-50/50"
                  >
                    <div>
                      <p className="font-semibold text-slate-900">{acc.label}</p>
                      <p className="text-slate-500">{acc.email}</p>
                    </div>
                    <Badge tone="blue">{acc.role}</Badge>
                  </button>
                ))}
              </div>
            </Card>

            <Card className="bg-slate-900 text-white">
              <div className="flex items-center gap-2 text-teal-300">
                <ShieldCheck className="h-5 w-5" />
                <h3 className="text-sm font-bold">Core Security Guarantees</h3>
              </div>
              <ul className="mt-2.5 space-y-1.5 text-xs text-slate-300">
                <li className="flex items-center gap-2"><UserCheck className="h-3.5 w-3.5 text-sky-400" /> Argon2id hashing + TOTP MFA + append-only audit logs</li>
                <li className="flex items-center gap-2"><Stethoscope className="h-3.5 w-3.5 text-teal-400" /> Immutable versioned prescriptions & records</li>
                <li className="flex items-center gap-2"><Lock className="h-3.5 w-3.5 text-amber-300" /> Encrypted private document storage with expiring URLs</li>
              </ul>
            </Card>
          </div>
        </div>
      </div>
    </div>
  );
};

