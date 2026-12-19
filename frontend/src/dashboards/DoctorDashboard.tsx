import React, { useState } from 'react';
import { Route, Routes, useLocation } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import {
  Activity,
  BellRing,
  BookOpenCheck,
  Bot,
  Calendar,
  CheckCircle2,
  ClipboardList,
  Clock,
  FilePlus,
  CalendarCheck,
  MessageSquare,
  ListChecks,
  Pill,
  Radar as RadarIcon,
  ShieldAlert,
  Users,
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
import { AppointmentRow, PatientEHR, PrescriptionItem, RiskIndicator, SymptomLog } from '../types/api';
import { Alert, Badge, Button, Card, Input, Select, StatCard } from '../components/ui/Primitives';
import { AttachMeetLink, FollowUpForm, PatientMonitoringCard, SymptomAlerts } from '../features/DoctorFeatures';
import { PreventionLibrary } from '../features/PreventionLibrary';
import { CarePulse } from '../features/careloop/CarePulse';
import { Radar } from '../features/careloop/Radar';
import { PulseRow } from '../features/careloop/types';
import { SafetyCheck } from '../features/careloop/SafetyCheck';
import { Rehearsal, RehearsalReview } from '../features/rehearsal/Rehearsal';
import { AppointmentMeta, apiError, drName } from '../features/common';

type SlotName = 'morning' | 'afternoon' | 'evening' | 'night';
const SLOTS: SlotName[] = ['morning', 'afternoon', 'evening', 'night'];
const FOOD_OPTIONS = ['after_food', 'before_food', 'with_food', 'empty_stomach', 'any'];

type EditableItem = Omit<PrescriptionItem, 'id'>;
const toEditable = (i: PrescriptionItem): EditableItem => ({
  medication_name: i.medication_name,
  dosage: i.dosage,
  frequency: i.frequency,
  duration_days: i.duration_days,
  route: i.route || 'oral',
  special_instructions: i.special_instructions ?? null,
  purpose: i.purpose ?? null,
  food_timing: i.food_timing ?? null,
  timing_slots: i.timing_slots ?? null,
  side_effects: i.side_effects ?? null,
  precautions: i.precautions ?? null,
});

export const DoctorPortal: React.FC = () => {
  const { user } = useAuth();
  const { t, lowBandwidth, language } = useAccessibility();
  const qc = useQueryClient();
  const locale = language === 'ta' ? 'ta-IN' : language === 'hi' ? 'hi-IN' : 'en-IN';
  // Translate an API enum value when a key exists; otherwise show the raw value.
  const label = (prefix: string, v: string) => {
    const k = prefix + v;
    const s = t(k);
    return s === k ? v : s;
  };

  const isVerified = user?.doctor_verification_status === 'approved';
  const location = useLocation();
  const hidePatientSelector = /^\/doctor\/?$|^\/doctor\/(symptoms|prevention|radar|availability|rehearsal)/.test(location.pathname);
  const [search, setSearch] = useState('');
  const [selectedPatientId, setSelectedPatientId] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);

  const { data: patients = [] } = useQuery<any[]>({
    queryKey: ['doctor-patients', search],
    enabled: isVerified,
    queryFn: async () => (await api.get('/doctors/me/patients', { params: search ? { search } : {} })).data,
  });

  const { data: pulse } = useQuery<PulseRow[]>({
    queryKey: ['care-pulse'],
    enabled: isVerified,
    queryFn: async () => (await api.get('/doctors/me/care-pulse')).data,
  });

  // Until the doctor picks someone, every screen opens on the patient who needs them most
  const activePatientId = selectedPatientId || (!search && pulse?.[0]?.patient_id) || patients[0]?.id || null;

  const { data: ehr } = useQuery<PatientEHR>({
    queryKey: ['doctor-patient-ehr', activePatientId],
    enabled: isVerified && !!activePatientId,
    queryFn: async () => (await api.get(`/patients/${activePatientId}/ehr`)).data,
  });

  const { data: aiSummary } = useQuery<any>({
    queryKey: ['doctor-ai-summary', activePatientId],
    enabled: isVerified && !!activePatientId,
    queryFn: async () => (await api.get(`/ai/patients/${activePatientId}/summary`)).data,
  });

  const { data: riskData } = useQuery<{ indicators: RiskIndicator[] }>({
    queryKey: ['doctor-risk', activePatientId],
    enabled: isVerified && !!activePatientId,
    queryFn: async () => (await api.get(`/ai/patients/${activePatientId}/risk-indicators`)).data,
  });

  const { data: preventiveData } = useQuery<any>({
    queryKey: ['doctor-preventive', activePatientId],
    enabled: isVerified && !!activePatientId,
    queryFn: async () => (await api.get(`/preventive-care/patient/${activePatientId}`)).data,
  });

  const { data: appointments = [] } = useQuery<any[]>({
    queryKey: ['doctor-appointments'],
    enabled: isVerified,
    queryFn: async () => (await api.get('/appointments')).data,
  });

  const { data: messages = [] } = useQuery<any[]>({
    queryKey: ['doctor-messages'],
    enabled: isVerified,
    queryFn: async () => (await api.get('/messages')).data,
  });

  const { data: openSymptomAlerts = [] } = useQuery<SymptomLog[]>({
    queryKey: ['symptom-alerts', false],
    enabled: isVerified,
    queryFn: async () => (await api.get('/doctors/me/symptom-alerts', { params: { include_closed: false } })).data,
    refetchInterval: 60_000,
  });

  const { data: patientAudit = [] } = useQuery<any[]>({
    queryKey: ['doctor-patient-audit', activePatientId],
    enabled: isVerified && !!activePatientId,
    queryFn: async () => (await api.get(`/patients/${activePatientId}/audit-log`)).data,
  });

  // Clinical action form states
  const [medName, setMedName] = useState('');
  const [medDosage, setMedDosage] = useState('');
  const [medFreq, setMedFreq] = useState('Once daily');
  const [medDays, setMedDays] = useState('30');
  const [rxDiagnosis, setRxDiagnosis] = useState('');
  const [rxNotes, setRxNotes] = useState('');
  const [medPurpose, setMedPurpose] = useState('');
  const [medFood, setMedFood] = useState('after_food');
  const [medSlots, setMedSlots] = useState<SlotName[]>(['morning']);
  const [medSideEffects, setMedSideEffects] = useState('');
  const [medPrecautions, setMedPrecautions] = useState('');
  const [rxOverride, setRxOverride] = useState('');
  const [amendOverride, setAmendOverride] = useState<string | null>(null);

  const [amendRxId, setAmendRxId] = useState<string | null>(null);
  const [amendReason, setAmendReason] = useState('');
  const [amendItems, setAmendItems] = useState<EditableItem[]>([]);
  const [showFollowUp, setShowFollowUp] = useState(false);

  const [noteTitle, setNoteTitle] = useState('');
  const [noteSummary, setNoteSummary] = useState('');
  const [consultComplaint, setConsultComplaint] = useState('');
  const [consultNotes, setConsultNotes] = useState('');
  const [diagCondition, setDiagCondition] = useState('');
  const [diagCode, setDiagCode] = useState('');

  const [reportTitle, setReportTitle] = useState('');
  const [reportFile, setReportFile] = useState<File | null>(null);

  const [availMonday, setAvailMonday] = useState('09:00-13:00, 16:00-18:00');
  const [teleEnabled, setTeleEnabled] = useState(true);
  const [msgSubject, setMsgSubject] = useState('');
  const [msgBody, setMsgBody] = useState('');

  const navItems: NavItem[] = [
    { to: '/doctor', label: t('cl_nav_pulse'), icon: <ListChecks className="h-4 w-4" />, end: true },
    { to: '/doctor/patient', label: t('cl_nav_patient'), icon: <Activity className="h-4 w-4" />, group: t('cl_grp_patients') },
    { to: '/doctor/ehr', label: t('clinicalWorkspace'), icon: <ClipboardList className="h-4 w-4" /> },
    { to: '/doctor/prescriptions', label: t('prescriptions'), icon: <Pill className="h-4 w-4" /> },
    { to: '/doctor/rehearsal', label: t('rh_nav_review'), icon: <CalendarCheck className="h-4 w-4" /> },
    { to: '/doctor/ai-review', label: t('dr_nav_ai_review'), icon: <Bot className="h-4 w-4" /> },
    { to: '/doctor/symptoms', label: t('symptomAlerts'), icon: <BellRing className="h-4 w-4" /> },
    { to: '/doctor/appointments', label: t('appointments'), icon: <Calendar className="h-4 w-4" /> },
    { to: '/doctor/messages', label: t('messages'), icon: <MessageSquare className="h-4 w-4" /> },
    { to: '/doctor/radar', label: t('cl_nav_radar'), icon: <RadarIcon className="h-4 w-4" />, group: t('cl_grp_community') },
    { to: '/doctor/prevention', label: t('preventionReview'), icon: <BookOpenCheck className="h-4 w-4" /> },
    { to: '/doctor/availability', label: t('availability'), icon: <Clock className="h-4 w-4" /> },
  ];

  if (!isVerified) {
    return (
      <PortalLayout portalTitle={t('dr_portal_title')} navItems={navItems}>
        <Card className="mx-auto max-w-xl">
          <div className="flex items-center gap-3 text-amber-700">
            <ShieldAlert className="h-6 w-6" />
            <h1 className="text-lg font-bold">{t('dr_verify_title')}</h1>
          </div>
          <p className="mt-2 text-sm text-slate-600">
            {t('dr_verify_status')} <Badge tone="amber">{label('dr_verif_', user?.doctor_verification_status || 'pending')}</Badge>
          </p>
          <p className="mt-3 text-sm text-slate-700">
            {t('dr_verify_body')}
          </p>
        </Card>
      </PortalLayout>
    );
  }

  const vitalChartData = (ehr?.vital_measurements || []).map((v) => ({
    date: new Date(v.measured_at).toLocaleDateString(locale),
    systolic: v.systolic_bp,
    diastolic: v.diastolic_bp,
    glucose: v.blood_glucose_mg_dl,
  }));

  const patientSelector = (
    <Card className="mb-5">
      <div className="flex flex-wrap items-end gap-3">
        <div className="flex-1 min-w-[200px]">
          <Input
            label={t('dr_search_label')}
            placeholder={t('dr_search_placeholder')}
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <div className="flex-1 min-w-[240px]">
          <Select
            label={t('dr_active_patient')}
            value={activePatientId || ''}
            onChange={(e) => setSelectedPatientId(e.target.value)}
          >
            {patients.map((p) => (
              <option key={p.id} value={p.id}>
                {p.full_name} ({p.medical_record_number})
              </option>
            ))}
          </Select>
        </div>
      </div>
    </Card>
  );

  return (
    <PortalLayout portalTitle={t('dr_portal_title')} navItems={navItems}>
      {feedback && (
        <div className="mb-4 flex items-center justify-between rounded-lg border border-sky-200 bg-sky-50 px-4 py-2.5 text-sm text-sky-900">
          <span>{feedback}</span>
          <button onClick={() => setFeedback(null)} className="text-xs font-semibold underline">{t('dr_dismiss')}</button>
        </div>
      )}

      {!hidePatientSelector && patientSelector}

      <Routes>
        <Route index element={<CarePulse selectedId={selectedPatientId} onSelect={setSelectedPatientId} />} />
        <Route path="radar" element={<Radar canPublish />} />
        <Route path="rehearsal" element={<RehearsalReview />} />
        <Route
          path="patient"
          element={
            <div className="space-y-6">
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
                <StatCard label={t('dr_stat_patients')} value={patients.length} icon={<Users className="h-5 w-5" />} />
                <StatCard label={t('dr_stat_open_alerts')} value={openSymptomAlerts.length} icon={<BellRing className="h-5 w-5" />} />
                <StatCard label={t('dr_stat_scheduled')} value={appointments.filter((a) => a.status === 'scheduled').length} icon={<Calendar className="h-5 w-5" />} />
                <StatCard
                  label={t('dr_stat_risk_review')}
                  value={(riskData?.indicators || []).filter((i) => i.clinician_review_required).length}
                  icon={<ShieldAlert className="h-5 w-5" />}
                />
                <StatCard
                  label={t('dr_stat_corrections')}
                  value={(ehr?.correction_requests || []).filter((c) => c.status === 'open').length}
                  icon={<CheckCircle2 className="h-5 w-5" />}
                />
              </div>

              {ehr && (
                <div className="grid gap-6 lg:grid-cols-2">
                  <Card>
                    <h2 className="mb-3 text-base font-bold text-slate-900">
                      {t('dr_patient_overview', { name: ehr.patient.full_name })}
                    </h2>
                    <div className="grid grid-cols-2 gap-2 text-xs text-slate-700">
                      <p><strong>{t('dr_mrn')}</strong> {ehr.patient.medical_record_number}</p>
                      <p><strong>{t('dr_blood_group')}</strong> {ehr.patient.blood_group}</p>
                      <p><strong>{t('dr_dob')}</strong> {ehr.patient.date_of_birth || t('dr_not_recorded')}</p>
                      <p><strong>{t('dr_sex')}</strong> {ehr.patient.biological_sex}</p>
                    </div>
                    <div className="mt-3">
                      <p className="text-xs font-bold text-rose-700">{t('dr_allergies')}</p>
                      <p className="text-xs text-slate-700">
                        {ehr.allergies.map((a) => `${a.allergen} (${a.reaction})`).join(', ') || t('dr_none_recorded')}
                      </p>
                    </div>
                    <div className="mt-3">
                      <p className="text-xs font-bold text-slate-800">{t('dr_active_diagnoses')}</p>
                      <ul className="mt-1 list-disc pl-4 text-xs text-slate-700">
                        {ehr.diagnoses.map((d) => (
                          <li key={d.id}>{d.condition_name} ({d.icd10_code || t('dr_uncoded')}) — {d.diagnosed_date}</li>
                        ))}
                      </ul>
                    </div>
                  </Card>

                  <Card>
                    <h2 className="mb-3 text-base font-bold text-slate-900">{t('dr_vitals_title')}</h2>
                    {vitalChartData.length > 0 && !lowBandwidth ? (
                      <div className="h-56 w-full">
                        <ResponsiveContainer width="100%" height="100%">
                          <LineChart data={vitalChartData}>
                            <CartesianGrid strokeDasharray="3 3" />
                            <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                            <YAxis tick={{ fontSize: 11 }} />
                            <Tooltip />
                            <Legend />
                            <Line type="monotone" dataKey="systolic" name={t('dr_systolic_bp')} stroke="#4f5bc4" strokeWidth={2} />
                            <Line type="monotone" dataKey="glucose" name={t('dr_glucose')} stroke="#b37800" strokeWidth={2} strokeDasharray="6 3" />
                          </LineChart>
                        </ResponsiveContainer>
                      </div>
                    ) : (
                      <p className="text-xs text-slate-500">
                        {vitalChartData.length === 0 ? t('dr_no_vitals') : t('dr_low_bandwidth_vitals')}
                      </p>
                    )}
                  </Card>
                </div>
              )}

              {activePatientId && <PatientMonitoringCard patientId={activePatientId} />}
            </div>
          }
        />

        <Route
          path="ehr"
          element={
            ehr ? (
              <div className="space-y-6">
                <div className="grid gap-6 lg:grid-cols-3">
                  {/* Author Clinical Note / Consultation / Diagnosis */}
                  <Card>
                    <h3 className="mb-3 text-sm font-bold text-slate-900">{t('dr_add_record_title')}</h3>
                    <form
                      className="space-y-2.5"
                      onSubmit={async (e) => {
                        e.preventDefault();
                        await api.post('/medical-records', {
                          patient_id: ehr.patient.id,
                          record_type: 'clinical_note',
                          title: noteTitle,
                          summary: noteSummary,
                          clinical_content: { note: noteSummary },
                        });
                        setNoteTitle('');
                        setNoteSummary('');
                        setFeedback(t('dr_fb_record_created'));
                        qc.invalidateQueries({ queryKey: ['doctor-patient-ehr', activePatientId] });
                      }}
                    >
                      <Input label={t('dr_record_title')} required value={noteTitle} onChange={(e) => setNoteTitle(e.target.value)} />
                      <textarea
                        className="w-full rounded-lg border border-slate-300 p-2 text-xs"
                        rows={3}
                        required
                        placeholder={t('dr_clinical_summary_ph')}
                        value={noteSummary}
                        onChange={(e) => setNoteSummary(e.target.value)}
                      />
                      <Button type="submit" size="sm" className="w-full">{t('dr_sign_finalise')}</Button>
                    </form>

                    <hr className="my-4 border-slate-200" />
                    <h3 className="mb-2 text-sm font-bold text-slate-900">{t('dr_add_consult_title')}</h3>
                    <form
                      className="space-y-2"
                      onSubmit={async (e) => {
                        e.preventDefault();
                        await api.post('/consultations', {
                          patient_id: ehr.patient.id,
                          chief_complaint: consultComplaint,
                          clinical_notes: consultNotes,
                        });
                        if (diagCondition) {
                          await api.post('/diagnoses', {
                            patient_id: ehr.patient.id,
                            condition_name: diagCondition,
                            icd10_code: diagCode || null,
                            diagnosed_date: new Date().toISOString().slice(0, 10),
                          });
                        }
                        setConsultComplaint('');
                        setConsultNotes('');
                        setDiagCondition('');
                        setFeedback(t('dr_fb_consult_saved'));
                        qc.invalidateQueries({ queryKey: ['doctor-patient-ehr', activePatientId] });
                      }}
                    >
                      <Input label={t('dr_chief_complaint')} required value={consultComplaint} onChange={(e) => setConsultComplaint(e.target.value)} />
                      <Input label={t('dr_clinical_notes')} required value={consultNotes} onChange={(e) => setConsultNotes(e.target.value)} />
                      <Input label={t('dr_diagnosis_optional')} value={diagCondition} onChange={(e) => setDiagCondition(e.target.value)} />
                      <Input label={t('dr_icd_optional')} value={diagCode} onChange={(e) => setDiagCode(e.target.value)} />
                      <Button type="submit" size="sm" variant="secondary" className="w-full">{t('dr_save_consult')}</Button>
                    </form>
                  </Card>

                  {/* Records, Correction Requests, Document Upload & Audit */}
                  <div className="space-y-4 lg:col-span-2">
                    <Card>
                      <h3 className="mb-3 text-base font-bold text-slate-900">{t('dr_records_title')}</h3>
                      <div className="space-y-3">
                        {ehr.medical_records.map((rec) => (
                          <div key={rec.id} className="rounded-lg border border-slate-200 p-3 text-xs">
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <div>
                                <p className="text-sm font-bold text-slate-900">{rec.title}</p>
                                <p className="text-slate-500">
                                  {t('dr_record_meta', {
                                    author: drName(rec.creator_doctor_name),
                                    version: rec.version_number,
                                    status: label('dr_record_status_', rec.status),
                                  })}
                                </p>
                              </div>
                              <Button
                                size="sm"
                                variant="outline"
                                onClick={async () => {
                                  const reason = window.prompt(t('dr_prompt_amend_reason'));
                                  const updatedSummary = window.prompt(t('dr_prompt_updated_summary'), rec.summary);
                                  if (!reason || !updatedSummary) return;
                                  try {
                                    await api.post(`/medical-records/${rec.id}/amend`, {
                                      summary: updatedSummary,
                                      clinical_content: rec.clinical_content,
                                      amendment_reason: reason,
                                    });
                                    setFeedback(t('dr_fb_record_amended'));
                                    qc.invalidateQueries({ queryKey: ['doctor-patient-ehr', activePatientId] });
                                  } catch (err: any) {
                                    setFeedback(err.response?.data?.detail || t('dr_err_amend_blocked'));
                                  }
                                }}
                              >
                                {t('dr_amend_new_version')}
                              </Button>
                            </div>
                            <p className="mt-2 text-slate-700">{rec.summary}</p>
                          </div>
                        ))}
                      </div>
                    </Card>

                    <Card>
                      <h3 className="mb-2 text-sm font-bold text-slate-900">{t('dr_upload_title')}</h3>
                      <form
                        className="flex flex-wrap items-end gap-2"
                        onSubmit={async (e) => {
                          e.preventDefault();
                          if (!reportFile) return;
                          const fd = new FormData();
                          fd.append('patient_id', ehr.patient.id);
                          fd.append('title', reportTitle);
                          fd.append('category', 'clinical_report');
                          fd.append('file', reportFile);
                          try {
                            await api.post('/documents/upload', fd, { headers: { 'Content-Type': 'multipart/form-data' } });
                            setReportTitle('');
                            setReportFile(null);
                            setFeedback(t('dr_fb_upload_ok'));
                            qc.invalidateQueries({ queryKey: ['doctor-patient-ehr', activePatientId] });
                          } catch (err: any) {
                            setFeedback(err.response?.data?.detail || t('dr_err_upload_failed'));
                          }
                        }}
                      >
                        <div className="flex-1 min-w-[180px]">
                          <Input label={t('dr_report_title')} required value={reportTitle} onChange={(e) => setReportTitle(e.target.value)} />
                        </div>
                        <input type="file" accept=".pdf,.png,.jpg,.jpeg" required onChange={(e) => setReportFile(e.target.files?.[0] || null)} className="text-xs" />
                        <Button type="submit" size="sm"><FilePlus className="h-4 w-4" /> {t('dr_upload')}</Button>
                      </form>
                    </Card>

                    <Card>
                      <h3 className="mb-2 text-sm font-bold text-slate-900">{t('dr_audit_title')}</h3>
                      <div className="max-h-48 overflow-y-auto space-y-1.5 text-xs">
                        {patientAudit.map((a) => (
                          <div key={a.id} className="flex justify-between border-b border-slate-100 py-1">
                            <span>{a.actor_name} — {a.event_type} ({a.action})</span>
                            <Badge tone={a.outcome === 'success' ? 'green' : 'red'}>{label('dr_outcome_', a.outcome)}</Badge>
                          </div>
                        ))}
                      </div>
                    </Card>
                  </div>
                </div>
              </div>
            ) : (
              <p className="text-sm text-slate-500">{t('dr_select_patient')}</p>
            )
          }
        />

        <Route
          path="prescriptions"
          element={
            ehr ? (
              <div className="grid gap-6 lg:grid-cols-3">
                <Card>
                  <h2 className="mb-3 text-base font-bold text-slate-900">{t('dr_rx_create_title')}</h2>
                  <form
                    className="space-y-2.5"
                    onSubmit={async (e) => {
                      e.preventDefault();
                      try {
                        await api.post('/prescriptions', {
                          patient_id: ehr.patient.id,
                          diagnosis_reference: rxDiagnosis,
                          instructions: rxNotes,
                          safety_override_reason: rxOverride.trim() || null,
                          items: [
                            {
                              medication_name: medName,
                              dosage: medDosage,
                              frequency: medFreq,
                              duration_days: Number(medDays) || 30,
                              purpose: medPurpose || null,
                              food_timing: medFood || null,
                              timing_slots: medSlots.length ? medSlots : null,
                              side_effects: medSideEffects || null,
                              precautions: medPrecautions || null,
                            },
                          ],
                        });
                        setMedName('');
                        setRxOverride('');
                        ['care-pulse', 'care-loop', 'safety-check'].forEach((k) => qc.invalidateQueries({ queryKey: [k] }));
                        setMedDosage('');
                        setRxDiagnosis('');
                        setRxNotes('');
                        setMedPurpose('');
                        setMedSideEffects('');
                        setMedPrecautions('');
                        setFeedback(t('dr_fb_rx_created'));
                        qc.invalidateQueries({ queryKey: ['doctor-patient-ehr', activePatientId] });
                      } catch (err) {
                        setFeedback(apiError(err, t('dr_err_rx_create')));
                      }
                    }}
                  >
                    <Input label={t('dr_diagnosis_reference')} required value={rxDiagnosis} onChange={(e) => setRxDiagnosis(e.target.value)} />
                    <Input label={t('dr_medication_name')} required value={medName} onChange={(e) => setMedName(e.target.value)} />
                    <Input label={t('dr_dosage')} required value={medDosage} onChange={(e) => setMedDosage(e.target.value)} placeholder={t('dr_dosage_ph')} />
                    <SafetyCheck
                      patientId={ehr.patient.id}
                      items={[{ medication_name: medName, dosage: medDosage }]}
                      reason={rxOverride}
                      onReason={setRxOverride}
                    />
                    <Input label={t('dr_frequency')} required value={medFreq} onChange={(e) => setMedFreq(e.target.value)} />
                    <Input label={t('dr_duration_days')} type="number" required value={medDays} onChange={(e) => setMedDays(e.target.value)} />
                    <Input label={t('purpose')} value={medPurpose} onChange={(e) => setMedPurpose(e.target.value)} placeholder={t('dr_purpose_ph')} />
                    <Select label={t('foodTiming')} value={medFood} onChange={(e) => setMedFood(e.target.value)}>
                      {FOOD_OPTIONS.map((f) => (
                        <option key={f} value={f}>{t(`food_${f}`)}</option>
                      ))}
                    </Select>
                    <fieldset>
                      <legend className="mb-1 text-xs font-semibold text-slate-700">{t('doseTimes')}</legend>
                      <div className="flex flex-wrap gap-2">
                        {SLOTS.map((s) => (
                          <label key={s} className="flex items-center gap-1 rounded border border-slate-200 px-2 py-1 text-xs">
                            <input
                              type="checkbox"
                              checked={medSlots.includes(s)}
                              onChange={(e) =>
                                setMedSlots((prev) => (e.target.checked ? [...prev, s] : prev.filter((x) => x !== s)))
                              }
                            />
                            {t(`slot_${s}`)}
                          </label>
                        ))}
                      </div>
                    </fieldset>
                    <Input label={t('sideEffects')} value={medSideEffects} onChange={(e) => setMedSideEffects(e.target.value)} />
                    <Input label={t('precautions')} value={medPrecautions} onChange={(e) => setMedPrecautions(e.target.value)} />
                    <Input label={t('dr_instructions')} value={rxNotes} onChange={(e) => setRxNotes(e.target.value)} />
                    <Button type="submit" className="w-full">{t('dr_sign_issue_rx')}</Button>
                  </form>
                </Card>

                <div className="min-w-0 space-y-3 lg:col-span-2">
                  <Rehearsal
                    patientId={ehr.patient.id}
                    patientName={ehr.patient.full_name}
                    item={{ medication_name: medName, dosage: medDosage, frequency: medFreq, duration_days: Number(medDays) || 30, food_timing: medFood || null, timing_slots: medSlots.length ? medSlots : null }}
                    onSlots={(s) => setMedSlots(s as SlotName[])}
                  />
                  {ehr.prescriptions.map((rx) => (
                    <Card key={rx.id}>
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div>
                          <p className="font-bold text-slate-900">
                            {rx.diagnosis_reference || t('dr_prescription')} — v{rx.version_number}
                          </p>
                          <p className="text-xs text-slate-500">
                            {t('dr_rx_by', { name: drName(rx.creator_doctor_name), date: new Date(rx.created_at).toLocaleString(locale) })}
                          </p>
                        </div>
                        <div className="flex items-center gap-2">
                          <Badge tone={rx.status === 'active' ? 'green' : 'amber'}>{label('dr_rx_status_', rx.status)}</Badge>
                          {rx.status === 'active' && (
                            <Button
                              size="sm"
                              variant="outline"
                              onClick={() => {
                                setAmendRxId(rx.id);
                                setAmendItems(rx.items.map(toEditable));
                              }}
                            >
                              {t('dr_amend_version')}
                            </Button>
                          )}
                        </div>
                      </div>
                      <ul className="mt-2 text-xs text-slate-700">
                        {rx.items.map((i) => (
                          <li key={i.id} className="mb-1">
                            • <strong>{i.medication_name}</strong> — {i.dosage}, {i.frequency} ({t('dr_n_days', { n: i.duration_days })})
                            {i.food_timing && <span className="text-slate-500"> • {t(`food_${i.food_timing}`)}</span>}
                            {i.timing_slots && i.timing_slots.length > 0 && (
                              <span className="text-slate-500"> • {i.timing_slots.map((s) => t(`slot_${s}`)).join(', ')}</span>
                            )}
                            {i.purpose && <span className="block pl-3 text-slate-500">{t('purpose')}: {i.purpose}</span>}
                          </li>
                        ))}
                      </ul>
                    </Card>
                  ))}

                  {amendRxId && (
                    <Card className="border-amber-300 bg-amber-50/40">
                      <h3 className="mb-2 text-sm font-bold text-slate-900">{t('dr_amend_rx_title')}</h3>
                      <form
                        className="space-y-2.5"
                        onSubmit={async (e) => {
                          e.preventDefault();
                          try {
                            await api.post(`/prescriptions/${amendRxId}/amend`, {
                              amendment_reason: amendReason,
                              items: amendItems,
                              safety_override_reason: amendOverride?.trim() || null,
                            });
                            setAmendRxId(null);
                            setAmendReason('');
                            setAmendOverride(null);
                            setFeedback(t('dr_fb_rx_amended'));
                            qc.invalidateQueries({ queryKey: ['doctor-patient-ehr', activePatientId] });
                          } catch (err: any) {
                            setFeedback(apiError(err, t('dr_err_amend_rejected')));
                            if (err.response?.status === 409) setAmendOverride((r) => r ?? '');
                          }
                        }}
                      >
                        <Input label={t('dr_amend_reason')} required value={amendReason} onChange={(e) => setAmendReason(e.target.value)} />
                        {amendOverride !== null && (
                          <Input id="amend-override" label={t('cl_sc_reason')} minLength={5} value={amendOverride} onChange={(e) => setAmendOverride(e.target.value)} />
                        )}
                        {amendItems.map((it, idx) => {
                          const set = (patch: Partial<EditableItem>) =>
                            setAmendItems((prev) => prev.map((p, j) => (j === idx ? { ...p, ...patch } : p)));
                          return (
                            <div key={idx} className="grid gap-2 rounded border border-amber-200 bg-white p-2 sm:grid-cols-2">
                              <Input label={t('dr_medication')} required value={it.medication_name} onChange={(e) => set({ medication_name: e.target.value })} />
                              <Input label={t('dr_dosage')} required value={it.dosage} onChange={(e) => set({ dosage: e.target.value })} />
                              <Input label={t('dr_frequency')} required value={it.frequency} onChange={(e) => set({ frequency: e.target.value })} />
                              <Input
                                label={t('dr_duration_days')}
                                type="number"
                                required
                                value={String(it.duration_days)}
                                onChange={(e) => set({ duration_days: Number(e.target.value) || 1 })}
                              />
                              {amendItems.length > 1 && (
                                <Button
                                  type="button"
                                  size="sm"
                                  variant="ghost"
                                  onClick={() => setAmendItems((prev) => prev.filter((_, j) => j !== idx))}
                                >
                                  {t('dr_remove_medicine')}
                                </Button>
                              )}
                            </div>
                          );
                        })}
                        <div className="flex gap-2">
                          <Button type="submit" size="sm">{t('dr_confirm_new_version')}</Button>
                          <Button type="button" size="sm" variant="ghost" onClick={() => setAmendRxId(null)}>{t('dr_cancel')}</Button>
                        </div>
                      </form>
                    </Card>
                  )}
                </div>
              </div>
            ) : null
          }
        />

        <Route
          path="ai-review"
          element={
            <div className="space-y-6">
              <Alert tone="warning">{aiSummary?.disclaimer || t('aiDisclaimer')}</Alert>
              <div className="grid gap-6 lg:grid-cols-2">
                <Card>
                  <div className="mb-3 flex items-center justify-between">
                    <h2 className="text-base font-bold text-slate-900">{t('dr_ai_summary_title')}</h2>
                    <Badge tone={aiSummary?.clinician_reviewed ? 'green' : 'amber'}>
                      {aiSummary?.clinician_reviewed ? t('dr_clinician_reviewed') : t('dr_awaiting_review')}
                    </Badge>
                  </div>
                  {aiSummary && (
                    <div className="space-y-3 text-xs text-slate-700">
                      <div>
                        <p className="font-bold text-slate-900">{t('dr_ai_diagnoses')}</p>
                        {aiSummary.previous_diagnoses.map((d: any, i: number) => (
                          <p key={i}>• {d.condition} ({d.date}) — <em>{d.source}</em></p>
                        ))}
                      </div>
                      <div>
                        <p className="font-bold text-slate-900">{t('dr_abnormal_labs')}</p>
                        {aiSummary.abnormal_test_results.map((l: any, i: number) => (
                          <p key={i}>• {l.test_name}: {l.result} ({l.date}) — <em>{l.source}</em></p>
                        ))}
                      </div>
                      {aiSummary.data_completeness_gaps?.length > 0 && (
                        <div className="rounded bg-slate-100 p-2">
                          <p className="font-bold">{t('dr_missing_fields')}</p>
                          <p>{aiSummary.data_completeness_gaps.join(', ')}</p>
                        </div>
                      )}
                      {!aiSummary.clinician_reviewed && (
                        <Button
                          size="sm"
                          onClick={async () => {
                            await api.post(`/ai/summaries/${aiSummary.summary_id}/review`);
                            setFeedback(t('dr_fb_ai_reviewed'));
                            qc.invalidateQueries({ queryKey: ['doctor-ai-summary', activePatientId] });
                          }}
                        >
                          {t('dr_confirm_review')}
                        </Button>
                      )}
                    </div>
                  )}
                </Card>

                <Card>
                  <h2 className="mb-3 text-base font-bold text-slate-900">{t('dr_risk_title')}</h2>
                  <div className="space-y-2.5 text-xs">
                    {(riskData?.indicators || []).map((ind, idx) => (
                      <div key={idx} className="rounded-lg border border-slate-200 p-2.5">
                        <p className="font-bold text-slate-900">{ind.indicator}: {ind.observed_measurement}</p>
                        <p className="text-slate-600">{ind.historical_trend}</p>
                        <p className="text-sky-800">{ind.recommended_next_step}</p>
                      </div>
                    ))}
                  </div>
                  <hr className="my-3 border-slate-200" />
                  <h3 className="mb-2 text-xs font-bold uppercase text-slate-500">{t('dr_suggested_preventive')}</h3>
                  <div className="space-y-2">
                    {(preventiveData?.suggested_items || []).map((s: any, idx: number) => (
                      <div key={idx} className="flex items-center justify-between rounded border border-slate-200 p-2 text-xs">
                        <span>{s.title_en}</span>
                        <Button
                          size="sm"
                          variant="secondary"
                          onClick={async () => {
                            await api.post('/preventive-care', {
                              patient_id: activePatientId,
                              title_en: s.title_en,
                              title_ta: s.title_ta,
                              category: s.category,
                              description_en: s.description_en,
                              description_ta: s.description_ta,
                              recommended_frequency: s.recommended_frequency,
                            });
                            setFeedback(t('dr_fb_preventive_approved'));
                            qc.invalidateQueries({ queryKey: ['doctor-preventive', activePatientId] });
                          }}
                        >
                          {t('dr_approve')}
                        </Button>
                      </div>
                    ))}
                  </div>
                </Card>
              </div>
            </div>
          }
        />

        <Route
          path="appointments"
          element={
            <div className="space-y-6">
            {activePatientId && (
              <Card>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h2 className="text-base font-bold text-slate-900">{t('followUp')}</h2>
                    <p className="text-xs text-slate-600">
                      {t('dr_followup_desc', { name: ehr?.patient.full_name || t('dr_the_active_patient') })}
                    </p>
                  </div>
                  {!showFollowUp && <Button onClick={() => setShowFollowUp(true)}>{t('dr_schedule_followup')}</Button>}
                </div>
                {showFollowUp && (
                  <div className="mt-3">
                    <FollowUpForm
                      patientId={activePatientId}
                      patientName={ehr?.patient.full_name}
                      onDone={(m) => {
                        setFeedback(m);
                        setShowFollowUp(false);
                        qc.invalidateQueries({ queryKey: ['doctor-appointments'] });
                      }}
                      onCancel={() => setShowFollowUp(false)}
                    />
                  </div>
                )}
              </Card>
            )}
            <Card>
              <h2 className="mb-3 text-base font-bold text-slate-900">{t('dr_appt_schedule_title')}</h2>
              <div className="space-y-2.5">
                {appointments.length === 0 && <p className="text-sm text-slate-500">{t('dr_no_appts')}</p>}
                {(appointments as AppointmentRow[]).map((a) => (
                  <div key={a.id} className="flex flex-wrap items-start justify-between gap-2 rounded-lg border border-slate-200 p-3 text-sm">
                    <div className="min-w-0 flex-1">
                      <p className="font-bold">{a.patient_name}</p>
                      <p className="text-xs text-slate-600">{new Date(a.scheduled_start).toLocaleString(locale)} • {label('dr_appt_type_', a.appointment_type)} • {a.reason}</p>
                      <AppointmentMeta appt={a} />
                      {a.status === 'scheduled' && a.appointment_type === 'teleconsultation' && (
                        <div className="mt-2">
                          <AttachMeetLink appt={a} onDone={(m) => setFeedback(m)} />
                        </div>
                      )}
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge tone={a.status === 'completed' ? 'green' : a.status === 'cancelled' ? 'red' : 'blue'}>{label('dr_appt_status_', a.status)}</Badge>
                      {a.status === 'scheduled' && (
                        <Button
                          size="sm"
                          onClick={async () => {
                            await api.patch(`/appointments/${a.id}`, { status: 'completed' });
                            qc.invalidateQueries({ queryKey: ['doctor-appointments'] });
                          }}
                        >
                          {t('dr_mark_completed')}
                        </Button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </Card>
            </div>
          }
        />

        <Route path="symptoms" element={<SymptomAlerts />} />
        <Route path="prevention" element={<PreventionLibrary doctorMode />} />

        <Route
          path="messages"
          element={
            <div className="grid gap-6 lg:grid-cols-3">
              <Card className="lg:col-span-2">
                <h2 className="mb-3 text-base font-bold text-slate-900">{t('dr_comms_title')}</h2>
                <div className="space-y-2.5">
                  {messages.map((m) => (
                    <div key={m.id} className="rounded-lg border border-slate-200 p-3 text-xs">
                      <p className="font-bold text-slate-900">{m.subject}</p>
                      <p className="text-slate-500">{m.sender_name} → {m.recipient_name}</p>
                      <p className="mt-1 text-slate-700">{m.body}</p>
                    </div>
                  ))}
                </div>
              </Card>
              <Card>
                <h3 className="mb-3 text-sm font-bold text-slate-900">{t('dr_message_patient_title')}</h3>
                <form
                  className="space-y-2.5"
                  onSubmit={async (e) => {
                    e.preventDefault();
                    if (!ehr) return;
                    await api.post('/messages', {
                      recipient_user_id: ehr.patient.user_id,
                      patient_id: ehr.patient.id,
                      subject: msgSubject,
                      body: msgBody,
                    });
                    setMsgSubject('');
                    setMsgBody('');
                    qc.invalidateQueries({ queryKey: ['doctor-messages'] });
                  }}
                >
                  <Input label={t('dr_subject')} required value={msgSubject} onChange={(e) => setMsgSubject(e.target.value)} />
                  <textarea aria-label={t('dr_message')} className="w-full rounded-lg border border-slate-300 p-2 text-xs" rows={4} required value={msgBody} onChange={(e) => setMsgBody(e.target.value)} />
                  <Button type="submit" size="sm" className="w-full">{t('dr_send_secure')}</Button>
                </form>
              </Card>
            </div>
          }
        />

        <Route
          path="availability"
          element={
            <Card className="max-w-lg">
              <h2 className="mb-3 text-base font-bold text-slate-900">{t('dr_avail_title')}</h2>
              <div className="space-y-3">
                <Input label={t('dr_monday_slots')} value={availMonday} onChange={(e) => setAvailMonday(e.target.value)} />
                <label className="flex items-center gap-2 text-sm">
                  <input type="checkbox" checked={teleEnabled} onChange={(e) => setTeleEnabled(e.target.checked)} />
                  {t('dr_enable_tele')}
                </label>
                <Button
                  onClick={async () => {
                    await api.put('/doctors/me/availability', {
                      availability_schedule: { monday: availMonday.split(',').map((s) => s.trim()) },
                      teleconsultation_enabled: teleEnabled,
                    });
                    setFeedback(t('dr_fb_avail_saved'));
                  }}
                >
                  {t('dr_save_avail')}
                </Button>
              </div>
            </Card>
          }
        />
      </Routes>
    </PortalLayout>
  );
};

