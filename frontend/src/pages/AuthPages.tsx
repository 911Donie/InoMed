import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Lock, ShieldCheck, Stethoscope, UserCheck } from 'lucide-react';
import { useAccessibility } from '../contexts/AccessibilityContext';
import { roleHomePath, useAuth } from '../contexts/AuthContext';
import { api } from '../services/api';
import { Alert, Badge, BrandMark, Button, Card, Input, Select } from '../components/ui/Primitives';
import { LanguageSelect } from '../components/LanguageSelect';

const DEMO_ACCOUNTS = [
  { labelKey: 'au_demo_patient', email: 'patient.demo@unifiedcare.example', role: 'patient' },
  { labelKey: 'au_demo_doctor_verified', email: 'doctor.verified@unifiedcare.example', role: 'doctor' },
  { labelKey: 'au_demo_doctor_unverified', email: 'doctor.unverified@unifiedcare.example', role: 'doctor' },
  { labelKey: 'au_demo_hospital_admin', email: 'hospital.demo@unifiedcare.example', role: 'hospital_admin' },
  { labelKey: 'au_demo_system_admin', email: 'admin.demo@unifiedcare.example', role: 'admin' },
];

export const AuthPage: React.FC = () => {
  const { login, verifyMfa } = useAuth();
  const { language, t } = useAccessibility();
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
        setInfo(t('au_mfa_prompt'));
      } else if (res.user) {
        navigate(roleHomePath(res.user.role));
      }
    } catch (err: any) {
      setError(err.response?.data?.detail || t('au_err_login'));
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
      setError(err.response?.data?.detail || t('au_err_mfa'));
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
      setInfo(t('au_register_success'));
      setMode('login');
    } catch (err: any) {
      setError(err.response?.data?.detail || t('au_err_register'));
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
          ? `${t('au_dev_token_issued')}: ${res.data.dev_reset_token}`
          : res.data.message
      );
      if (res.data.dev_reset_token) setResetToken(res.data.dev_reset_token);
    } catch (err: any) {
      setError(err.response?.data?.detail || t('au_err_reset_request'));
    }
  };

  const handleResetConfirm = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await api.post('/auth/password-reset/confirm', { token: resetToken, new_password: newPassword });
      setInfo(t('au_password_updated'));
      setMode('login');
    } catch (err: any) {
      setError(err.response?.data?.detail || t('au_err_reset'));
    }
  };

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-3 px-4 py-3.5">
          <div className="flex items-center gap-3">
            <BrandMark />
            <div>
              <h1 className="text-base font-semibold leading-tight text-slate-900">{t('appTitle')}</h1>
              <p className="text-xs text-slate-500">{t('tagline')}</p>
            </div>
          </div>
          <LanguageSelect />
        </div>
      </header>

      <div className="mx-auto max-w-5xl px-4 py-8">
        <div className="grid gap-6 lg:grid-cols-12">
          {/* Left Panel: Auth Form */}
          <Card className="lg:col-span-7 lg:self-start">
            <div role="tablist" className="-mx-5 -mt-5 mb-5 flex border-b border-slate-200 px-5">
              {([
                ['login', 'au_tab_signin'],
                ['register', 'au_tab_register'],
                ['reset', 'au_tab_reset'],
              ] as const).map(([m, key]) => (
                <button
                  key={m}
                  type="button"
                  role="tab"
                  aria-selected={mode === m}
                  onClick={() => {
                    setMode(m);
                    if (m === 'login') setMfaToken(null);
                  }}
                  className={`-mb-px border-b-2 px-3 py-3 text-sm transition-colors ${
                    mode === m
                      ? 'border-sky-700 font-medium text-sky-900'
                      : 'border-transparent text-slate-500 hover:text-slate-800'
                  }`}
                >
                  {t(key)}
                </button>
              ))}
            </div>

            {error && <div className="mb-4"><Alert tone="danger">{error}</Alert></div>}
            {info && <div className="mb-4"><Alert tone="info">{info}</Alert></div>}

            {mode === 'login' && !mfaToken && (
              <form onSubmit={handleLogin} className="space-y-4">
                <Input
                  id="login-email"
                  label={t('au_email_address')}
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="name@example.org"
                />
                <Input
                  id="login-password"
                  label={t('au_password')}
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••••••"
                />
                <Button type="submit" className="w-full" disabled={submitting}>
                  <Lock className="h-4 w-4" />
                  {submitting ? t('au_signing_in') : t('au_secure_signin')}
                </Button>
              </form>
            )}

            {mode === 'login' && mfaToken && (
              <form onSubmit={handleMfaSubmit} className="space-y-4">
                <Input
                  id="mfa-code"
                  label={t('au_mfa_code_label')}
                  required
                  value={mfaCode}
                  onChange={(e) => setMfaCode(e.target.value)}
                  placeholder="123456"
                />
                <Button type="submit" className="w-full" disabled={submitting}>
                  {t('au_verify_mfa')}
                </Button>
              </form>
            )}

            {mode === 'register' && (
              <form onSubmit={handleRegister} className="space-y-3.5">
                <Select
                  id="reg-role"
                  label={t('au_account_type')}
                  value={regRole}
                  onChange={(e) => setRegRole(e.target.value as any)}
                >
                  <option value="patient">{t('au_type_patient')}</option>
                  <option value="doctor">{t('au_type_doctor')}</option>
                  <option value="hospital">{t('au_type_hospital')}</option>
                </Select>
                <div className="grid gap-3 sm:grid-cols-2">
                  <Input id="reg-name" label={t('au_full_name')} required value={fullName} onChange={(e) => setFullName(e.target.value)} />
                  <Input id="reg-phone" label={t('au_phone')} value={phone} onChange={(e) => setPhone(e.target.value)} />
                </div>
                <div className="grid gap-3 sm:grid-cols-2">
                  <Input id="reg-email" label={t('au_email')} type="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
                  <Input id="reg-pass" label={t('au_password_min')} type="password" required minLength={8} value={password} onChange={(e) => setPassword(e.target.value)} />
                </div>

                {regRole === 'doctor' && (
                  <div className="grid gap-3 rounded-lg border border-sky-100 bg-sky-50/50 p-3 sm:grid-cols-2">
                    <Input id="doc-lic" label={t('au_license_no')} required value={licenseNo} onChange={(e) => setLicenseNo(e.target.value)} />
                    <Input id="doc-auth" label={t('au_licensing_authority')} required value={authority} onChange={(e) => setAuthority(e.target.value)} />
                    <Input id="doc-spec" label={t('au_specialisation')} required value={specialisation} onChange={(e) => setSpecialisation(e.target.value)} />
                    <Input id="doc-qual" label={t('au_qualifications')} required value={qualifications} onChange={(e) => setQualifications(e.target.value)} />
                  </div>
                )}

                {regRole === 'hospital' && (
                  <div className="grid gap-3 rounded-lg border border-teal-100 bg-teal-50/50 p-3 sm:grid-cols-2">
                    <Input id="hosp-name" label={t('au_hospital_name')} required value={hospitalName} onChange={(e) => setHospitalName(e.target.value)} />
                    <Input id="hosp-reg" label={t('au_registration_no')} required value={hospRegNo} onChange={(e) => setHospRegNo(e.target.value)} />
                    <Input id="hosp-addr" label={t('au_address')} required value={hospAddress} onChange={(e) => setHospAddress(e.target.value)} />
                    <Input id="hosp-city" label={t('au_city')} required value={hospCity} onChange={(e) => setHospCity(e.target.value)} />
                    <Input id="hosp-state" label={t('au_state')} required value={hospState} onChange={(e) => setHospState(e.target.value)} />
                  </div>
                )}

                <Button type="submit" variant="secondary" className="w-full" disabled={submitting}>
                  {t('au_create_account')}
                </Button>
              </form>
            )}

            {mode === 'reset' && (
              <div className="space-y-4">
                <div className="flex gap-2 items-end">
                  <div className="flex-1">
                    <Input id="reset-email" label={t('au_account_email')} type="email" value={email} onChange={(e) => setEmail(e.target.value)} />
                  </div>
                  <Button type="button" variant="outline" onClick={handleResetRequest}>
                    {t('au_request_token')}
                  </Button>
                </div>
                <form onSubmit={handleResetConfirm} className="space-y-3 border-t border-slate-200 pt-3">
                  <Input id="reset-tok" label={t('au_reset_token')} required value={resetToken} onChange={(e) => setResetToken(e.target.value)} />
                  <Input id="reset-newpw" label={t('au_new_password')} type="password" required minLength={8} value={newPassword} onChange={(e) => setNewPassword(e.target.value)} />
                  <Button type="submit" className="w-full">{t('au_confirm_reset')}</Button>
                </form>
              </div>
            )}
          </Card>

          {/* Right Panel: Synthetic Demo Environment & Security Pillars */}
          <div className="space-y-4 lg:col-span-5">
            <Card>
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-semibold text-slate-900">{t('au_demo_title')}</h2>
                <Badge tone="amber">{t('au_demo_only')}</Badge>
              </div>
              <p className="mt-1 text-xs text-slate-600">
                {t('au_demo_intro')} <code className="rounded bg-slate-100 px-1">DemoPass#2026</code>).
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
                    className="flex w-full items-center justify-between rounded-md border border-slate-200 px-3 py-2 text-left text-xs transition-colors hover:border-sky-300 hover:bg-sky-50/60"
                  >
                    <div>
                      <p className="font-medium text-slate-900">{t(acc.labelKey)}</p>
                      <p className="text-slate-500">{acc.email}</p>
                    </div>
                    <Badge tone="neutral">{t(`ly_role_${acc.role}`)}</Badge>
                  </button>
                ))}
              </div>
            </Card>

            <Card>
              <div className="flex items-center gap-2 text-slate-800">
                <ShieldCheck className="h-4 w-4 text-teal-600" />
                <h3 className="text-sm font-semibold">{t('au_security_title')}</h3>
              </div>
              <ul className="mt-3 space-y-2 text-xs text-slate-600">
                <li className="flex items-center gap-2"><UserCheck className="h-3.5 w-3.5 text-slate-400" /> {t('au_security_hashing')}</li>
                <li className="flex items-center gap-2"><Stethoscope className="h-3.5 w-3.5 text-slate-400" /> {t('au_security_records')}</li>
                <li className="flex items-center gap-2"><Lock className="h-3.5 w-3.5 text-slate-400" /> {t('au_security_storage')}</li>
              </ul>
            </Card>
          </div>
        </div>
      </div>
    </div>
  );
};

