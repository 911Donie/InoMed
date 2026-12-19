import React, { useState } from 'react';
import { Link, Route, Routes } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import {
  Activity,
  AlertTriangle,
  BookOpenCheck,
  Bot,
  Calendar,
  Home,
  Leaf,
  Mic,
  CheckCircle2,
  Clock,
  Download,
  FileText,
  HeartPulse,
  Lock,
  MessageSquare,
  PhoneCall,
  Pill,
  Printer,
  Shield,
  Stethoscope,
  Upload,
  UserCheck,
  ScanLine,
  Sun,
} from 'lucide-react';
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { PortalLayout, NavItem } from '../layouts/PortalLayout';
import { useAccessibility } from '../contexts/AccessibilityContext';
import { useAuth } from '../contexts/AuthContext';
import { api } from '../services/api';
import { PatientEHR, Prescription, RiskIndicator } from '../types/api';
import { Alert, Badge, Button, Card, Input, Select, StatCard } from '../components/ui/Primitives';
import { CheckIn } from '../features/careloop/CheckIn';
import { MyAIChoice, MyDay, StripCheck } from '../features/rehearsal/patient';
import { PatientHome } from '../features/careloop/PatientHome';
import { Remedies } from '../features/careloop/Remedies';
import { SayItBack } from '../features/careloop/SayItBack';
import { PreventionLibrary } from '../features/PreventionLibrary';
import { MyMedicines } from '../features/MyMedicines';
import { ChatAssistant } from '../features/ChatAssistant';
import { AppointmentMeta, drName } from '../features/common';
import { escapeHtml, printHtml } from '../utils/print';

