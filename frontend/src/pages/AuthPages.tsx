import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ChevronDown, ClipboardCheck, Lock, Pill, ShieldCheck, Stethoscope, UserCheck } from 'lucide-react';
import { useAccessibility } from '../contexts/AccessibilityContext';
import { roleHomePath, useAuth } from '../contexts/AuthContext';
import { api } from '../services/api';
import { Alert, Badge, BrandMark, Button, Input, Select } from '../components/ui/Primitives';
import { LanguageSelect } from '../components/LanguageSelect';

interface SavedCredential {
  id: string;
  full_name: string;
  email: string;
  role: string;
  verification_status: string | null;
  password: string | null;
}

export const AuthPage: React.FC = () => {
  const { login, verifyMfa } = useAuth();
  const { language, t } = useAccessibility();
  const navigate = useNavigate();

  const [mode, setMode] = useState<'login' | 'register' | 'reset'>('login');
  const [regRole, setRegRole] = useState<'patient' | 'doctor' | 'hospital'>('patient');
  const [adminExists, setAdminExists] = useState<boolean | null>(null);
  const [savedCredentials, setSavedCredentials] = useState<SavedCredential[]>([]);

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [fullName, setFullName] = useState('');
  const [phone, setPhone] = useState('');
  const [licenseNo, setLicenseNo] = useState('');
  const [authority, setAuthority] = useState('');
  const [specialisation, setSpecialisation] = useState('');
  const [qualifications, setQualifications] = useState('');

  const [hospitalName, setHospitalName] = useState('');
  const [hospRegNo, setHospRegNo] = useState('');
  const [hospAddress, setHospAddress] = useState('');
  const [hospCity, setHospCity] = useState('');
  const [hospState, setHospState] = useState('');
  const [hospPhone, setHospPhone] = useState('');

  const [adminName, setAdminName] = useState('');
  const [adminEmail, setAdminEmail] = useState('');
  const [adminPassword, setAdminPassword] = useState('');

  const [mfaToken, setMfaToken] = useState<string | null>(null);
  const [mfaCode, setMfaCode] = useState('');
  const [resetToken, setResetToken] = useState('');
  const [newPassword, setNewPassword] = useState('');

  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const loadSavedCredentials = () => {
    api
      .get<SavedCredential[]>('/auth/dev-credentials')
      .then((res) => setSavedCredentials(res.data || []))
      .catch(() => setSavedCredentials([]));
  };

  useEffect(() => {
    api
      .get('/auth/setup-status')
      .then((res) => setAdminExists(Boolean(res.data?.admin_exists)))
      .catch(() => setAdminExists(true));
    loadSavedCredentials();
  }, []);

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
          hospital_phone: hospPhone,
          hospital_email: email,
        });
      }
      setInfo(t('au_register_success'));
      setMode('login');
      loadSavedCredentials();
    } catch (err: any) {
      setError(err.response?.data?.detail || t('au_err_register'));
    } finally {
      setSubmitting(false);
    }
  };

  const handleAdminSetup = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setInfo(null);
    setSubmitting(true);
    try {
      await api.post('/auth/setup-admin', {
        email: adminEmail,
        password: adminPassword,
        full_name: adminName,
        preferred_language: language,
      });
      setAdminExists(true);
      setEmail(adminEmail);
      setPassword('');
      setAdminName('');
      setAdminEmail('');
      setAdminPassword('');
      setMode('login');
      setInfo(t('au_admin_created'));
      loadSavedCredentials();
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
      loadSavedCredentials();
    } catch (err: any) {
      setError(err.response?.data?.detail || t('au_err_reset'));
    }
  };

  const [showSaved, setShowSaved] = useState(false);
  const subtitle = mode === 'login' ? t('lg_welcome_sub') : mode === 'register' ? t('lg_register_sub') : t('lg_reset_sub');

  return (
    <div className="relative min-h-screen overflow-hidden bg-slate-900">
      {/* Background photo with a left-side scrim so the form stays readable and the care team stays visible */}
      <div
        aria-hidden="true"
        className="absolute inset-0 bg-cover bg-[center_right_30%] lg:bg-center"
        style={{ backgroundImage: "url('/login-bg.jpg')" }}
      />
      <div aria-hidden="true" className="absolute inset-0 bg-slate-950/55 lg:bg-transparent lg:bg-gradient-to-r lg:from-slate-950/85 lg:via-slate-900/45 lg:to-transparent" />

      <div className="relative z-10 flex min-h-screen flex-col">
        <header className="mx-auto flex w-full max-w-7xl flex-wrap items-center justify-between gap-3 px-5 py-5 sm:px-8">
          <Link to="/" className="flex items-center gap-3">
            <BrandMark className="bg-white/15 ring-1 ring-white/30 backdrop-blur" />
            <div>
              <h1 className="text-lg font-semibold leading-tight text-white">{t('appTitle')}</h1>
              <p className="hidden text-xs text-sky-100/80 sm:block">{t('tagline')}</p>
            </div>
          </Link>
          <div className="rounded-md bg-white/90 px-1 py-0.5 shadow-sm backdrop-blur">
            <LanguageSelect />
          </div>
        </header>

        <main className="mx-auto grid w-full max-w-7xl flex-1 grid-cols-1 items-center gap-10 px-4 pb-10 sm:px-8 lg:grid-cols-12">
          <div className="min-w-0 space-y-6 lg:col-span-5">
            <div className="hidden text-white lg:block">
              <h2 className="text-4xl font-semibold leading-tight tracking-tight">{t('lg_hero_title')}</h2>
              <p className="mt-3 max-w-md text-base text-slate-200">{t('lg_hero_body')}</p>
              <ul className="mt-5 space-y-2.5 text-sm text-slate-100">
                {[
                  [<UserCheck key="a" className="h-4 w-4" />, t('lg_point_doctor')],
                  [<Pill key="b" className="h-4 w-4" />, t('lg_point_rx')],
                  [<ClipboardCheck key="c" className="h-4 w-4" />, t('lg_point_track')],
                ].map(([icon, text], i) => (
                  <li key={i} className="flex items-center gap-3">
                    <span className="flex h-7 w-7 items-center justify-center rounded-full bg-white/15 ring-1 ring-white/25">{icon}</span>
                    {text}
                  </li>
                ))}
              </ul>
            </div>

            {/* Auth card */}
            <div className="rounded-2xl bg-white/95 p-5 shadow-2xl ring-1 ring-black/5 backdrop-blur-md sm:p-7">
              <div className="mb-4">
                <h2 className="text-xl font-semibold text-slate-900">{mode === 'login' ? t('lg_welcome') : t(mode === 'register' ? 'au_tab_register' : 'au_tab_reset')}</h2>
                <p className="text-sm text-slate-500">{subtitle}</p>
              </div>

              <div role="tablist" className="mb-5 grid grid-cols-3 gap-1 rounded-lg bg-slate-100 p-1">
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
                    className={`truncate rounded-md px-1.5 py-1.5 text-xs font-medium transition-colors sm:px-2 sm:text-sm ${
                      mode === m ? 'bg-white text-sky-900 shadow-sm' : 'text-slate-500 hover:text-slate-800'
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
                    autoComplete="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="name@example.org"
                  />
                  <Input
                    id="login-password"
                    label={t('au_password')}
                    type="password"
                    autoComplete="current-password"
                    required
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="••••••••••••"
                  />
                  <Button type="submit" className="w-full py-2.5" disabled={submitting}>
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
                  <Select id="reg-role" label={t('au_account_type')} value={regRole} onChange={(e) => setRegRole(e.target.value as any)}>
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
                      <Input id="hosp-phone" label={t('au_hospital_phone')} required minLength={6} value={hospPhone} onChange={(e) => setHospPhone(e.target.value)} />
                    </div>
                  )}

                  <Button type="submit" variant="secondary" className="w-full" disabled={submitting}>
                    {t('au_create_account')}
                  </Button>
                </form>
              )}

              {mode === 'reset' && (
                <div className="space-y-4">
                  <div className="flex items-end gap-2">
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

              {/* Saved local accounts (development helper), collapsed so the form stays clean */}
              {savedCredentials.length > 0 && (
                <div className="mt-5 border-t border-slate-200 pt-3">
                  <button
                    type="button"
                    aria-expanded={showSaved}
                    onClick={() => setShowSaved(!showSaved)}
                    className="flex w-full items-center justify-between text-xs font-medium text-slate-600 hover:text-slate-900"
                  >
                    <span className="flex items-center gap-2">
                      {t('lg_saved_toggle', { n: savedCredentials.length })}
                      <Badge tone="amber">{t('au_saved_creds_badge')}</Badge>
                    </span>
                    <ChevronDown className={`h-4 w-4 transition-transform ${showSaved ? 'rotate-180' : ''}`} />
                  </button>
                  {showSaved && (
                    <div className="mt-2 max-h-56 space-y-1.5 overflow-y-auto pr-1">
                      {savedCredentials.map((acc) => (
                        <button
                          key={acc.id}
                          type="button"
                          onClick={() => {
                            setMode('login');
                            setMfaToken(null);
                            setEmail(acc.email);
                            setPassword(acc.password || '');
                          }}
                          className="flex w-full items-start justify-between gap-2 rounded-md border border-slate-200 px-3 py-2 text-left text-xs transition-colors hover:border-sky-300 hover:bg-sky-50/60"
                        >
                          <div className="min-w-0">
                            <p className="truncate font-medium text-slate-900">{acc.full_name}</p>
                            <p className="truncate text-slate-600">{acc.email}</p>
                            {acc.password ? (
                              <p className="mt-0.5 truncate font-mono text-[11px] text-slate-700">
                                {t('au_password')}: <span className="rounded bg-slate-100 px-1">{acc.password}</span>
                              </p>
                            ) : (
                              <p className="mt-0.5 text-[11px] text-amber-700">{t('au_saved_pw_unrecorded')}</p>
                            )}
                          </div>
                          <div className="flex shrink-0 flex-col items-end gap-1">
                            <Badge tone="neutral">{t(`ly_role_${acc.role}`)}</Badge>
                            {acc.verification_status && (
                              <Badge tone={acc.verification_status === 'approved' ? 'green' : acc.verification_status === 'rejected' ? 'red' : 'amber'}>
                                {acc.verification_status}
                              </Badge>
                            )}
                          </div>
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>

            {adminExists === false && (
              <div className="rounded-2xl bg-white/95 p-5 shadow-xl backdrop-blur-md">
                <div className="flex items-center justify-between">
                  <h2 className="text-sm font-semibold text-slate-900">{t('au_admin_setup_title')}</h2>
                  <Badge tone="blue">{t('au_admin_setup_badge')}</Badge>
                </div>
                <p className="mt-1 text-xs text-slate-600">{t('au_admin_setup_desc')}</p>
                <form onSubmit={handleAdminSetup} className="mt-3 space-y-2.5">
                  <Input id="admin-name" label={t('au_full_name')} required value={adminName} onChange={(e) => setAdminName(e.target.value)} />
                  <Input id="admin-email" label={t('au_email_address')} type="email" required value={adminEmail} onChange={(e) => setAdminEmail(e.target.value)} />
                  <Input id="admin-pass" label={t('au_password_min')} type="password" required minLength={8} value={adminPassword} onChange={(e) => setAdminPassword(e.target.value)} />
                  <Button type="submit" className="w-full" disabled={submitting}>
                    {t('au_admin_setup_btn')}
                  </Button>
                </form>
              </div>
            )}

            <ul className="flex flex-wrap gap-x-5 gap-y-1.5 text-[11px] text-slate-200">
              <li className="flex items-center gap-1.5"><ShieldCheck className="h-3.5 w-3.5 text-teal-300" /> {t('au_security_hashing')}</li>
              <li className="flex items-center gap-1.5"><Stethoscope className="h-3.5 w-3.5 text-teal-300" /> {t('au_security_records')}</li>
              <li className="flex items-center gap-1.5"><Lock className="h-3.5 w-3.5 text-teal-300" /> {t('au_security_storage')}</li>
            </ul>
          </div>
        </main>
      </div>
    </div>
  );
};
