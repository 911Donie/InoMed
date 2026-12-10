import React, { useState } from 'react';
import { Link, Route, Routes } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import {
  Activity,
  AlertTriangle,
  BookOpenCheck,
  Bot,
  Calendar,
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
import { SymptomTracker } from '../features/SymptomTracker';
import { PreventionLibrary } from '../features/PreventionLibrary';
import { MyMedicines } from '../features/MyMedicines';
import { ChatAssistant } from '../features/ChatAssistant';
import { AppointmentMeta, drName } from '../features/common';
import { escapeHtml, printHtml } from '../utils/print';

export const PatientPortal: React.FC = () => {
  const { user, refreshProfile } = useAuth();
  const { t, language, lowBandwidth } = useAccessibility();
  const qc = useQueryClient();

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
    { to: '/patient', label: t('overview'), icon: <Activity className="h-4 w-4" />, end: true },
    { to: '/patient/timeline', label: t('timeline'), icon: <Clock className="h-4 w-4" /> },
    { to: '/patient/prescriptions', label: t('prescriptions'), icon: <FileText className="h-4 w-4" /> },
    { to: '/patient/medicines', label: t('myMedicines'), icon: <Pill className="h-4 w-4" /> },
    { to: '/patient/symptoms', label: t('symptomTracker'), icon: <Stethoscope className="h-4 w-4" /> },
    { to: '/patient/documents', label: t('documents'), icon: <FileText className="h-4 w-4" /> },
    { to: '/patient/appointments', label: t('appointments'), icon: <Calendar className="h-4 w-4" /> },
    { to: '/patient/prevention', label: t('preventionLibrary'), icon: <BookOpenCheck className="h-4 w-4" /> },
    { to: '/patient/preventive', label: t('preventiveCare'), icon: <HeartPulse className="h-4 w-4" /> },
    { to: '/patient/assistant', label: t('aiAssistant'), icon: <Bot className="h-4 w-4" /> },
    { to: '/patient/consent', label: t('consentPrivacy'), icon: <Shield className="h-4 w-4" /> },
    { to: '/patient/messages', label: t('messages'), icon: <MessageSquare className="h-4 w-4" /> },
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
      setFeedbackMsg(err.response?.data?.detail || 'Download failed.');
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
      setFeedbackMsg('Document encrypted and uploaded as patient-submitted record.');
      setUploadTitle('');
      setUploadFile(null);
      qc.invalidateQueries({ queryKey: ['patient-ehr-me'] });
    } catch (err: any) {
      setFeedbackMsg(err.response?.data?.detail || 'Upload rejected.');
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
      setFeedbackMsg('Appointment scheduled successfully.');
      setApptReason('');
      qc.invalidateQueries({ queryKey: ['appointments'] });
    } catch (err: any) {
      setFeedbackMsg(err.response?.data?.detail || 'Could not schedule appointment.');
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
      setFeedbackMsg('Home vitals recorded.');
      qc.invalidateQueries({ queryKey: ['patient-ehr-me'] });
      qc.invalidateQueries({ queryKey: ['risk-indicators', patientId] });
    } catch (err: any) {
      setFeedbackMsg(err.response?.data?.detail || 'Failed to log vitals.');
    }
  };

  const printPrescription = (rx: Prescription) => {
    const rows = rx.items
      .map(
        (i) => `<tr><td><b>${escapeHtml(i.medication_name)}</b>${i.purpose ? `<br><span class="muted">${escapeHtml(i.purpose)}</span>` : ''}</td>
<td>${escapeHtml(i.dosage)}</td><td>${escapeHtml(i.frequency)}${i.food_timing ? ` (${escapeHtml(t('food_' + i.food_timing))})` : ''}</td>
<td>${escapeHtml(i.duration_days)} days</td><td>${escapeHtml([i.special_instructions, i.precautions].filter(Boolean).join(' '))}</td></tr>`
      )
      .join('');
    const ok = printHtml(
      `Prescription v${rx.version_number}`,
      `<div class="brand"><h1>InoMed — Digital Prescription</h1><span class="muted">v${escapeHtml(rx.version_number)} • ${escapeHtml(rx.status)}</span></div>
<p><b>Patient:</b> ${escapeHtml(ehr?.patient.full_name)} &nbsp; <b>MRN:</b> ${escapeHtml(ehr?.patient.medical_record_number)}</p>
<p><b>Prescriber:</b> Dr. ${escapeHtml(rx.creator_doctor_name || 'Verified clinician')} &nbsp; <b>Issued:</b> ${escapeHtml(new Date(rx.created_at).toLocaleString())}
${rx.valid_until ? ` &nbsp; <b>Valid until:</b> ${escapeHtml(rx.valid_until)}` : ''}</p>
${rx.diagnosis_reference ? `<p><b>For:</b> ${escapeHtml(rx.diagnosis_reference)}</p>` : ''}
<table><thead><tr><th>Medicine</th><th>Dose</th><th>Frequency</th><th>Duration</th><th>Notes</th></tr></thead><tbody>${rows}</tbody></table>
${rx.instructions ? `<h2>Instructions</h2><p>${escapeHtml(rx.instructions)}</p>` : ''}
<p class="muted" style="margin-top:20px">Digitally signed (${escapeHtml(rx.digital_signature_status)}) • Signature ${escapeHtml((rx.signature_hash || '').slice(0, 16))}…</p>`
    );
    if (!ok) setFeedbackMsg('Allow pop-ups to print.');
  };

  const printEmergencyCard = () => {
    if (!ehr) return;
    const current = ehr.medications.filter((m) => m.is_current);
    const ok = printHtml(
      'Emergency Health Card',
      `<div class="card"><div class="brand"><h1>Emergency Health Card</h1><span class="muted">InoMed</span></div>
<p class="big">${escapeHtml(ehr.patient.full_name)}</p>
<p><b>Blood group:</b> <span class="big">${escapeHtml(ehr.patient.blood_group)}</span> &nbsp; <b>DOB:</b> ${escapeHtml(ehr.patient.date_of_birth || '—')} &nbsp; <b>MRN:</b> ${escapeHtml(ehr.patient.medical_record_number)}</p>
<h2>Allergies</h2><p class="warn">${escapeHtml(ehr.allergies.filter((a) => a.is_active !== false).map((a) => `${a.allergen} (${a.reaction})`).join(', ') || 'None recorded')}</p>
<h2>Conditions</h2><p>${escapeHtml(ehr.diagnoses.filter((d) => d.clinical_status !== 'resolved').map((d) => d.condition_name).join(', ') || 'None recorded')}</p>
<h2>Current medicines</h2><p>${escapeHtml(current.map((m) => `${m.medication_name} ${m.dosage} (${m.frequency})`).join('; ') || 'None')}</p>
<h2>Emergency contact</h2><p>${escapeHtml(ehr.patient.emergency_contact_name || '—')} ${ehr.patient.emergency_contact_relation ? '(' + escapeHtml(ehr.patient.emergency_contact_relation) + ')' : ''} — <b>${escapeHtml(ehr.patient.emergency_contact_phone || '—')}</b></p>
<p class="muted">In an emergency call 108 / 112. Printed ${escapeHtml(new Date().toLocaleDateString())}.</p></div>`
    );
    if (!ok) setFeedbackMsg('Allow pop-ups to print.');
  };

  const chartData = (ehr?.vital_measurements || []).map((v) => ({
    date: new Date(v.measured_at).toLocaleDateString(),
    systolic: v.systolic_bp,
    diastolic: v.diastolic_bp,
    glucose: v.blood_glucose_mg_dl,
    cholesterol: v.total_cholesterol_mg_dl,
  }));

  if (isLoading) {
    return (
      <PortalLayout portalTitle="Patient Portal" navItems={navItems}>
        <p className="text-sm text-slate-600">Loading your unified electronic health record...</p>
      </PortalLayout>
    );
  }

  if (error || !ehr) {
    return (
      <PortalLayout portalTitle="Patient Portal" navItems={navItems}>
        <Alert tone="danger">Could not load patient health record.</Alert>
      </PortalLayout>
    );
  }

  return (
    <PortalLayout portalTitle="Patient Portal" navItems={navItems}>
      {feedbackMsg && (
        <div className="mb-4 flex items-center justify-between rounded-lg border border-sky-200 bg-sky-50 px-4 py-2.5 text-sm text-sky-900">
          <span>{feedbackMsg}</span>
          <button onClick={() => setFeedbackMsg(null)} className="text-xs font-semibold underline">
            Dismiss
          </button>
        </div>
      )}

      <Routes>
        <Route
          index
          element={
            <div className="space-y-6">
              <div className="flex flex-wrap items-center justify-between gap-4">
                <div>
                  <h1 className="text-2xl font-bold text-slate-900">
                    {language === 'ta' ? `வணக்கம், ${ehr.patient.full_name}` : `Welcome, ${ehr.patient.full_name}`}
                  </h1>
                  <p className="text-sm text-slate-600">
                    MRN: <span className="font-mono font-semibold">{ehr.patient.medical_record_number}</span> • Blood Group:{' '}
                    <span className="font-semibold">{ehr.patient.blood_group}</span> • District:{' '}
                    <span>{ehr.patient.district || 'Not recorded'}</span>
                  </p>
                </div>
                {ehr.patient.emergency_contact_phone && (
                  <div className="flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-4 py-2 text-xs text-rose-900">
                    <PhoneCall className="h-4 w-4 text-rose-700" />
                    <div>
                      <p className="font-bold">Emergency Contact: {ehr.patient.emergency_contact_name}</p>
                      <p>{ehr.patient.emergency_contact_phone} ({ehr.patient.emergency_contact_relation})</p>
                    </div>
                  </div>
                )}
              </div>

              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <StatCard
                  label="Active Prescriptions"
                  value={ehr.prescriptions.filter((p) => p.status === 'active').length}
                  hint="Doctor-signed only"
                  icon={<Pill className="h-5 w-5" />}
                />
                <StatCard
                  label="Upcoming Appointments"
                  value={appointments.filter((a) => a.status === 'scheduled').length}
                  hint="In-person & teleconsult"
                  icon={<Calendar className="h-5 w-5" />}
                />
                <StatCard
                  label="Pending Reminders"
                  value={reminders.filter((r) => !r.is_completed).length}
                  hint="Medicines, labs & vaccines"
                  icon={<CheckCircle2 className="h-5 w-5" />}
                />
                <StatCard
                  label="Known Allergies"
                  value={ehr.allergies.length}
                  hint={ehr.allergies.map((a) => a.allergen).join(', ') || 'None recorded'}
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
                    <h2 className="text-base font-bold text-slate-900">Historical Health Trends</h2>
                    <p className="text-xs text-slate-500">Observed blood pressure and blood glucose measurements</p>
                  </div>
                  {lowBandwidth && <Badge tone="green">Low-Bandwidth Table Active</Badge>}
                </div>
                {chartData.length === 0 ? (
                  <p className="text-sm text-slate-500">No vital measurements recorded yet.</p>
                ) : lowBandwidth ? (
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead className="border-b border-slate-200 text-slate-500">
                        <tr>
                          <th className="py-2">Date</th>
                          <th className="py-2">BP (mmHg)</th>
                          <th className="py-2">Glucose (mg/dL)</th>
                          <th className="py-2">Cholesterol</th>
                        </tr>
                      </thead>
                      <tbody>
                        {chartData.map((d, idx) => (
                          <tr key={idx} className="border-b border-slate-100">
                            <td className="py-2">{d.date}</td>
                            <td className="py-2 font-medium">{d.systolic}/{d.diastolic}</td>
                            <td className="py-2">{d.glucose ?? 'N/A'}</td>
                            <td className="py-2">{d.cholesterol ?? 'N/A'}</td>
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
                        <Line type="monotone" dataKey="systolic" name="Systolic BP" stroke="#0369a1" strokeWidth={2} />
                        <Line type="monotone" dataKey="diastolic" name="Diastolic BP" stroke="#0d9488" strokeWidth={2} />
                        <Line type="monotone" dataKey="glucose" name="Glucose (mg/dL)" stroke="#d97706" strokeWidth={2} />
                      </LineChart>
                    </ResponsiveContainer>
                  </div>
                )}
              </Card>

              {/* Active Reminders & Early Risk Indicators Preview */}
              <div className="grid gap-6 lg:grid-cols-2">
                <Card>
                  <h2 className="mb-3 text-base font-bold text-slate-900">Medication & Care Reminders</h2>
                  <div className="space-y-2.5">
                    {reminders.map((r) => (
                      <div key={r.id} className="flex items-center justify-between rounded-lg border border-slate-200 p-3 text-sm">
                        <div>
                          <div className="flex items-center gap-2">
                            <Badge tone={r.is_completed ? 'green' : 'blue'}>{r.reminder_type}</Badge>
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
                            Done
                          </Button>
                        )}
                      </div>
                    ))}
                  </div>
                </Card>

                <Card>
                  <div className="mb-3 flex items-center justify-between">
                    <h2 className="text-base font-bold text-slate-900">Explainable Health Risk Indicators</h2>
                    <Badge tone="amber">Educational • Non-Diagnostic</Badge>
                  </div>
                  <div className="space-y-2.5">
                    {(riskData?.indicators || []).slice(0, 4).map((ind, i) => (
                      <div key={i} className="rounded-lg border border-slate-200 p-3 text-xs">
                        <div className="flex items-center justify-between">
                          <span className="font-bold text-slate-900">{ind.indicator}</span>
                          <Badge tone={ind.clinician_review_required ? 'amber' : 'green'}>
                            {ind.clinician_review_required ? 'Clinician Review' : 'Within Range'}
                          </Badge>
                        </div>
                        <p className="mt-1 text-slate-700">
                          Observed: <strong>{ind.observed_measurement}</strong> (Ref: {ind.reference_range})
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
                  <h2 className="mb-4 text-lg font-bold text-slate-900">Chronological Health Timeline</h2>
                  <div className="space-y-3">
                    {ehr.timeline.map((item) => (
                      <div key={item.id} className="border-l-2 border-sky-600 pl-4 py-1">
                        <div className="flex flex-wrap items-center gap-2 text-xs text-slate-500">
                          <span>{new Date(item.date).toLocaleString()}</span>
                          <Badge tone="blue">{item.event_type}</Badge>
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
                    <h3 className="mb-3 text-sm font-bold text-slate-900">Log Home Vitals</h3>
                    <form onSubmit={handleLogVitals} className="space-y-2.5">
                      <Input label="Systolic BP (mmHg)" type="number" value={vitalSbp} onChange={(e) => setVitalSbp(e.target.value)} />
                      <Input label="Diastolic BP (mmHg)" type="number" value={vitalDbp} onChange={(e) => setVitalDbp(e.target.value)} />
                      <Input label="Blood Glucose (mg/dL)" type="number" value={vitalGlu} onChange={(e) => setVitalGlu(e.target.value)} />
                      <Button type="submit" className="w-full" size="sm">Record Measurement</Button>
                    </form>
                  </Card>

                  <Card>
                    <h3 className="mb-2 text-sm font-bold text-slate-900">Request Record Correction</h3>
                    <p className="mb-2 text-xs text-slate-500">Patients cannot alter doctor-authored notes directly; submit a formal correction request.</p>
                    <Select label="Select Clinical Record" value={correctionRecordId} onChange={(e) => setCorrectionRecordId(e.target.value)}>
                      <option value="">-- Choose record --</option>
                      {ehr.medical_records.map((r) => (
                        <option key={r.id} value={r.id}>{r.title} (v{r.version_number})</option>
                      ))}
                    </Select>
                    <textarea
                      className="mt-2 w-full rounded-lg border border-slate-300 p-2 text-xs"
                      rows={3}
                      placeholder="Describe the requested correction..."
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
                        setFeedbackMsg('Correction request submitted to authoring clinician.');
                        qc.invalidateQueries({ queryKey: ['patient-ehr-me'] });
                      }}
                    >
                      Submit Request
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
              <Alert tone="info" title="Immutable Prescription Integrity">
                Prescriptions are digitally signed by verified doctors. Patients can view and download prescriptions, and inspect every version in the amendment history.
              </Alert>
              {ehr.prescriptions.map((rx) => (
                <Card key={rx.id}>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <div className="flex items-center gap-2">
                        <h3 className="font-bold text-slate-900">
                          {rx.diagnosis_reference || 'Clinical Prescription'} — v{rx.version_number}
                        </h3>
                        <Badge tone={rx.status === 'active' ? 'green' : 'amber'}>{rx.status}</Badge>
                      </div>
                      <p className="text-xs text-slate-500">
                        Prescribed by {rx.creator_doctor_name ? drName(rx.creator_doctor_name) : 'Verified Clinician'} • {new Date(rx.created_at).toLocaleString()}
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
                        View Version History
                      </Button>
                    </div>
                  </div>
                  {rx.amendment_reason && (
                    <p className="mt-2 text-xs text-amber-800">Amendment Reason: {rx.amendment_reason}</p>
                  )}
                  <div className="mt-3 overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead className="border-b border-slate-200 text-slate-500">
                        <tr>
                          <th className="py-1.5">Medication</th>
                          <th className="py-1.5">Dosage</th>
                          <th className="py-1.5">Frequency</th>
                          <th className="py-1.5">Duration</th>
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
                              <td className="py-1.5">{item.duration_days} days</td>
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
                    <h3 className="text-sm font-bold text-slate-900">Complete Prescription Amendment History</h3>
                    <Button size="sm" variant="ghost" onClick={() => setRxHistoryGroup(null)}>Close</Button>
                  </div>
                  <div className="space-y-2">
                    {rxHistoryGroup.map((v) => (
                      <div key={v.id} className="rounded border border-slate-200 bg-white p-3 text-xs">
                        <p className="font-bold">Version {v.version_number} ({v.status}) — {new Date(v.created_at).toLocaleString()}</p>
                        {v.amendment_reason && <p className="text-amber-700">Reason: {v.amendment_reason}</p>}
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
                  <h2 className="mb-3 text-base font-bold text-slate-900">Encrypted Medical Reports & Documents</h2>
                  <div className="space-y-2.5">
                    {ehr.documents.map((doc) => (
                      <div key={doc.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 p-3 text-sm">
                        <div>
                          <p className="font-semibold text-slate-900">{doc.title}</p>
                          <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-slate-500">
                            <Badge tone={doc.document_origin === 'patient_submitted' ? 'amber' : 'green'}>
                              {doc.document_origin}
                            </Badge>
                            <span>{doc.mime_type}</span>
                            <span>{(doc.file_size_bytes / 1024).toFixed(1)} KB</span>
                            <span>Encrypted at Rest</span>
                          </div>
                        </div>
                        <Button size="sm" variant="outline" onClick={() => handleDownloadDocument(doc.id)}>
                          <Download className="h-4 w-4" /> Authorised Download
                        </Button>
                      </div>
                    ))}
                    {ehr.documents.length === 0 && <p className="text-sm text-slate-500">No medical documents uploaded yet.</p>}
                  </div>
                </Card>

                <Card>
                  <h2 className="mb-3 text-base font-bold text-slate-900">Laboratory Results</h2>
                  <div className="space-y-2">
                    {ehr.laboratory_results.map((lab) => (
                      <div key={lab.id} className="flex items-center justify-between rounded-lg border border-slate-200 p-3 text-xs">
                        <div>
                          <p className="font-bold text-slate-900">{lab.test_name}</p>
                          <p className="text-slate-500">
                            {lab.lab_name} • {new Date(lab.collected_at).toLocaleDateString()} • Ref: {lab.reference_range_text}
                          </p>
                        </div>
                        <div className="text-right">
                          <p className="text-sm font-bold">{lab.result_text} {lab.unit}</p>
                          <Badge tone={lab.is_abnormal ? 'red' : 'green'}>{lab.is_abnormal ? 'Abnormal' : 'Normal'}</Badge>
                        </div>
                      </div>
                    ))}
                  </div>
                </Card>
              </div>

              <Card>
                <h3 className="mb-2 text-base font-bold text-slate-900">Upload Patient-Submitted Document</h3>
                <p className="mb-3 text-xs text-slate-500">
                  Accepts authentic PDF, PNG, or JPEG (max 10 MB). Stored encrypted and clearly labelled as patient-submitted.
                </p>
                <form onSubmit={handleUpload} className="space-y-3">
                  <Input label="Document Title" required value={uploadTitle} onChange={(e) => setUploadTitle(e.target.value)} />
                  <Select label="Category" value={uploadCat} onChange={(e) => setUploadCat(e.target.value)}>
                    <option value="lab_report">External Lab Report</option>
                    <option value="imaging">Imaging Reference</option>
                    <option value="discharge_summary">Prior Discharge Summary</option>
                  </Select>
                  <input
                    type="file"
                    accept=".pdf,.png,.jpg,.jpeg"
                    required
                    onChange={(e) => setUploadFile(e.target.files?.[0] || null)}
                    className="block w-full text-xs text-slate-600"
                  />
                  <Button type="submit" className="w-full">
                    <Upload className="h-4 w-4" /> Encrypt & Upload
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
                <h2 className="mb-3 text-base font-bold text-slate-900">Your Appointments</h2>
                <div className="space-y-3">
                  {appointments.map((a) => (
                    <div key={a.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 p-3 text-sm">
                      <div>
                        <p className="font-bold text-slate-900">{drName(a.doctor_name)} ({a.doctor_specialisation})</p>
                        <p className="text-xs text-slate-600">{new Date(a.scheduled_start).toLocaleString()} • {a.appointment_type}</p>
                        <p className="text-xs text-slate-500">{a.reason}</p>
                        <AppointmentMeta appt={a} />
                      </div>
                      <div className="flex items-center gap-2">
                        <Badge tone={a.status === 'scheduled' ? 'blue' : a.status === 'cancelled' ? 'red' : 'green'}>
                          {a.status}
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
                            Cancel
                          </Button>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              </Card>

              <Card>
                <h3 className="mb-3 text-base font-bold text-slate-900">Book Appointment</h3>
                <form onSubmit={handleBookAppointment} className="space-y-3">
                  <Select label="Verified Doctor" value={apptDocId} onChange={(e) => setApptDocId(e.target.value)}>
                    {verifiedDoctors.map((d) => (
                      <option key={d.id} value={d.id}>{d.full_name} — {d.specialisation}</option>
                    ))}
                  </Select>
                  <Input label="Date & Time" type="datetime-local" required value={apptDate} onChange={(e) => setApptDate(e.target.value)} />
                  <Select label="Consultation Mode" value={apptType} onChange={(e) => setApptType(e.target.value)}>
                    <option value="teleconsultation">Video consultation (Google Meet)</option>
                    <option value="in_person">In-Person Clinic Visit</option>
                    <option value="rural_clinic">Rural Outreach Clinic</option>
                  </Select>
                  <Input label="Reason for Visit" required value={apptReason} onChange={(e) => setApptReason(e.target.value)} />
                  <Button type="submit" className="w-full">Confirm Booking</Button>
                </form>
              </Card>
            </div>
          }
        />

        <Route
          path="preventive"
          element={
            <div className="space-y-6">
              <Alert tone="info" title="Preventive Healthcare Guidance">
                {preventiveData?.educational_disclaimer || t('aiDisclaimer')}
              </Alert>
              <div className="grid gap-6 lg:grid-cols-2">
                <Card>
                  <h2 className="mb-3 text-base font-bold text-slate-900">Personal Preventive Care Checklist</h2>
                  <div className="space-y-3">
                    {(preventiveData?.plans || []).map((p: any) => (
                      <div key={p.id} className="rounded-lg border border-slate-200 p-3 text-sm">
                        <div className="flex items-center justify-between">
                          <span className="font-bold text-slate-900">{language === 'ta' && p.title_ta ? p.title_ta : p.title_en}</span>
                          <Badge tone="green">{p.status}</Badge>
                        </div>
                        <p className="mt-1 text-xs text-slate-600">{language === 'ta' && p.description_ta ? p.description_ta : p.description_en}</p>
                        <p className="mt-1 text-xs text-slate-400">Frequency: {p.recommended_frequency} • {p.source_guideline}</p>
                      </div>
                    ))}
                    {(preventiveData?.suggested_items || []).map((s: any, idx: number) => (
                      <div key={idx} className="rounded-lg border border-dashed border-sky-300 bg-sky-50/40 p-3 text-sm">
                        <div className="flex items-center justify-between">
                          <span className="font-semibold text-slate-900">{language === 'ta' && s.title_ta ? s.title_ta : s.title_en}</span>
                          <Badge tone="blue">Suggested (Awaiting Doctor Review)</Badge>
                        </div>
                        <p className="mt-1 text-xs text-slate-600">{language === 'ta' && s.description_ta ? s.description_ta : s.description_en}</p>
                      </div>
                    ))}
                  </div>
                </Card>

                <Card>
                  <h2 className="mb-3 text-base font-bold text-slate-900">
                    {language === 'ta' ? 'சுகாதார விழிப்புணர்வு கட்டுரைகள்' : 'Approved Health Awareness Articles'}
                  </h2>
                  <div className="space-y-3">
                    {articles.map((art) => (
                      <div key={art.id} className="rounded-lg border border-slate-200 p-3">
                        <Badge tone="blue">{art.category}</Badge>
                        <h3 className="mt-1.5 text-sm font-bold text-slate-900">
                          {language === 'ta' ? art.title_ta : art.title_en}
                        </h3>
                        <p className="mt-1 text-xs text-slate-700">{language === 'ta' ? art.content_ta : art.content_en}</p>
                        <p className="mt-1.5 text-[11px] font-medium text-teal-700">Source: {art.source_citation}</p>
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
                <h3 className="mb-1 text-base font-bold text-slate-900">Early Risk Indicators</h3>
                <p className="mb-3 text-[11px] text-slate-500">{t('aiDisclaimer')}</p>
                <div className="space-y-2.5">
                  {(riskData?.indicators || []).map((ind, i) => (
                    <div key={i} className="rounded-lg border border-slate-200 p-3 text-xs">
                      <p className="font-bold text-slate-900">{ind.indicator}</p>
                      <p className="mt-0.5 text-slate-700">{ind.observed_measurement} (Ref: {ind.reference_range})</p>
                      <p className="mt-0.5 text-slate-500">{ind.reason_for_alert}</p>
                      <p className="mt-1 font-medium text-sky-800">Next step: {ind.recommended_next_step}</p>
                    </div>
                  ))}
                </div>
              </Card>
            </div>
          }
        />

        <Route path="symptoms" element={<SymptomTracker />} />
        <Route path="prevention" element={<PreventionLibrary />} />
        <Route path="medicines" element={patientId ? <MyMedicines patientId={patientId} /> : null} />

        <Route
          path="consent"
          element={
            <div className="grid gap-6 lg:grid-cols-2">
              <Card>
                <h2 className="mb-3 text-base font-bold text-slate-900">Data-Sharing Consent Controls</h2>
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
                  <Select label="Grant Access to Verified Doctor" value={consentDocId} onChange={(e) => setConsentDocId(e.target.value)}>
                    {verifiedDoctors.map((d) => (
                      <option key={d.id} value={d.id}>{d.full_name} ({d.specialisation})</option>
                    ))}
                  </Select>
                  <Input label="Purpose" required value={consentPurpose} onChange={(e) => setConsentPurpose(e.target.value)} placeholder="Second opinion consultation" />
                  <Button type="submit" size="sm">Grant Consent</Button>
                </form>

                <div className="space-y-2">
                  {consents.map((c) => (
                    <div key={c.id} className="flex items-center justify-between rounded-lg border border-slate-200 p-3 text-xs">
                      <div>
                        <p className="font-bold text-slate-900">{c.doctor_name || c.hospital_name || 'Care Provider'}</p>
                        <p className="text-slate-600">{c.purpose}</p>
                        <Badge tone={c.status === 'granted' ? 'green' : 'red'}>{c.status}</Badge>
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
                          Revoke
                        </Button>
                      )}
                    </div>
                  ))}
                </div>
              </Card>

              <Card>
                <h2 className="mb-3 text-base font-bold text-slate-900">Who Accessed Your Medical Records</h2>
                <div className="space-y-2">
                  {auditLog.map((a) => (
                    <div key={a.id} className="flex items-center justify-between border-b border-slate-100 py-2 text-xs">
                      <div>
                        <p className="font-semibold text-slate-900">{a.actor_name} ({a.actor_role})</p>
                        <p className="text-slate-500">{a.event_type} • {a.action}</p>
                      </div>
                      <div className="text-right">
                        <Badge tone={a.outcome === 'success' ? 'green' : 'red'}>{a.outcome}</Badge>
                        <p className="mt-0.5 text-[11px] text-slate-400">{new Date(a.created_at).toLocaleString()}</p>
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
                <h2 className="mb-3 text-base font-bold text-slate-900">Encrypted Doctor-Patient Messages</h2>
                <div className="space-y-2.5">
                  {messages.map((m) => (
                    <div key={m.id} className="rounded-lg border border-slate-200 p-3 text-sm">
                      <div className="flex justify-between text-xs text-slate-500">
                        <span><strong>{m.sender_name}</strong> → {m.recipient_name}</span>
                        <span>{new Date(m.created_at).toLocaleString()}</span>
                      </div>
                      <p className="mt-1 font-semibold text-slate-900">{m.subject}</p>
                      <p className="mt-0.5 text-xs text-slate-700">{m.body}</p>
                    </div>
                  ))}
                </div>
              </Card>
              <Card>
                <h3 className="mb-3 text-base font-bold text-slate-900">Send Secure Message</h3>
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
                  <Select label="Verified Doctor" value={msgRecipient} onChange={(e) => setMsgRecipient(e.target.value)}>
                    {verifiedDoctors.map((d) => (
                      <option key={d.user_id} value={d.user_id}>{d.full_name}</option>
                    ))}
                  </Select>
                  <Input label="Subject" required value={msgSubject} onChange={(e) => setMsgSubject(e.target.value)} />
                  <textarea
                    className="w-full rounded-lg border border-slate-300 p-2 text-sm"
                    rows={4}
                    required
                    placeholder="Write your clinical question..."
                    value={msgBody}
                    onChange={(e) => setMsgBody(e.target.value)}
                  />
                  <Button type="submit" className="w-full">Send Encrypted Message</Button>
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
                <h2 className="mb-3 text-base font-bold text-slate-900">Emergency Contact & Profile</h2>
                <form
                  className="space-y-3"
                  onSubmit={async (e) => {
                    e.preventDefault();
                    await api.patch('/auth/me', {
                      emergency_contact_name: emgName || ehr.patient.emergency_contact_name,
                      emergency_contact_phone: emgPhone || ehr.patient.emergency_contact_phone,
                    });
                    setFeedbackMsg('Profile updated.');
                    qc.invalidateQueries({ queryKey: ['patient-ehr-me'] });
                  }}
                >
                  <Input
                    label="Emergency Contact Name"
                    defaultValue={ehr.patient.emergency_contact_name || ''}
                    onChange={(e) => setEmgName(e.target.value)}
                  />
                  <Input
                    label="Emergency Contact Phone"
                    defaultValue={ehr.patient.emergency_contact_phone || ''}
                    onChange={(e) => setEmgPhone(e.target.value)}
                  />
                  <Button type="submit">Save Profile Changes</Button>
                </form>
              </Card>

              <Card className="lg:col-span-2 border-rose-200">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h2 className="text-base font-bold text-slate-900">{t('emergencyCard')}</h2>
                    <p className="text-xs text-slate-600">Blood group, allergies, conditions, current medicines and emergency contact on one printable card.</p>
                  </div>
                  <Button variant="outline" onClick={printEmergencyCard}>
                    <Printer className="h-4 w-4" /> {t('print')}
                  </Button>
                </div>
              </Card>

              <Card>
                <div className="flex items-center justify-between">
                  <h2 className="text-base font-bold text-slate-900">Multi-Factor Authentication (TOTP)</h2>
                  <Badge tone={user?.mfa_enabled ? 'green' : 'amber'}>{user?.mfa_enabled ? 'Enabled' : 'Not Enabled'}</Badge>
                </div>
                <p className="mt-2 text-xs text-slate-600">Protect your electronic health records with an authenticator app.</p>
                {!user?.mfa_enabled && !mfaSetup && (
                  <Button
                    className="mt-3"
                    onClick={async () => {
                      const res = await api.post('/auth/mfa/setup');
                      setMfaSetup(res.data);
                    }}
                  >
                    <UserCheck className="h-4 w-4" /> Enable TOTP MFA
                  </Button>
                )}
                {mfaSetup && (
                  <div className="mt-3 space-y-2 rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs">
                    <p>Authenticator Secret: <code className="font-mono font-bold">{mfaSetup.secret}</code></p>
                    <Input label="Enter 6-Digit Verification Code" value={mfaConfirmCode} onChange={(e) => setMfaConfirmCode(e.target.value)} />
                    <Button
                      size="sm"
                      onClick={async () => {
                        await api.post('/auth/mfa/confirm', { code: mfaConfirmCode });
                        setMfaSetup(null);
                        await refreshProfile();
                        setFeedbackMsg('MFA enabled successfully.');
                      }}
                    >
                      Verify & Activate MFA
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