export const PatientPortal: React.FC = () => {
  const { user, refreshProfile } = useAuth();
  const { t, language, lowBandwidth } = useAccessibility();
  const qc = useQueryClient();
  const locale = language === 'ta' ? 'ta-IN' : language === 'hi' ? 'hi-IN' : 'en-IN';
  /** Translates an API enum value via `prefix + value`; falls back to the raw value when no key exists. */
  const label = (prefix: string, v: string) => {
    const k = prefix + v;
    const s = t(k);
    return s === k ? v : s;
  };

  const { data: ehr, isLoading, error } = useQuery<PatientEHR>({
    queryKey: ['patient-ehr-me'],
    queryFn: async () => (await api.get('/patients/me/ehr')).data,
  });

  const { data: appointments = [] } = useQuery<any[]>({
    queryKey: ['appointments'],
    queryFn: async () => (await api.get('/appointments')).data,
  });

  const { data: reminders = [] } = useQuery<any[]>({
    queryKey: ['reminders'],
    queryFn: async () => (await api.get('/reminders')).data,
  });

  const { data: verifiedDoctors = [] } = useQuery<any[]>({
    queryKey: ['verified-doctors'],
    queryFn: async () => (await api.get('/doctors/verified')).data,
  });

  const { data: consents = [] } = useQuery<any[]>({
    queryKey: ['consents-me'],
    queryFn: async () => (await api.get('/consent/me')).data,
  });

  const { data: messages = [] } = useQuery<any[]>({
    queryKey: ['messages'],
    queryFn: async () => (await api.get('/messages')).data,
  });

  const { data: articles = [] } = useQuery<any[]>({
    queryKey: ['education-articles'],
    queryFn: async () => (await api.get('/education/articles')).data,
  });

  const patientId = ehr?.patient?.id;

  const { data: preventiveData } = useQuery<any>({
    queryKey: ['preventive-care', patientId],
    enabled: !!patientId,
    queryFn: async () => (await api.get(`/preventive-care/patient/${patientId}`)).data,
  });

  const { data: riskData } = useQuery<{ diagnostic_claim: boolean; disclaimer: string; indicators: RiskIndicator[] }>({
    queryKey: ['risk-indicators', patientId],
    enabled: !!patientId,
    queryFn: async () => (await api.get(`/ai/patients/${patientId}/risk-indicators`)).data,
  });

  const { data: auditLog = [] } = useQuery<any[]>({
    queryKey: ['patient-audit', patientId],
    enabled: !!patientId,
    queryFn: async () => (await api.get(`/patients/${patientId}/audit-log`)).data,
  });

  const navItems: NavItem[] = [
    { to: '/patient', label: t('cl_nav_today'), icon: <Home className="h-4 w-4" />, end: true },
    { to: '/patient/say-it-back', label: t('cl_nav_sib'), icon: <Mic className="h-4 w-4" />, group: t('cl_grp_between') },
    { to: '/patient/remedies', label: t('cl_nav_remedies'), icon: <Leaf className="h-4 w-4" /> },
    { to: '/patient/symptoms', label: t('cl_nav_checkin'), icon: <Stethoscope className="h-4 w-4" /> },
    { to: '/patient/medicines', label: t('myMedicines'), icon: <Pill className="h-4 w-4" /> },
    { to: '/patient/my-day', label: t('rh_nav_day'), icon: <Sun className="h-4 w-4" /> },
    { to: '/patient/strip-check', label: t('st_nav'), icon: <ScanLine className="h-4 w-4" /> },
    { to: '/patient/appointments', label: t('appointments'), icon: <Calendar className="h-4 w-4" />, group: t('cl_grp_care') },
    { to: '/patient/messages', label: t('messages'), icon: <MessageSquare className="h-4 w-4" /> },
    { to: '/patient/assistant', label: t('aiAssistant'), icon: <Bot className="h-4 w-4" /> },
    { to: '/patient/prevention', label: t('preventionLibrary'), icon: <BookOpenCheck className="h-4 w-4" /> },
    { to: '/patient/preventive', label: t('preventiveCare'), icon: <HeartPulse className="h-4 w-4" /> },
    { to: '/patient/numbers', label: t('cl_nav_numbers'), icon: <Activity className="h-4 w-4" />, group: t('cl_grp_record') },
    { to: '/patient/timeline', label: t('timeline'), icon: <Clock className="h-4 w-4" /> },
    { to: '/patient/prescriptions', label: t('prescriptions'), icon: <FileText className="h-4 w-4" /> },
    { to: '/patient/documents', label: t('documents'), icon: <FileText className="h-4 w-4" /> },
    { to: '/patient/consent', label: t('consentPrivacy'), icon: <Shield className="h-4 w-4" /> },
    { to: '/patient/profile', label: t('profileSecurity'), icon: <Lock className="h-4 w-4" /> },
  ];


  // Local interactive states
  const [rxHistoryGroup, setRxHistoryGroup] = useState<Prescription[] | null>(null);
  const [correctionText, setCorrectionText] = useState('');
  const [correctionRecordId, setCorrectionRecordId] = useState('');
  const [feedbackMsg, setFeedbackMsg] = useState<string | null>(null);

  const [uploadTitle, setUploadTitle] = useState('');
  const [uploadCat, setUploadCat] = useState('lab_report');
  const [uploadFile, setUploadFile] = useState<File | null>(null);

  const [apptDocId, setApptDocId] = useState('');
  const [apptDate, setApptDate] = useState('');
  const [apptType, setApptType] = useState('teleconsultation');
  const [apptReason, setApptReason] = useState('');

  const [vitalSbp, setVitalSbp] = useState('');
  const [vitalDbp, setVitalDbp] = useState('');
  const [vitalGlu, setVitalGlu] = useState('');


  const [msgRecipient, setMsgRecipient] = useState('');
  const [msgSubject, setMsgSubject] = useState('');
  const [msgBody, setMsgBody] = useState('');

  const [consentDocId, setConsentDocId] = useState('');
  const [consentPurpose, setConsentPurpose] = useState('');

  const [mfaSetup, setMfaSetup] = useState<{ secret: string; provisioning_uri: string } | null>(null);
  const [mfaConfirmCode, setMfaConfirmCode] = useState('');
  const [emgName, setEmgName] = useState('');
  const [emgPhone, setEmgPhone] = useState('');

  const handleDownloadDocument = async (docId: string) => {
    try {
      const linkRes = await api.get(`/documents/${docId}/download-link`);
      const dlRes = await api.get(linkRes.data.download_path, { responseType: 'blob' });
      const url = URL.createObjectURL(dlRes.data);
      const a = document.createElement('a');
      a.href = url;
      a.download = `unifiedcare_report_${docId}`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err: any) {
      setFeedbackMsg(err.response?.data?.detail || t('pt_download_failed'));
    }
  };

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!uploadFile || !patientId) return;
    const fd = new FormData();
    fd.append('patient_id', patientId);
    fd.append('title', uploadTitle);
    fd.append('category', uploadCat);
    fd.append('file', uploadFile);
    try {
      await api.post('/documents/upload', fd, { headers: { 'Content-Type': 'multipart/form-data' } });
      setFeedbackMsg(t('pt_upload_success'));
      setUploadTitle('');
      setUploadFile(null);
      qc.invalidateQueries({ queryKey: ['patient-ehr-me'] });
    } catch (err: any) {
      setFeedbackMsg(err.response?.data?.detail || t('pt_upload_rejected'));
    }
  };

  const handleBookAppointment = async (e: React.FormEvent) => {
    e.preventDefault();
    const docId = apptDocId || verifiedDoctors[0]?.id;
    if (!docId || !apptDate) return;
    const start = new Date(apptDate);
    const end = new Date(start.getTime() + 30 * 60000);
    try {
      await api.post('/appointments', {
        doctor_id: docId,
        scheduled_start: start.toISOString(),
        scheduled_end: end.toISOString(),
        appointment_type: apptType,
        reason: apptReason,
      });
      setFeedbackMsg(t('pt_appt_booked'));
      setApptReason('');
      qc.invalidateQueries({ queryKey: ['appointments'] });
    } catch (err: any) {
      setFeedbackMsg(err.response?.data?.detail || t('pt_appt_book_failed'));
    }
  };

  const handleLogVitals = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!patientId) return;
    try {
      await api.post('/vitals', {
        patient_id: patientId,
        systolic_bp: vitalSbp ? Number(vitalSbp) : null,
        diastolic_bp: vitalDbp ? Number(vitalDbp) : null,
        blood_glucose_mg_dl: vitalGlu ? Number(vitalGlu) : null,
        source: 'patient_home_log',
      });
      setVitalSbp('');
      setVitalDbp('');
      setVitalGlu('');
      setFeedbackMsg(t('pt_vitals_recorded'));
      qc.invalidateQueries({ queryKey: ['patient-ehr-me'] });
      qc.invalidateQueries({ queryKey: ['risk-indicators', patientId] });
    } catch (err: any) {
      setFeedbackMsg(err.response?.data?.detail || t('pt_vitals_failed'));
    }
  };

  const printPrescription = (rx: Prescription) => {
    const rows = rx.items
      .map(
        (i) => `<tr><td><b>${escapeHtml(i.medication_name)}</b>${i.purpose ? `<br><span class="muted">${escapeHtml(i.purpose)}</span>` : ''}</td>
<td>${escapeHtml(i.dosage)}</td><td>${escapeHtml(i.frequency)}${i.food_timing ? ` (${escapeHtml(t('food_' + i.food_timing))})` : ''}</td>
<td>${escapeHtml(t('pt_days_count', { n: i.duration_days }))}</td><td>${escapeHtml([i.special_instructions, i.precautions].filter(Boolean).join(' '))}</td></tr>`
      )
      .join('');
    const ok = printHtml(
      t('pt_print_rx_title', { version: rx.version_number }),
      `<div class="brand"><h1>${escapeHtml(t('pt_print_rx_heading'))}</h1><span class="muted">v${escapeHtml(rx.version_number)} • ${escapeHtml(label('pt_rx_status_', rx.status))}</span></div>
<p><b>${escapeHtml(t('pt_patient'))}:</b> ${escapeHtml(ehr?.patient.full_name)} &nbsp; <b>MRN:</b> ${escapeHtml(ehr?.patient.medical_record_number)}</p>
<p><b>${escapeHtml(t('pt_prescriber'))}:</b> ${escapeHtml(rx.creator_doctor_name ? drName(rx.creator_doctor_name) : t('pt_verified_clinician'))} &nbsp; <b>${escapeHtml(t('pt_issued'))}:</b> ${escapeHtml(new Date(rx.created_at).toLocaleString(locale))}
${rx.valid_until ? ` &nbsp; <b>${escapeHtml(t('pt_valid_until'))}:</b> ${escapeHtml(rx.valid_until)}` : ''}</p>
${rx.diagnosis_reference ? `<p><b>${escapeHtml(t('pt_for'))}:</b> ${escapeHtml(rx.diagnosis_reference)}</p>` : ''}
<table><thead><tr><th>${escapeHtml(t('pt_col_medicine'))}</th><th>${escapeHtml(t('pt_col_dose'))}</th><th>${escapeHtml(t('pt_col_frequency'))}</th><th>${escapeHtml(t('pt_col_duration'))}</th><th>${escapeHtml(t('notes'))}</th></tr></thead><tbody>${rows}</tbody></table>
${rx.instructions ? `<h2>${escapeHtml(t('pt_instructions'))}</h2><p>${escapeHtml(rx.instructions)}</p>` : ''}
<p class="muted" style="margin-top:20px">${escapeHtml(t('pt_signed_line', { status: rx.digital_signature_status, hash: (rx.signature_hash || '').slice(0, 16) }))}</p>`,
      { lang: language, printLabel: t('print') }
    );
    if (!ok) setFeedbackMsg(t('pt_allow_popups'));
  };

  const printEmergencyCard = () => {
    if (!ehr) return;
    const current = ehr.medications.filter((m) => m.is_current);
    const ok = printHtml(
      t('emergencyCard'),
      `<div class="card"><div class="brand"><h1>${escapeHtml(t('emergencyCard'))}</h1><span class="muted">InoMed</span></div>
<p class="big">${escapeHtml(ehr.patient.full_name)}</p>
<p><b>${escapeHtml(t('pt_blood_group'))}:</b> <span class="big">${escapeHtml(ehr.patient.blood_group)}</span> &nbsp; <b>${escapeHtml(t('pt_dob'))}:</b> ${escapeHtml(ehr.patient.date_of_birth || '—')} &nbsp; <b>MRN:</b> ${escapeHtml(ehr.patient.medical_record_number)}</p>
<h2>${escapeHtml(t('pt_allergies'))}</h2><p class="warn">${escapeHtml(ehr.allergies.filter((a) => a.is_active !== false).map((a) => `${a.allergen} (${a.reaction})`).join(', ') || t('pt_none_recorded'))}</p>
<h2>${escapeHtml(t('pt_conditions'))}</h2><p>${escapeHtml(ehr.diagnoses.filter((d) => d.clinical_status !== 'resolved').map((d) => d.condition_name).join(', ') || t('pt_none_recorded'))}</p>
<h2>${escapeHtml(t('pt_current_medicines'))}</h2><p>${escapeHtml(current.map((m) => `${m.medication_name} ${m.dosage} (${m.frequency})`).join('; ') || t('pt_none'))}</p>
<h2>${escapeHtml(t('pt_emergency_contact'))}</h2><p>${escapeHtml(ehr.patient.emergency_contact_name || '—')} ${ehr.patient.emergency_contact_relation ? '(' + escapeHtml(ehr.patient.emergency_contact_relation) + ')' : ''} — <b>${escapeHtml(ehr.patient.emergency_contact_phone || '—')}</b></p>
<p class="muted">${escapeHtml(t('pt_card_footer', { date: new Date().toLocaleDateString(locale) }))}</p></div>`,
      { lang: language, printLabel: t('print') }
    );
    if (!ok) setFeedbackMsg(t('pt_allow_popups'));
  };

  const chartData = (ehr?.vital_measurements || []).map((v) => ({
    date: new Date(v.measured_at).toLocaleDateString(locale),
    systolic: v.systolic_bp,
    diastolic: v.diastolic_bp,
    glucose: v.blood_glucose_mg_dl,
    cholesterol: v.total_cholesterol_mg_dl,
  }));

  if (isLoading) {
    return (
      <PortalLayout portalTitle={t('pt_portal_title')} navItems={navItems}>
        <p className="text-sm text-slate-600">{t('pt_loading')}</p>
      </PortalLayout>
    );
  }

  if (error || !ehr) {
    return (
      <PortalLayout portalTitle={t('pt_portal_title')} navItems={navItems}>
        <Alert tone="danger">{t('pt_load_error')}</Alert>
      </PortalLayout>
    );
  }

  return (
    <PortalLayout portalTitle={t('pt_portal_title')} navItems={navItems}>
      {feedbackMsg && (
        <div className="mb-4 flex items-center justify-between rounded-lg border border-sky-200 bg-sky-50 px-4 py-2.5 text-sm text-sky-900">
          <span>{feedbackMsg}</span>
          <button onClick={() => setFeedbackMsg(null)} className="text-xs font-semibold underline">
            {t('pt_dismiss')}
          </button>
        </div>
      )}

      <Routes>
        <Route index element={<PatientHome firstName={ehr.patient.full_name.replace(/^DEMO /, '').split(' ')[0]} />} />
        <Route
          path="numbers"
          element={
            <div className="space-y-6">
              <div className="flex flex-wrap items-center justify-between gap-4">
                <div>
                  <h1 className="text-2xl font-bold text-slate-900">
                    {t('pt_welcome', { name: ehr.patient.full_name })}
                  </h1>
                  <p className="text-sm text-slate-600">
                    MRN: <span className="font-mono font-semibold">{ehr.patient.medical_record_number}</span> • {t('pt_blood_group')}:{' '}
                    <span className="font-semibold">{ehr.patient.blood_group}</span> • {t('pt_district')}:{' '}
                    <span>{ehr.patient.district || t('pt_not_recorded')}</span>
                  </p>
                </div>
                {ehr.patient.emergency_contact_phone && (
                  <div className="flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-4 py-2 text-xs text-rose-900">
                    <PhoneCall className="h-4 w-4 text-rose-700" />
                    <div>
                      <p className="font-bold">{t('pt_emergency_contact')}: {ehr.patient.emergency_contact_name}</p>
                      <p>{ehr.patient.emergency_contact_phone} ({ehr.patient.emergency_contact_relation})</p>
                    </div>
                  </div>
                )}
              </div>

              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <StatCard
                  label={t('pt_stat_active_rx')}
                  value={ehr.prescriptions.filter((p) => p.status === 'active').length}
                  hint={t('pt_stat_active_rx_hint')}
                  icon={<Pill className="h-5 w-5" />}
                />
                <StatCard
                  label={t('pt_stat_upcoming_appts')}
                  value={appointments.filter((a) => a.status === 'scheduled').length}
                  hint={t('pt_stat_upcoming_hint')}
                  icon={<Calendar className="h-5 w-5" />}
                />
                <StatCard
                  label={t('pt_stat_reminders')}
                  value={reminders.filter((r) => !r.is_completed).length}
                  hint={t('pt_stat_reminders_hint')}
                  icon={<CheckCircle2 className="h-5 w-5" />}
                />
                <StatCard
                  label={t('pt_stat_allergies')}
                  value={ehr.allergies.length}
                  hint={ehr.allergies.map((a) => a.allergen).join(', ') || t('pt_none_recorded')}
                  icon={<AlertTriangle className="h-5 w-5" />}
                />
              </div>

              <div className="grid gap-3 sm:grid-cols-3">
                {[
                  { to: '/patient/symptoms', label: t('logSymptom'), icon: <Stethoscope className="h-5 w-5" />, tone: 'bg-rose-50 text-rose-700' },
                  { to: '/patient/medicines', label: t('todaysDoses'), icon: <Pill className="h-5 w-5" />, tone: 'bg-emerald-50 text-emerald-700' },
                  { to: '/patient/assistant', label: t('aiAssistant'), icon: <Bot className="h-5 w-5" />, tone: 'bg-sky-50 text-sky-700' },
                ].map((a) => (
                  <Link
                    key={a.to}
                    to={a.to}
                    className="card-surface flex items-center gap-3 rounded-xl border border-slate-200 bg-white p-4 text-sm font-semibold text-slate-900 shadow-sm transition hover:border-sky-300 hover:shadow"
                  >
                    <span className={`rounded-lg p-2 ${a.tone}`}>{a.icon}</span>
                    {a.label}
                  </Link>
                ))}
              </div>

              {/* Health Trends Chart or Lightweight Low-Bandwidth Table */}
              <Card>
                <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h2 className="text-base font-bold text-slate-900">{t('pt_trends_title')}</h2>
                    <p className="text-xs text-slate-500">{t('pt_trends_sub')}</p>
                  </div>
                  {lowBandwidth && <Badge tone="green">{t('pt_low_bw_active')}</Badge>}
                </div>
                {chartData.length === 0 ? (
                  <p className="text-sm text-slate-500">{t('pt_no_vitals')}</p>
                ) : lowBandwidth ? (
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead className="border-b border-slate-200 text-slate-500">
                        <tr>
                          <th className="py-2">{t('pt_col_date')}</th>
                          <th className="py-2">{t('pt_col_bp')}</th>
                          <th className="py-2">{t('pt_col_glucose')}</th>
                          <th className="py-2">{t('pt_col_cholesterol')}</th>
                        </tr>
                      </thead>
                      <tbody>
                        {chartData.map((d, idx) => (
                          <tr key={idx} className="border-b border-slate-100">
                            <td className="py-2">{d.date}</td>
                            <td className="py-2 font-medium">{d.systolic}/{d.diastolic}</td>
                            <td className="py-2">{d.glucose ?? t('pt_na')}</td>
                            <td className="py-2">{d.cholesterol ?? t('pt_na')}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <div className="h-72 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <LineChart data={chartData}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                        <XAxis dataKey="date" tick={{ fontSize: 12 }} />
                        <YAxis tick={{ fontSize: 12 }} />
                        <Tooltip />
                        <Legend />
                        <Line type="monotone" dataKey="systolic" name={t('pt_systolic_bp')} stroke="#4f5bc4" strokeWidth={2} />
                        <Line type="monotone" dataKey="diastolic" name={t('pt_diastolic_bp')} stroke="#2f8a59" strokeWidth={2} />
                        <Line type="monotone" dataKey="glucose" name={t('pt_col_glucose')} stroke="#b37800" strokeWidth={2} strokeDasharray="6 3" />
                      </LineChart>
                    </ResponsiveContainer>
                  </div>
                )}
              </Card>

              {/* Active Reminders & Early Risk Indicators Preview */}
              <div className="grid gap-6 lg:grid-cols-2">
                <Card>
                  <h2 className="mb-3 text-base font-bold text-slate-900">{t('pt_reminders_title')}</h2>
                  <div className="space-y-2.5">
                    {reminders.map((r) => (
                      <div key={r.id} className="flex items-center justify-between rounded-lg border border-slate-200 p-3 text-sm">
                        <div>
                          <div className="flex items-center gap-2">
                            <Badge tone={r.is_completed ? 'green' : 'blue'}>{label('pt_rem_', r.reminder_type)}</Badge>
                            <span className={r.is_completed ? 'line-through text-slate-400' : 'font-semibold text-slate-900'}>
                              {r.title}
                            </span>
                          </div>
                          <p className="mt-1 text-xs text-slate-600">{r.instructions}</p>
                        </div>
                        {!r.is_completed && (
                          <Button
                            size="sm"
                            variant="secondary"
                            onClick={async () => {
                              await api.post(`/reminders/${r.id}/complete`);
                              qc.invalidateQueries({ queryKey: ['reminders'] });
                            }}
                          >
                            {t('pt_done')}
                          </Button>
                        )}
                      </div>
                    ))}
                  </div>
                </Card>

                <Card>
                  <div className="mb-3 flex items-center justify-between">
                    <h2 className="text-base font-bold text-slate-900">{t('pt_risk_title')}</h2>
                    <Badge tone="amber">{t('pt_risk_badge')}</Badge>
                  </div>
                  <div className="space-y-2.5">
                    {(riskData?.indicators || []).slice(0, 4).map((ind, i) => (
                      <div key={i} className="rounded-lg border border-slate-200 p-3 text-xs">
                        <div className="flex items-center justify-between">
                          <span className="font-bold text-slate-900">{ind.indicator}</span>
                          <Badge tone={ind.clinician_review_required ? 'amber' : 'green'}>
                            {ind.clinician_review_required ? t('pt_clinician_review') : t('pt_within_range')}
                          </Badge>
                        </div>
                        <p className="mt-1 text-slate-700">
                          {t('pt_observed')}: <strong>{ind.observed_measurement}</strong> ({t('pt_ref')}: {ind.reference_range})
                        </p>
                        <p className="mt-0.5 text-slate-500">{ind.historical_trend} — {ind.recommended_next_step}</p>
                      </div>
                    ))}
                  </div>
                </Card>
              </div>
            </div>
          }
        />

        <Route
          path="timeline"
          element={
            <div className="space-y-6">
              <div className="grid gap-6 lg:grid-cols-3">
                <Card className="lg:col-span-2">
                  <h2 className="mb-4 text-lg font-bold text-slate-900">{t('pt_timeline_title')}</h2>
                  <div className="space-y-3">
                    {ehr.timeline.map((item) => (
                      <div key={item.id} className="border-l-2 border-sky-600 pl-4 py-1">
                        <div className="flex flex-wrap items-center gap-2 text-xs text-slate-500">
                          <span>{new Date(item.date).toLocaleString(locale)}</span>
                          <Badge tone="blue">{label('pt_ev_', item.event_type)}</Badge>
                        </div>
                        <p className="mt-1 text-sm font-bold text-slate-900">{item.title}</p>
                        <p className="text-xs font-medium text-teal-700">{item.subtitle}</p>
                        <p className="mt-1 text-xs text-slate-600">{item.details}</p>
                      </div>
                    ))}
                  </div>
                </Card>

                <div className="space-y-4">
                  <Card>
                    <h3 className="mb-3 text-sm font-bold text-slate-900">{t('pt_log_vitals')}</h3>
                    <form onSubmit={handleLogVitals} className="space-y-2.5">
                      <Input label={t('pt_systolic_label')} type="number" value={vitalSbp} onChange={(e) => setVitalSbp(e.target.value)} />
                      <Input label={t('pt_diastolic_label')} type="number" value={vitalDbp} onChange={(e) => setVitalDbp(e.target.value)} />
                      <Input label={t('pt_glucose_label')} type="number" value={vitalGlu} onChange={(e) => setVitalGlu(e.target.value)} />
                      <Button type="submit" className="w-full" size="sm">{t('pt_record_measurement')}</Button>
                    </form>
                  </Card>

                  <Card>
                    <h3 className="mb-2 text-sm font-bold text-slate-900">{t('pt_correction_title')}</h3>
                    <p className="mb-2 text-xs text-slate-500">{t('pt_correction_help')}</p>
                    <Select label={t('pt_select_record')} value={correctionRecordId} onChange={(e) => setCorrectionRecordId(e.target.value)}>
                      <option value="">{t('pt_choose_record')}</option>
                      {ehr.medical_records.map((r) => (
                        <option key={r.id} value={r.id}>{r.title} (v{r.version_number})</option>
                      ))}
                    </Select>
                    <textarea
                      className="mt-2 w-full rounded-lg border border-slate-300 p-2 text-xs"
                      rows={3}
                      placeholder={t('pt_correction_placeholder')}
                      value={correctionText}
                      onChange={(e) => setCorrectionText(e.target.value)}
                    />
                    <Button
                      size="sm"
                      className="mt-2 w-full"
                      onClick={async () => {
                        if (!correctionRecordId || !correctionText) return;
                        await api.post(`/medical-records/${correctionRecordId}/correction-requests`, {
                          requested_changes: correctionText,
                        });
                        setCorrectionText('');
                        setFeedbackMsg(t('pt_correction_submitted'));
                        qc.invalidateQueries({ queryKey: ['patient-ehr-me'] });
                      }}
                    >
                      {t('pt_submit_request')}
                    </Button>
                  </Card>
                </div>
              </div>
            </div>
          }
        />

        <Route
          path="prescriptions"
          element={
            <div className="space-y-4">
              <Alert tone="info" title={t('pt_rx_alert_title')}>
                {t('pt_rx_alert_body')}
              </Alert>
              {ehr.prescriptions.map((rx) => (
                <Card key={rx.id}>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <div className="flex items-center gap-2">
                        <h3 className="font-bold text-slate-900">
                          {rx.diagnosis_reference || t('pt_clinical_rx')} — v{rx.version_number}
                        </h3>
                        <Badge tone={rx.status === 'active' ? 'green' : 'amber'}>{label('pt_rx_status_', rx.status)}</Badge>
                      </div>
                      <p className="text-xs text-slate-500">
                        {t('pt_prescribed_by', { name: rx.creator_doctor_name ? drName(rx.creator_doctor_name) : t('pt_verified_clinician') })} • {new Date(rx.created_at).toLocaleString(locale)}
                      </p>
                    </div>
                    <div className="flex gap-2">
                      <Button size="sm" variant="outline" onClick={() => printPrescription(rx)}>
                        <Printer className="h-4 w-4" /> {t('print')}
                      </Button>
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={async () => {
                          const res = await api.get(`/prescriptions/group/${rx.prescription_group_id}`);
                          setRxHistoryGroup(res.data);
                        }}
                      >
                        {t('pt_view_history')}
                      </Button>
                    </div>
                  </div>
                  {rx.amendment_reason && (
                    <p className="mt-2 text-xs text-amber-800">{t('pt_amendment_reason')}: {rx.amendment_reason}</p>
                  )}
                  <div className="mt-3 overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead className="border-b border-slate-200 text-slate-500">
                        <tr>
                          <th className="py-1.5">{t('pt_col_medicine')}</th>
                          <th className="py-1.5">{t('pt_col_dose')}</th>
                          <th className="py-1.5">{t('pt_col_frequency')}</th>
                          <th className="py-1.5">{t('pt_col_duration')}</th>
                        </tr>
                      </thead>
                      <tbody>
                        {rx.items.map((item) => (
                          <React.Fragment key={item.id}>
                            <tr className="border-b border-slate-100">
                              <td className="py-1.5 font-semibold">{item.medication_name}</td>
                              <td className="py-1.5">{item.dosage}</td>
                              <td className="py-1.5">
                                {item.frequency}
                                {item.food_timing && <span className="text-slate-500"> • {t(`food_${item.food_timing}`)}</span>}
                              </td>
                              <td className="py-1.5">{t('pt_days_count', { n: item.duration_days })}</td>
                            </tr>
                            {(item.purpose || item.side_effects || item.precautions) && (
                              <tr className="border-b border-slate-100 bg-slate-50/60">
                                <td colSpan={4} className="px-2 py-1.5 text-[11px] text-slate-600">
                                  {item.purpose && <p><strong>{t('purpose')}:</strong> {item.purpose}</p>}
                                  {item.side_effects && <p><strong>{t('sideEffects')}:</strong> {item.side_effects}</p>}
                                  {item.precautions && <p><strong>{t('precautions')}:</strong> {item.precautions}</p>}
                                </td>
                              </tr>
                            )}
                          </React.Fragment>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </Card>
              ))}

              {rxHistoryGroup && (
                <Card className="border-sky-300 bg-sky-50/40">
                  <div className="mb-2 flex items-center justify-between">
                    <h3 className="text-sm font-bold text-slate-900">{t('pt_rx_history_title')}</h3>
                    <Button size="sm" variant="ghost" onClick={() => setRxHistoryGroup(null)}>{t('pt_close')}</Button>
                  </div>
                  <div className="space-y-2">
                    {rxHistoryGroup.map((v) => (
                      <div key={v.id} className="rounded border border-slate-200 bg-white p-3 text-xs">
                        <p className="font-bold">{t('pt_version', { n: v.version_number })} ({label('pt_rx_status_', v.status)}) — {new Date(v.created_at).toLocaleString(locale)}</p>
                        {v.amendment_reason && <p className="text-amber-700">{t('pt_reason')}: {v.amendment_reason}</p>}
                        <p className="mt-1">{v.items.map((i) => `${i.medication_name} ${i.dosage} (${i.frequency})`).join('; ')}</p>
                      </div>
                    ))}
                  </div>
                </Card>
              )}
            </div>
          }
        />

        <Route
          path="documents"
          element={
            <div className="grid gap-6 lg:grid-cols-3">
              <div className="space-y-4 lg:col-span-2">
                <Card>
                  <h2 className="mb-3 text-base font-bold text-slate-900">{t('pt_docs_title')}</h2>
                  <div className="space-y-2.5">
                    {ehr.documents.map((doc) => (
                      <div key={doc.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 p-3 text-sm">
                        <div>
                          <p className="font-semibold text-slate-900">{doc.title}</p>
                          <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-slate-500">
                            <Badge tone={doc.document_origin === 'patient_submitted' ? 'amber' : 'green'}>
                              {label('pt_origin_', doc.document_origin)}
                            </Badge>
                            <span>{doc.mime_type}</span>
                            <span>{(doc.file_size_bytes / 1024).toFixed(1)} KB</span>
                            <span>{t('pt_encrypted_at_rest')}</span>
                          </div>
                        </div>
                        <Button size="sm" variant="outline" onClick={() => handleDownloadDocument(doc.id)}>
                          <Download className="h-4 w-4" /> {t('pt_authorised_download')}
                        </Button>
                      </div>
                    ))}
                    {ehr.documents.length === 0 && <p className="text-sm text-slate-500">{t('pt_no_docs')}</p>}
                  </div>
                </Card>

                <Card>
                  <h2 className="mb-3 text-base font-bold text-slate-900">{t('pt_lab_results')}</h2>
                  <div className="space-y-2">
                    {ehr.laboratory_results.map((lab) => (
                      <div key={lab.id} className="flex items-center justify-between rounded-lg border border-slate-200 p-3 text-xs">
                        <div>
                          <p className="font-bold text-slate-900">{lab.test_name}</p>
                          <p className="text-slate-500">
                            {lab.lab_name} • {new Date(lab.collected_at).toLocaleDateString(locale)} • {t('pt_ref')}: {lab.reference_range_text}
                          </p>
                        </div>
                        <div className="text-right">
                          <p className="text-sm font-bold">{lab.result_text} {lab.unit}</p>
                          <Badge tone={lab.is_abnormal ? 'red' : 'green'}>{lab.is_abnormal ? t('pt_abnormal') : t('pt_normal')}</Badge>
                        </div>
                      </div>
                    ))}
                  </div>
                </Card>
              </div>

              <Card>
                <h3 className="mb-2 text-base font-bold text-slate-900">{t('pt_upload_title')}</h3>
                <p className="mb-3 text-xs text-slate-500">
                  {t('pt_upload_help')}
                </p>
                <form onSubmit={handleUpload} className="space-y-3">
                  <Input label={t('pt_doc_title')} required value={uploadTitle} onChange={(e) => setUploadTitle(e.target.value)} />
                  <Select label={t('pt_category')} value={uploadCat} onChange={(e) => setUploadCat(e.target.value)}>
                    <option value="lab_report">{t('pt_cat_lab_report')}</option>
                    <option value="imaging">{t('pt_cat_imaging')}</option>
                    <option value="discharge_summary">{t('pt_cat_discharge')}</option>
                  </Select>
                  <input
                    type="file"
                    accept=".pdf,.png,.jpg,.jpeg"
                    required
                    onChange={(e) => setUploadFile(e.target.files?.[0] || null)}
                    className="block w-full text-xs text-slate-600"
                  />
                  <Button type="submit" className="w-full">
                    <Upload className="h-4 w-4" /> {t('pt_encrypt_upload')}
                  </Button>
                </form>
              </Card>
            </div>
          }
        />

        <Route
          path="appointments"
          element={
            <div className="grid gap-6 lg:grid-cols-3">
              <Card className="lg:col-span-2">
                <h2 className="mb-3 text-base font-bold text-slate-900">{t('pt_your_appts')}</h2>
                <div className="space-y-3">
                  {appointments.map((a) => (
                    <div key={a.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 p-3 text-sm">
                      <div>
                        <p className="font-bold text-slate-900">{drName(a.doctor_name)} ({a.doctor_specialisation})</p>
                        <p className="text-xs text-slate-600">{new Date(a.scheduled_start).toLocaleString(locale)} • {label('pt_appt_type_', a.appointment_type)}</p>
                        <p className="text-xs text-slate-500">{a.reason}</p>
                        <AppointmentMeta appt={a} />
                      </div>
                      <div className="flex items-center gap-2">
                        <Badge tone={a.status === 'scheduled' ? 'blue' : a.status === 'cancelled' ? 'red' : 'green'}>
                          {label('pt_appt_status_', a.status)}
                        </Badge>
                        {a.status === 'scheduled' && (
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={async () => {
                              await api.patch(`/appointments/${a.id}`, { status: 'cancelled', cancellation_reason: 'Patient cancelled' });
                              qc.invalidateQueries({ queryKey: ['appointments'] });
                            }}
                          >
                            {t('pt_cancel')}
                          </Button>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              </Card>

              <Card>
                <h3 className="mb-3 text-base font-bold text-slate-900">{t('pt_book_appt')}</h3>
                <form onSubmit={handleBookAppointment} className="space-y-3">
                  <Select label={t('pt_verified_doctor')} value={apptDocId} onChange={(e) => setApptDocId(e.target.value)}>
                    {verifiedDoctors.map((d) => (
                      <option key={d.id} value={d.id}>{d.full_name} — {d.specialisation}</option>
                    ))}
                  </Select>
                  <Input label={t('pt_date_time')} type="datetime-local" required value={apptDate} onChange={(e) => setApptDate(e.target.value)} />
                  <Select label={t('pt_consult_mode')} value={apptType} onChange={(e) => setApptType(e.target.value)}>
                    <option value="teleconsultation">{t('pt_appt_type_teleconsultation')}</option>
                    <option value="in_person">{t('pt_appt_type_in_person')}</option>
                    <option value="rural_clinic">{t('pt_appt_type_rural_clinic')}</option>
                  </Select>
                  <Input label={t('pt_reason_visit')} required value={apptReason} onChange={(e) => setApptReason(e.target.value)} />
                  <Button type="submit" className="w-full">{t('pt_confirm_booking')}</Button>
                </form>
              </Card>
            </div>
          }
        />

        <Route
          path="preventive"
          element={
            <div className="space-y-6">
              <Alert tone="info" title={t('pt_prev_alert_title')}>
                {preventiveData?.educational_disclaimer || t('aiDisclaimer')}
              </Alert>
              <div className="grid gap-6 lg:grid-cols-2">
                <Card>
                  <h2 className="mb-3 text-base font-bold text-slate-900">{t('pt_prev_checklist')}</h2>
                  <div className="space-y-3">
                    {(preventiveData?.plans || []).map((p: any) => (
                      <div key={p.id} className="rounded-lg border border-slate-200 p-3 text-sm">
                        <div className="flex items-center justify-between">
                          <span className="font-bold text-slate-900">{language === 'ta' && p.title_ta ? p.title_ta : p.title_en}</span>
                          <Badge tone="green">{label('pt_prev_status_', p.status)}</Badge>
                        </div>
                        <p className="mt-1 text-xs text-slate-600">{language === 'ta' && p.description_ta ? p.description_ta : p.description_en}</p>
                        <p className="mt-1 text-xs text-slate-400">{t('pt_frequency')}: {p.recommended_frequency} • {p.source_guideline}</p>
                      </div>
                    ))}
                    {(preventiveData?.suggested_items || []).map((s: any, idx: number) => (
                      <div key={idx} className="rounded-lg border border-dashed border-sky-300 bg-sky-50/40 p-3 text-sm">
                        <div className="flex items-center justify-between">
                          <span className="font-semibold text-slate-900">{language === 'ta' && s.title_ta ? s.title_ta : s.title_en}</span>
                          <Badge tone="blue">{t('pt_suggested_badge')}</Badge>
                        </div>
                        <p className="mt-1 text-xs text-slate-600">{language === 'ta' && s.description_ta ? s.description_ta : s.description_en}</p>
                      </div>
                    ))}
                  </div>
                </Card>

                <Card>
                  <h2 className="mb-3 text-base font-bold text-slate-900">
                    {t('pt_articles_title')}
                  </h2>
                  <div className="space-y-3">
                    {articles.map((art) => (
                      <div key={art.id} className="rounded-lg border border-slate-200 p-3">
                        <Badge tone="blue">{art.category}</Badge>
                        <h3 className="mt-1.5 text-sm font-bold text-slate-900">
                          {language === 'ta' ? art.title_ta : art.title_en}
                        </h3>
                        <p className="mt-1 text-xs text-slate-700">{language === 'ta' ? art.content_ta : art.content_en}</p>
                        <p className="mt-1.5 text-[11px] font-medium text-teal-700">{t('pt_source')}: {art.source_citation}</p>
                      </div>
                    ))}
                  </div>
                </Card>
              </div>
            </div>
          }
        />

        <Route
          path="assistant"
          element={
            <div className="grid gap-6 lg:grid-cols-12">
              <div className="lg:col-span-8">
                <ChatAssistant patientId={patientId} />
              </div>
              <Card className="lg:col-span-4">
                <h3 className="mb-1 text-base font-bold text-slate-900">{t('pt_early_risk')}</h3>
                <p className="mb-3 text-[11px] text-slate-500">{t('aiDisclaimer')}</p>
                <div className="space-y-2.5">
                  {(riskData?.indicators || []).map((ind, i) => (
                    <div key={i} className="rounded-lg border border-slate-200 p-3 text-xs">
                      <p className="font-bold text-slate-900">{ind.indicator}</p>
                      <p className="mt-0.5 text-slate-700">{ind.observed_measurement} ({t('pt_ref')}: {ind.reference_range})</p>
                      <p className="mt-0.5 text-slate-500">{ind.reason_for_alert}</p>
                      <p className="mt-1 font-medium text-sky-800">{t('pt_next_step')}: {ind.recommended_next_step}</p>
                    </div>
                  ))}
                </div>
              </Card>
            </div>
          }
        />

        <Route path="symptoms" element={<CheckIn />} />
        <Route path="say-it-back" element={<SayItBack />} />
        <Route path="remedies" element={<Remedies />} />
        <Route path="my-day" element={<MyDay />} />
        <Route path="strip-check" element={<StripCheck />} />
        <Route path="prevention" element={<PreventionLibrary />} />
        <Route path="medicines" element={patientId ? <MyMedicines patientId={patientId} /> : null} />

        <Route
          path="consent"
          element={
            <div className="grid gap-6 lg:grid-cols-2">
              <MyAIChoice />
              <Card>
                <h2 className="mb-3 text-base font-bold text-slate-900">{t('pt_consent_title')}</h2>
                <form
                  className="mb-4 space-y-2.5 rounded-lg border border-slate-200 bg-slate-50 p-3"
                  onSubmit={async (e) => {
                    e.preventDefault();
                    const docId = consentDocId || verifiedDoctors[0]?.id;
                    if (!docId || !consentPurpose) return;
                    await api.post('/consent', { granted_to_doctor_id: docId, purpose: consentPurpose });
                    setConsentPurpose('');
                    qc.invalidateQueries({ queryKey: ['consents-me'] });
                  }}
                >
                  <Select label={t('pt_grant_access')} value={consentDocId} onChange={(e) => setConsentDocId(e.target.value)}>
                    {verifiedDoctors.map((d) => (
                      <option key={d.id} value={d.id}>{d.full_name} ({d.specialisation})</option>
                    ))}
                  </Select>
                  <Input label={t('pt_purpose')} required value={consentPurpose} onChange={(e) => setConsentPurpose(e.target.value)} placeholder={t('pt_purpose_placeholder')} />
                  <Button type="submit" size="sm">{t('pt_grant_consent')}</Button>
                </form>

                <div className="space-y-2">
                  {consents.map((c) => (
                    <div key={c.id} className="flex items-center justify-between rounded-lg border border-slate-200 p-3 text-xs">
                      <div>
                        <p className="font-bold text-slate-900">{c.doctor_name || c.hospital_name || t('pt_care_provider')}</p>
                        <p className="text-slate-600">{c.purpose}</p>
                        <Badge tone={c.status === 'granted' ? 'green' : 'red'}>{label('pt_consent_status_', c.status)}</Badge>
                      </div>
                      {c.status === 'granted' && (
                        <Button
                          size="sm"
                          variant="danger"
                          onClick={async () => {
                            await api.post(`/consent/${c.id}/revoke`);
                            qc.invalidateQueries({ queryKey: ['consents-me'] });
                          }}
                        >
                          {t('pt_revoke')}
                        </Button>
                      )}
                    </div>
                  ))}
                </div>
              </Card>

              <Card>
                <h2 className="mb-3 text-base font-bold text-slate-900">{t('pt_access_log_title')}</h2>
                <div className="space-y-2">
                  {auditLog.map((a) => (
                    <div key={a.id} className="flex items-center justify-between border-b border-slate-100 py-2 text-xs">
                      <div>
                        <p className="font-semibold text-slate-900">{a.actor_name} ({label('pt_role_', a.actor_role)})</p>
                        <p className="text-slate-500">{a.event_type} • {a.action}</p>
                      </div>
                      <div className="text-right">
                        <Badge tone={a.outcome === 'success' ? 'green' : 'red'}>{label('pt_outcome_', a.outcome)}</Badge>
                        <p className="mt-0.5 text-[11px] text-slate-400">{new Date(a.created_at).toLocaleString(locale)}</p>
                      </div>
                    </div>
                  ))}
                </div>
              </Card>
            </div>
          }
        />

        <Route
          path="messages"
          element={
            <div className="grid gap-6 lg:grid-cols-3">
              <Card className="lg:col-span-2">
                <h2 className="mb-3 text-base font-bold text-slate-900">{t('pt_messages_title')}</h2>
                <div className="space-y-2.5">
                  {messages.map((m) => (
                    <div key={m.id} className="rounded-lg border border-slate-200 p-3 text-sm">
                      <div className="flex justify-between text-xs text-slate-500">
                        <span><strong>{m.sender_name}</strong> → {m.recipient_name}</span>
                        <span>{new Date(m.created_at).toLocaleString(locale)}</span>
                      </div>
                      <p className="mt-1 font-semibold text-slate-900">{m.subject}</p>
                      <p className="mt-0.5 text-xs text-slate-700">{m.body}</p>
                    </div>
                  ))}
                </div>
              </Card>
              <Card>
                <h3 className="mb-3 text-base font-bold text-slate-900">{t('pt_send_message')}</h3>
                <form
                  className="space-y-3"
                  onSubmit={async (e) => {
                    e.preventDefault();
                    const recUid = msgRecipient || verifiedDoctors[0]?.user_id;
                    if (!recUid) return;
                    await api.post('/messages', { recipient_user_id: recUid, subject: msgSubject, body: msgBody });
                    setMsgSubject('');
                    setMsgBody('');
                    qc.invalidateQueries({ queryKey: ['messages'] });
                  }}
                >
                  <Select label={t('pt_verified_doctor')} value={msgRecipient} onChange={(e) => setMsgRecipient(e.target.value)}>
                    {verifiedDoctors.map((d) => (
                      <option key={d.user_id} value={d.user_id}>{d.full_name}</option>
                    ))}
                  </Select>
                  <Input label={t('pt_subject')} required value={msgSubject} onChange={(e) => setMsgSubject(e.target.value)} />
                  <textarea
                    className="w-full rounded-lg border border-slate-300 p-2 text-sm"
                    rows={4}
                    required
                    placeholder={t('pt_message_placeholder')}
                    value={msgBody}
                    onChange={(e) => setMsgBody(e.target.value)}
                  />
                  <Button type="submit" className="w-full">{t('pt_send_encrypted')}</Button>
                </form>
              </Card>
            </div>
          }
        />

        <Route
          path="profile"
          element={
            <div className="grid gap-6 lg:grid-cols-2">
              <Card>
                <h2 className="mb-3 text-base font-bold text-slate-900">{t('pt_profile_title')}</h2>
                <form
                  className="space-y-3"
                  onSubmit={async (e) => {
                    e.preventDefault();
                    await api.patch('/auth/me', {
                      emergency_contact_name: emgName || ehr.patient.emergency_contact_name,
                      emergency_contact_phone: emgPhone || ehr.patient.emergency_contact_phone,
                    });
                    setFeedbackMsg(t('pt_profile_updated'));
                    qc.invalidateQueries({ queryKey: ['patient-ehr-me'] });
                  }}
                >
                  <Input
                    label={t('pt_emg_name')}
                    defaultValue={ehr.patient.emergency_contact_name || ''}
                    onChange={(e) => setEmgName(e.target.value)}
                  />
                  <Input
                    label={t('pt_emg_phone')}
                    defaultValue={ehr.patient.emergency_contact_phone || ''}
                    onChange={(e) => setEmgPhone(e.target.value)}
                  />
                  <Button type="submit">{t('pt_save_profile')}</Button>
                </form>
              </Card>

              <Card className="lg:col-span-2 border-rose-200">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h2 className="text-base font-bold text-slate-900">{t('emergencyCard')}</h2>
                    <p className="text-xs text-slate-600">{t('pt_emergency_card_desc')}</p>
                  </div>
                  <Button variant="outline" onClick={printEmergencyCard}>
                    <Printer className="h-4 w-4" /> {t('print')}
                  </Button>
                </div>
              </Card>

              <Card>
                <div className="flex items-center justify-between">
                  <h2 className="text-base font-bold text-slate-900">{t('pt_mfa_title')}</h2>
                  <Badge tone={user?.mfa_enabled ? 'green' : 'amber'}>{user?.mfa_enabled ? t('pt_enabled') : t('pt_not_enabled')}</Badge>
                </div>
                <p className="mt-2 text-xs text-slate-600">{t('pt_mfa_desc')}</p>
                {!user?.mfa_enabled && !mfaSetup && (
                  <Button
                    className="mt-3"
                    onClick={async () => {
                      const res = await api.post('/auth/mfa/setup');
                      setMfaSetup(res.data);
                    }}
                  >
                    <UserCheck className="h-4 w-4" /> {t('pt_enable_mfa')}
                  </Button>
                )}
                {mfaSetup && (
                  <div className="mt-3 space-y-2 rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs">
                    <p>{t('pt_auth_secret')}: <code className="font-mono font-bold">{mfaSetup.secret}</code></p>
                    <Input label={t('pt_enter_code')} value={mfaConfirmCode} onChange={(e) => setMfaConfirmCode(e.target.value)} />
                    <Button
                      size="sm"
                      onClick={async () => {
                        await api.post('/auth/mfa/confirm', { code: mfaConfirmCode });
                        setMfaSetup(null);
                        await refreshProfile();
                        setFeedbackMsg(t('pt_mfa_enabled_msg'));
                      }}
                    >
                      {t('pt_verify_mfa')}
                    </Button>
                  </div>
                )}
              </Card>
            </div>
          }
        />
      </Routes>
    </PortalLayout>
  );
};

