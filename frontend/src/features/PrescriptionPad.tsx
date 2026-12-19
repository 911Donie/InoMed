import React, { useEffect, useMemo, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { AlertTriangle, ChevronDown, ChevronUp, FilePen, Pencil, Plus, Save, Trash2, UserRound, Wand2 } from 'lucide-react';
import { useAccessibility } from '../contexts/AccessibilityContext';
import { useAuth } from '../contexts/AuthContext';
import { api } from '../services/api';
import { PatientEHR, PatientIntake, Prescription } from '../types/api';
import { Alert, Badge, Button, Card, Input } from '../components/ui/Primitives';
import { apiError, dateLocale, drName } from './common';
import { ConsumptionReport } from './ConsumptionReport';
import { SafetyCheck } from './careloop/SafetyCheck';
import { Rehearsal } from './rehearsal/Rehearsal';
import {
  blankItem,
  dosePattern,
  doseKey,
  DraftItem,
  FOOD_OPTIONS,
  frequencyFor,
  newKey,
  parseQuickLine,
  SlotName,
  SLOTS,
} from './rxUtils';

interface Draft {
  mode: 'new' | 'edit';
  editRxId?: string;
  editVersion?: number;
  diagnosis: string;
  instructions: string;
  reason: string;
  /** Why an allergy warning was overridden; the audit log keeps it */
  override?: string;
  items: DraftItem[];
}

interface PatientRow {
  id: string;
  full_name: string;
  medical_record_number: string;
  biological_sex?: string;
  date_of_birth?: string | null;
}

const DRAFTS_KEY = 'medibridge_rx_drafts';
const emptyDraft = (): Draft => ({ mode: 'new', diagnosis: '', instructions: '', reason: '', items: [blankItem()] });

const loadDrafts = (): Record<string, Draft> => {
  try {
    return JSON.parse(sessionStorage.getItem(DRAFTS_KEY) || '{}');
  } catch {
    return {};
  }
};

const isDirty = (d?: Draft) =>
  !!d && (d.mode === 'edit' || !!d.diagnosis || !!d.instructions || d.items.some((i) => i.medication_name.trim()));

const sexLabel = (t: (k: string) => string, s?: string | null) => {
  if (!s || s === 'unknown') return t('rx_unknown');
  const k = `cr_sex_${s}`;
  const v = t(k);
  return v === k ? s : v;
};

const fromRx = (rx: Prescription): Draft => ({
  mode: 'edit',
  editRxId: rx.id,
  editVersion: rx.version_number,
  diagnosis: rx.diagnosis_reference || '',
  instructions: rx.instructions || '',
  reason: '',
  items: rx.items.map((i) => ({
    key: newKey(),
    medication_name: i.medication_name,
    dosage: i.dosage,
    frequency: i.frequency,
    duration_days: i.duration_days,
    route: i.route || 'oral',
    timing_slots: ((i.timing_slots && i.timing_slots.length ? i.timing_slots : ['morning']) as SlotName[]),
    food_timing: i.food_timing || 'any',
    purpose: i.purpose || '',
    side_effects: i.side_effects || '',
    precautions: i.precautions || '',
    special_instructions: i.special_instructions || '',
  })),
});

/** Paper-style preview. Each drug is underlined and followed by its dose pattern and dose times. */
export const RxPreview: React.FC<{
  patient?: { name: string; sex?: string | null; age?: number | null; mrn?: string | null };
  doctorName?: string | null;
  diagnosis?: string | null;
  instructions?: string | null;
  items: { medication_name: string; dosage: string; timing_slots: string[]; food_timing?: string | null; duration_days: number; purpose?: string | null }[];
  date?: string;
}> = ({ patient, doctorName, diagnosis, instructions, items, date }) => {
  const { t, language } = useAccessibility();
  const shown = items.filter((i) => i.medication_name.trim());
  return (
    <div className="rounded-lg border border-slate-300 bg-[#fffdf8] p-5 font-serif text-slate-900 shadow-sm">
      <div className="flex items-baseline justify-between border-b border-slate-300 pb-2">
        <span className="text-3xl font-bold italic text-sky-900">℞</span>
        <span className="text-xs text-slate-500">{date || new Date().toLocaleDateString(dateLocale(language))}</span>
      </div>
      {patient && (
        <p className="mt-2 text-sm">
          <strong>{patient.name}</strong>
          {' • '}
          {sexLabel(t, patient.sex)}
          {' • '}
          {patient.age != null ? t('rx_years', { n: patient.age }) : t('rx_unknown')}
          {patient.mrn ? <span className="text-slate-500"> • MRN {patient.mrn}</span> : null}
        </p>
      )}
      {diagnosis && <p className="mt-1 text-sm"><span className="text-slate-500">{t('rx_diagnosis')}:</span> {diagnosis}</p>}
      {shown.length === 0 ? (
        <p className="mt-4 text-sm italic text-slate-400">{t('rx_empty_preview')}</p>
      ) : (
        <ol className="mt-3 space-y-3">
          {shown.map((i, idx) => (
            <li key={idx} className="text-sm leading-relaxed">
              <span className="mr-1 text-slate-500">{idx + 1}.</span>
              <span className="font-semibold underline decoration-sky-700 decoration-2 underline-offset-4">{i.medication_name}</span>{' '}
              <span>{i.dosage}</span>
              <span className="ml-2 font-mono text-sm font-semibold text-sky-900">{dosePattern(i.timing_slots)}</span>
              <span className="text-slate-600"> — {t('rx_doses_per_day', { n: i.timing_slots.length })}, {t('rx_for_days', { n: i.duration_days })}</span>
              {i.food_timing && i.food_timing !== 'any' && <span className="text-slate-600">, {t(`food_${i.food_timing}`).toLowerCase()}</span>}
              <div className="mt-1 flex flex-wrap gap-1 pl-4 font-sans">
                {SLOTS.filter((s) => i.timing_slots.includes(s)).map((s) => (
                  <span key={s} className="rounded border border-sky-200 bg-sky-50 px-1.5 py-0.5 text-[11px] font-medium text-sky-800">
                    ☐ {t(doseKey(s))}
                  </span>
                ))}
              </div>
              {i.purpose && <p className="pl-4 font-sans text-[11px] text-slate-500">{t('purpose')}: {i.purpose}</p>}
            </li>
          ))}
        </ol>
      )}
      {instructions && (
        <p className="mt-3 border-t border-dashed border-slate-300 pt-2 text-sm"><span className="text-slate-500">{t('rx_advice')}:</span> {instructions}</p>
      )}
      {doctorName && <p className="mt-4 text-right text-sm italic">— {drName(doctorName)}</p>}
    </div>
  );
};

export const PrescriptionPad: React.FC<{
  patients: PatientRow[];
  activePatientId: string | null;
  onSelectPatient: (id: string) => void;
  onFeedback: (msg: string) => void;
}> = ({ patients, activePatientId, onSelectPatient, onFeedback }) => {
  const { t, language } = useAccessibility();
  const { user } = useAuth();
  const qc = useQueryClient();
  const locale = dateLocale(language);
  const [drafts, setDrafts] = useState<Record<string, Draft>>(loadDrafts);
  const [quick, setQuick] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [openMore, setOpenMore] = useState<string | null>(null);
  const [rehearseKey, setRehearseKey] = useState<string | null>(null);
  const [observed, setObserved] = useState('');
  const [observedDirty, setObservedDirty] = useState(false);

  const pid = activePatientId;

  useEffect(() => {
    try {
      // Session only, like the chat history: drafts survive switching patients and reloads, not closing the tab
      sessionStorage.setItem(DRAFTS_KEY, JSON.stringify(drafts));
    } catch {
      /* ignore */
    }
  }, [drafts]);

  const { data: intake } = useQuery<PatientIntake>({
    queryKey: ['patient-intake', pid],
    enabled: !!pid,
    queryFn: async () => (await api.get(`/patients/${pid}/intake`)).data,
  });
  const { data: ehr } = useQuery<PatientEHR>({
    queryKey: ['doctor-patient-ehr', pid],
    enabled: !!pid,
    queryFn: async () => (await api.get(`/patients/${pid}/ehr`)).data,
  });

  useEffect(() => {
    setObserved(intake?.observed_symptoms || '');
    setObservedDirty(false);
  }, [intake?.patient_id, intake?.observed_symptoms]);

  useEffect(() => {
    setError(null);
    setQuick('');
    setOpenMore(null);
  }, [pid]);

  const draft: Draft = (pid && drafts[pid]) || emptyDraft();
  const setDraft = (patch: Partial<Draft>) => {
    if (!pid) return;
    setDrafts((all) => ({ ...all, [pid]: { ...((all[pid] as Draft) || emptyDraft()), ...patch } }));
  };
  const setItem = (key: string, patch: Partial<DraftItem>) =>
    setDraft({ items: draft.items.map((i) => (i.key === key ? { ...i, ...patch } : i)) });

  const activeRx = useMemo(() => (ehr?.prescriptions || []).filter((r) => r.status === 'active'), [ehr]);

  if (patients.length === 0) {
    return <Alert tone="info">{t('rx_no_patients')}</Alert>;
  }

  const addQuick = () => {
    const parsed = parseQuickLine(quick);
    if (!parsed) {
      setError(t('rx_quick_failed'));
      return;
    }
    setError(null);
    const items = draft.items.filter((i) => i.medication_name.trim());
    setDraft({ items: [...items, parsed] });
    setQuick('');
  };

  const valid = draft.items.filter((i) => i.medication_name.trim().length >= 2 && i.dosage.trim() && i.timing_slots.length > 0);

  const submit = async () => {
    if (!pid) return;
    setError(null);
    if (valid.length === 0 || valid.length !== draft.items.filter((i) => i.medication_name.trim()).length) {
      setError(t('rx_need_drug'));
      return;
    }
    if (draft.mode === 'edit' && draft.reason.trim().length < 3) {
      setError(t('rx_need_reason'));
      return;
    }
    const items = valid.map((i) => ({
      medication_name: i.medication_name.trim(),
      dosage: i.dosage.trim(),
      frequency: frequencyFor(i.timing_slots),
      duration_days: Math.max(1, Math.min(365, Number(i.duration_days) || 1)),
      route: i.route || 'oral',
      timing_slots: SLOTS.filter((s) => i.timing_slots.includes(s)),
      food_timing: i.food_timing || null,
      purpose: i.purpose.trim() || null,
      side_effects: i.side_effects.trim() || null,
      precautions: i.precautions.trim() || null,
      special_instructions: i.special_instructions.trim() || null,
    }));
    setSaving(true);
    try {
      if (draft.mode === 'edit' && draft.editRxId) {
        await api.post(`/prescriptions/${draft.editRxId}/amend`, {
          amendment_reason: draft.reason.trim(),
          safety_override_reason: draft.override?.trim() || null,
          tz_offset_minutes: new Date().getTimezoneOffset(),
          diagnosis_reference: draft.diagnosis.trim(),
          instructions: draft.instructions.trim(),
          items,
        });
        onFeedback(t('rx_updated'));
      } else {
        await api.post('/prescriptions', {
          patient_id: pid,
          safety_override_reason: draft.override?.trim() || null,
          diagnosis_reference: draft.diagnosis.trim() || null,
          instructions: draft.instructions.trim() || null,
          items,
        });
        onFeedback(t('rx_issued'));
      }
      setDrafts((all) => {
        const next = { ...all };
        delete next[pid];
        return next;
      });
      qc.invalidateQueries({ queryKey: ['doctor-patient-ehr', pid] });
      ['care-pulse', 'care-loop', 'safety-check'].forEach((k) => qc.invalidateQueries({ queryKey: [k] }));
      qc.invalidateQueries({ queryKey: ['consumption-report', pid] });
    } catch (err) {
      setError(apiError(err, t('dr_err_rx_create')));
    } finally {
      setSaving(false);
    }
  };

  const saveObserved = async () => {
    if (!pid) return;
    try {
      await api.put(`/patients/${pid}/intake`, { observed_symptoms: observed });
      setObservedDirty(false);
      onFeedback(t('rx_observed_saved'));
      qc.invalidateQueries({ queryKey: ['patient-intake', pid] });
    } catch (err) {
      setError(apiError(err, 'Could not save'));
    }
  };

  const discard = () => {
    if (!pid) return;
    setDrafts((all) => {
      const next = { ...all };
      delete next[pid];
      return next;
    });
  };

  const current = patients.find((p) => p.id === pid);
  const named = draft.items.filter((i) => i.medication_name.trim().length > 2);
  const rehearsed = named.find((i) => i.key === rehearseKey) || named[0];

  return (
    <div className="space-y-5">
      {/* Patient switcher */}
      <div>
        <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">{t('rx_patients')}</p>
        <div className="flex gap-2 overflow-x-auto pb-1" role="tablist">
          {patients.map((p) => {
            const active = p.id === pid;
            return (
              <button
                key={p.id}
                role="tab"
                aria-selected={active}
                onClick={() => onSelectPatient(p.id)}
                className={`relative flex shrink-0 items-center gap-2 rounded-lg border px-3 py-2 text-left text-sm transition-colors ${
                  active ? 'border-sky-600 bg-sky-700 text-white shadow' : 'border-slate-200 bg-white text-slate-700 hover:border-sky-300'
                }`}
              >
                <UserRound className={`h-4 w-4 ${active ? 'text-sky-100' : 'text-slate-400'}`} />
                <span className="font-medium">{p.full_name}</span>
                {isDirty(drafts[p.id]) && (
                  <span title={t('rx_draft_kept')} className={`h-2 w-2 rounded-full ${active ? 'bg-amber-300' : 'bg-amber-500'}`} />
                )}
              </button>
            );
          })}
        </div>
      </div>

      {/* Who this prescription is for */}
      <Card className="border-l-4 border-l-sky-700">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-wide text-sky-800">{t('rx_writing_for')}</p>
            <p className="text-xl font-semibold text-slate-900">{intake?.full_name || current?.full_name}</p>
            <div className="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-sm text-slate-700">
              <span><span className="text-slate-500">{t('rx_sex')}:</span> <strong>{sexLabel(t, intake?.biological_sex)}</strong></span>
              <span><span className="text-slate-500">{t('rx_age')}:</span> <strong>{intake?.age != null ? t('rx_years', { n: intake.age }) : t('rx_unknown')}</strong></span>
              <span className="text-slate-500">MRN {intake?.medical_record_number || current?.medical_record_number}</span>
              {intake?.blood_group && intake.blood_group !== 'unknown' && <span className="text-slate-500">{intake.blood_group}</span>}
            </div>
          </div>
          <div className="max-w-sm text-sm">
            <p className="flex items-center gap-1.5 text-xs font-semibold text-rose-700"><AlertTriangle className="h-3.5 w-3.5" />{t('rx_allergies')}</p>
            <p className={intake?.allergies.length ? 'font-medium text-rose-800' : 'text-slate-500'}>
              {intake?.allergies.length ? intake.allergies.join(', ') : t('rx_none')}
            </p>
          </div>
        </div>

        <div className="mt-4 grid gap-4 lg:grid-cols-2">
          <div className="space-y-2 text-sm">
            {intake?.consultation_need && (
              <p><span className="font-semibold text-slate-800">{t('rx_need')}:</span> {intake.consultation_need}</p>
            )}
            <div>
              <p className="text-xs font-semibold text-slate-600">{t('rx_reported')}</p>
              <p className="text-slate-800">{intake?.preliminary_symptoms || <span className="text-slate-400">—</span>}</p>
            </div>
            {intake && intake.recent_symptoms.length > 0 && (
              <div>
                <p className="text-xs font-semibold text-slate-600">{t('rx_recent_logs')}</p>
                <div className="mt-1 flex flex-wrap gap-1.5">
                  {intake.recent_symptoms.map((s, i) => (
                    <Badge key={i} tone={s.triage_level === 'routine' ? 'neutral' : s.triage_level === 'attention' ? 'amber' : 'red'}>
                      {s.symptom} {s.severity}/10 • {new Date(s.date).toLocaleDateString(locale, { day: 'numeric', month: 'short' })}
                    </Badge>
                  ))}
                </div>
              </div>
            )}
          </div>
          <div>
            <label htmlFor="rx-observed" className="text-xs font-semibold text-slate-600">{t('rx_observed')}</label>
            <textarea
              id="rx-observed"
              rows={2}
              value={observed}
              onChange={(e) => {
                setObserved(e.target.value);
                setObservedDirty(true);
              }}
              placeholder={t('rx_observed_ph')}
              className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm focus:border-sky-600 focus:outline-none focus:ring-2 focus:ring-sky-100"
            />
            {observedDirty && (
              <Button size="sm" variant="secondary" onClick={saveObserved}><Save className="h-3.5 w-3.5" /> {t('rx_save_observed')}</Button>
            )}
          </div>
        </div>
      </Card>

      <div className="grid gap-5 xl:grid-cols-5">
        {/* Editor */}
        <Card className="xl:col-span-3">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
              <FilePen className="h-4 w-4 text-sky-700" />
              {draft.mode === 'edit' ? t('rx_editing', { v: draft.editVersion ?? 1, next: (draft.editVersion ?? 1) + 1 }) : t('rx_new')}
            </h2>
            {isDirty(draft) && (
              <Button size="sm" variant="ghost" onClick={discard}><Trash2 className="h-3.5 w-3.5" /> {t('rx_discard')}</Button>
            )}
          </div>

          <div className="space-y-3">
            <Input id="rx-dx" label={t('rx_diagnosis')} value={draft.diagnosis} onChange={(e) => setDraft({ diagnosis: e.target.value })} placeholder={t('rx_diagnosis_ph')} />

            <div className="rounded-lg border border-dashed border-sky-300 bg-sky-50/40 p-3">
              <label htmlFor="rx-quick" className="flex items-center gap-1.5 text-xs font-semibold text-sky-900"><Wand2 className="h-3.5 w-3.5" /> {t('rx_quick_add')}</label>
              <div className="mt-1 flex gap-2">
                <input
                  id="rx-quick"
                  value={quick}
                  onChange={(e) => setQuick(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter') {
                      e.preventDefault();
                      addQuick();
                    }
                  }}
                  placeholder={t('rx_quick_ph')}
                  className="flex-1 rounded-md border border-slate-300 bg-white px-3 py-2 text-sm focus:border-sky-600 focus:outline-none"
                />
                <Button type="button" size="sm" onClick={addQuick} disabled={!quick.trim()}><Plus className="h-4 w-4" /></Button>
              </div>
              <p className="mt-1 text-[11px] text-slate-500">{t('rx_quick_help')}</p>
            </div>

            {draft.items.map((it, idx) => (
              <div key={it.key} onFocusCapture={() => setRehearseKey(it.key)} className="rounded-lg border border-slate-200 p-3">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold text-slate-500">#{idx + 1}</span>
                  {draft.items.length > 1 && (
                    <button
                      type="button"
                      onClick={() => setDraft({ items: draft.items.filter((x) => x.key !== it.key) })}
                      className="inline-flex items-center gap-1 text-xs text-rose-700 hover:underline"
                    >
                      <Trash2 className="h-3 w-3" /> {t('rx_remove')}
                    </button>
                  )}
                </div>
                <div className="mt-2 grid gap-2 sm:grid-cols-3">
                  <div className="sm:col-span-2">
                    <Input id={`n-${it.key}`} label={t('rx_drug')} value={it.medication_name} onChange={(e) => setItem(it.key, { medication_name: e.target.value })} placeholder="Dolo 650" />
                  </div>
                  <Input id={`s-${it.key}`} label={t('rx_strength')} value={it.dosage} onChange={(e) => setItem(it.key, { dosage: e.target.value })} placeholder={t('rx_strength_ph')} />
                </div>
                <div className="mt-2">
                  <p className="mb-1 text-xs font-medium text-slate-600">
                    {t('rx_when')} <span className="ml-1 font-mono text-sky-800">{dosePattern(it.timing_slots)}</span>
                  </p>
                  <div className="flex flex-wrap gap-1.5">
                    {SLOTS.map((s) => {
                      const on = it.timing_slots.includes(s);
                      return (
                        <button
                          type="button"
                          key={s}
                          aria-pressed={on}
                          onClick={() =>
                            setItem(it.key, {
                              timing_slots: on ? it.timing_slots.filter((x) => x !== s) : SLOTS.filter((x) => x === s || it.timing_slots.includes(x)),
                            })
                          }
                          className={`rounded-md border px-2.5 py-1 text-xs font-medium transition-colors ${
                            on ? 'border-sky-700 bg-sky-700 text-white' : 'border-slate-300 bg-white text-slate-600 hover:border-sky-400'
                          }`}
                        >
                          {t(doseKey(s))}
                        </button>
                      );
                    })}
                  </div>
                </div>
                <div className="mt-2 grid gap-2 sm:grid-cols-3">
                  <Input
                    id={`d-${it.key}`}
                    label={t('rx_days')}
                    type="number"
                    min={1}
                    max={365}
                    value={String(it.duration_days)}
                    onChange={(e) => setItem(it.key, { duration_days: Number(e.target.value) || 1 })}
                  />
                  <div className="space-y-1 sm:col-span-2">
                    <label htmlFor={`f-${it.key}`} className="block text-xs font-medium text-slate-600">{t('rx_food')}</label>
                    <select
                      id={`f-${it.key}`}
                      value={it.food_timing}
                      onChange={(e) => setItem(it.key, { food_timing: e.target.value })}
                      className="w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm"
                    >
                      {FOOD_OPTIONS.map((f) => (
                        <option key={f} value={f}>{t(`food_${f}`)}</option>
                      ))}
                    </select>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => setOpenMore(openMore === it.key ? null : it.key)}
                  className="mt-2 inline-flex items-center gap-1 text-xs font-medium text-sky-800 hover:underline"
                >
                  {openMore === it.key ? <ChevronUp className="h-3 w-3" /> : <ChevronDown className="h-3 w-3" />} {t('rx_more')}
                </button>
                {openMore === it.key && (
                  <div className="mt-2 grid gap-2 sm:grid-cols-3">
                    <Input id={`p-${it.key}`} label={t('purpose')} value={it.purpose} onChange={(e) => setItem(it.key, { purpose: e.target.value })} placeholder={t('dr_purpose_ph')} />
                    <Input id={`se-${it.key}`} label={t('sideEffects')} value={it.side_effects} onChange={(e) => setItem(it.key, { side_effects: e.target.value })} />
                    <Input id={`pr-${it.key}`} label={t('precautions')} value={it.precautions} onChange={(e) => setItem(it.key, { precautions: e.target.value })} />
                  </div>
                )}
              </div>
            ))}

            <Button type="button" variant="outline" size="sm" onClick={() => setDraft({ items: [...draft.items, blankItem()] })}>
              <Plus className="h-3.5 w-3.5" /> {t('rx_add_drug')}
            </Button>

            <div className="space-y-1">
              <label htmlFor="rx-adv" className="block text-xs font-medium text-slate-600">{t('rx_advice')}</label>
              <textarea
                id="rx-adv"
                rows={2}
                value={draft.instructions}
                onChange={(e) => setDraft({ instructions: e.target.value })}
                className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm focus:border-sky-600 focus:outline-none focus:ring-2 focus:ring-sky-100"
              />
            </div>

            {draft.mode === 'edit' && (
              <Input id="rx-reason" label={t('rx_edit_reason')} required value={draft.reason} onChange={(e) => setDraft({ reason: e.target.value })} placeholder={t('rx_edit_reason_ph')} />
            )}

            {pid && (
              <SafetyCheck
                patientId={pid}
                items={draft.items.map((i) => ({ medication_name: i.medication_name, dosage: i.dosage }))}
                replaces={draft.editRxId}
                reason={draft.override || ''}
                onReason={(override) => setDraft({ override })}
              />
            )}

            {error && <Alert tone="danger">{error}</Alert>}

            <div className="flex flex-wrap gap-2">
              <Button onClick={submit} disabled={saving}>
                {draft.mode === 'edit' ? t('rx_save_version') : t('rx_sign_issue')}
              </Button>
              {draft.mode === 'edit' && (
                <Button variant="ghost" onClick={discard}>{t('ft_cancel')}</Button>
              )}
            </div>
          </div>
        </Card>

        {/* Live preview + this patient's prescriptions */}
        <div className="min-w-0 space-y-4 xl:col-span-2">
          {pid && rehearsed && (
            <div className="space-y-2">
              {named.length > 1 && (
                <div className="flex flex-wrap gap-1.5">
                  {named.map((i) => (
                    <button
                      key={i.key}
                      type="button"
                      aria-pressed={i.key === rehearsed.key}
                      onClick={() => setRehearseKey(i.key)}
                      className={`rounded-md border px-2.5 py-1 text-xs font-medium ${i.key === rehearsed.key ? 'border-sky-700 bg-sky-700 text-white' : 'border-slate-300 bg-white text-slate-600 hover:border-sky-400'}`}
                    >
                      {i.medication_name}
                    </button>
                  ))}
                </div>
              )}
              <Rehearsal
                patientId={pid}
                patientName={intake?.full_name || current?.full_name || ''}
                item={{
                  medication_name: rehearsed.medication_name,
                  dosage: rehearsed.dosage,
                  frequency: frequencyFor(rehearsed.timing_slots),
                  duration_days: rehearsed.duration_days,
                  food_timing: rehearsed.food_timing || null,
                  timing_slots: rehearsed.timing_slots.length ? rehearsed.timing_slots : null,
                }}
                onSlots={(slots) => setItem(rehearsed.key, { timing_slots: SLOTS.filter((s) => slots.includes(s)) })}
              />
            </div>
          )}
          <div>
            <p className="mb-1.5 text-xs font-semibold uppercase tracking-wide text-slate-500">{t('rx_preview')}</p>
            <RxPreview
              patient={{ name: intake?.full_name || current?.full_name || '', sex: intake?.biological_sex, age: intake?.age, mrn: intake?.medical_record_number }}
              doctorName={user?.full_name}
              diagnosis={draft.diagnosis}
              instructions={draft.instructions}
              items={draft.items}
            />
            <p className="mt-1.5 text-[11px] text-slate-500">{t('rx_underline_note')}</p>
          </div>

          <Card>
            <h3 className="mb-2 text-sm font-semibold text-slate-900">{t('rx_existing', { name: intake?.full_name || current?.full_name || '' })}</h3>
            {activeRx.length === 0 && <p className="text-xs text-slate-500">{t('rx_none_yet')}</p>}
            <div className="space-y-2">
              {activeRx.map((rx) => (
                <div key={rx.id} className={`rounded-lg border p-2.5 text-xs ${draft.editRxId === rx.id ? 'border-amber-300 bg-amber-50/50' : 'border-slate-200'}`}>
                  <div className="flex items-center justify-between gap-2">
                    <p className="font-semibold text-slate-900">{rx.diagnosis_reference || t('dr_prescription')} <span className="font-normal text-slate-500">v{rx.version_number}</span></p>
                    <Button size="sm" variant="outline" onClick={() => pid && setDrafts((all) => ({ ...all, [pid]: fromRx(rx) }))}>
                      <Pencil className="h-3 w-3" /> {t('rx_edit')}
                    </Button>
                  </div>
                  <p className="mt-0.5 text-slate-500">{drName(rx.creator_doctor_name)} • {new Date(rx.created_at).toLocaleDateString(locale)}</p>
                  <ul className="mt-1.5 space-y-0.5">
                    {rx.items.map((i) => (
                      <li key={i.id}>
                        <span className="font-medium underline decoration-sky-600 underline-offset-2">{i.medication_name}</span> {i.dosage}{' '}
                        <span className="font-mono text-sky-800">{dosePattern(i.timing_slots)}</span> • {t('rx_for_days', { n: i.duration_days })}
                      </li>
                    ))}
                  </ul>
                </div>
              ))}
            </div>
          </Card>
        </div>
      </div>

      {pid && <ConsumptionReport patientId={pid} />}
    </div>
  );
};
