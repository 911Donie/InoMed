import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Stethoscope, Thermometer } from 'lucide-react';
import { useAccessibility } from '../contexts/AccessibilityContext';
import { api } from '../services/api';
import { SymptomLog } from '../types/api';
import { Alert, Badge, Button, Card, Input } from '../components/ui/Primitives';
import { TriageBadge, apiError, dateLocale, drName } from './common';

const COMMON_SYMPTOMS: Record<string, string[]> = {
  en: ['Fever', 'Cough', 'Headache', 'Sore throat', 'Body ache', 'Dizziness', 'Stomach pain', 'Vomiting', 'Breathlessness'],
  ta: ['காய்ச்சல்', 'இருமல்', 'தலைவலி', 'தொண்டை வலி', 'உடல் வலி', 'தலைச்சுற்றல்', 'வயிற்று வலி', 'வாந்தி', 'மூச்சுத் திணறல்'],
  hi: ['बुखार', 'खांसी', 'सिरदर्द', 'गले में खराश', 'बदन दर्द', 'चक्कर', 'पेट दर्द', 'उल्टी', 'सांस फूलना'],
};

const severityTone = (v: number) => (v >= 8 ? 'accent-rose-600' : v >= 5 ? 'accent-amber-500' : 'accent-emerald-600');

export const SymptomTracker: React.FC<{ showForm?: boolean }> = ({ showForm = true }) => {
  const { t, language, pick } = useAccessibility();
  const qc = useQueryClient();
  const [symptom, setSymptom] = useState('');
  const [severity, setSeverity] = useState(3);
  const [temp, setTemp] = useState('');
  const [onset, setOnset] = useState('');
  const [notes, setNotes] = useState('');
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<SymptomLog | null>(null);
  const [error, setError] = useState<string | null>(null);

  const { data: logs = [] } = useQuery<SymptomLog[]>({
    queryKey: ['symptoms-me'],
    queryFn: async () => (await api.get('/symptoms/me')).data,
  });

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!symptom.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const res = await api.post<SymptomLog>('/symptoms', {
        symptom: symptom.trim(),
        severity,
        temperature_c: temp ? Number(temp) : null,
        onset_date: onset || null,
        notes: notes.trim() || null,
      });
      setResult(res.data);
      setSymptom('');
      setSeverity(3);
      setTemp('');
      setNotes('');
      qc.invalidateQueries({ queryKey: ['symptoms-me'] });
      qc.invalidateQueries({ queryKey: ['patient-audit'] });
    } catch (err) {
      setError(apiError(err, t('ft_symptomSaveFailed')));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="grid gap-6 lg:grid-cols-5">
      {showForm && <div className="space-y-4 lg:col-span-2">
        <Card>
          <div className="mb-1 flex items-center gap-2">
            <Stethoscope className="h-5 w-5 text-sky-700" />
            <h2 className="text-base font-semibold text-slate-900">{t('logSymptom')}</h2>
          </div>
          <p className="mb-4 text-xs text-slate-600">{t('symptomIntro')}</p>
          <form className="space-y-3" onSubmit={submit}>
            <Input
              id="symptom-name"
              label={t('symptom')}
              required
              maxLength={120}
              list="symptom-suggestions"
              value={symptom}
              onChange={(e) => setSymptom(e.target.value)}
            />
            <datalist id="symptom-suggestions">
              {(COMMON_SYMPTOMS[language] || COMMON_SYMPTOMS.en).map((s) => (
                <option key={s} value={s} />
              ))}
            </datalist>
            <div className="flex flex-wrap gap-1.5">
              {(COMMON_SYMPTOMS[language] || COMMON_SYMPTOMS.en).slice(0, 6).map((s) => (
                <button
                  type="button"
                  key={s}
                  onClick={() => setSymptom(s)}
                  className="rounded-full border border-slate-200 px-2.5 py-0.5 text-[11px] text-slate-700 hover:border-sky-400 hover:bg-sky-50"
                >
                  {s}
                </button>
              ))}
            </div>
            <div className="space-y-1">
              <label htmlFor="symptom-severity" className="block text-xs font-semibold uppercase tracking-wide text-slate-600">
                {t('severity')}: <span className="text-slate-900">{severity}/10</span>
              </label>
              <input
                id="symptom-severity"
                type="range"
                min={0}
                max={10}
                value={severity}
                onChange={(e) => setSeverity(Number(e.target.value))}
                className={`w-full ${severityTone(severity)}`}
              />
              <div className="flex justify-between text-[10px] text-slate-400">
                <span>0</span>
                <span>5</span>
                <span>10</span>
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <Input id="symptom-temp" label={t('temperature')} type="number" step="0.1" min={30} max={45} value={temp} onChange={(e) => setTemp(e.target.value)} />
              <Input id="symptom-onset" label={t('onsetDate')} type="date" max={new Date().toISOString().slice(0, 10)} value={onset} onChange={(e) => setOnset(e.target.value)} />
            </div>
            <div className="space-y-1">
              <label htmlFor="symptom-notes" className="block text-xs font-semibold uppercase tracking-wide text-slate-600">
                {t('notes')}
              </label>
              <textarea
                id="symptom-notes"
                rows={3}
                maxLength={2000}
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                className="w-full rounded-lg border border-slate-300 p-2 text-sm focus:border-sky-600 focus:outline-none"
              />
            </div>
            <Button type="submit" className="w-full" disabled={busy}>
              {t('submit')}
            </Button>
          </form>
        </Card>

        {error && <Alert tone="danger">{error}</Alert>}
        {result && (
          <Alert
            tone={result.triage_level === 'routine' ? 'success' : result.triage_level === 'attention' ? 'warning' : 'danger'}
            title={`${t(`level_${result.triage_level}`)}${result.doctors_notified ? ` • ${t('doctorAlerted')}` : ''}`}
          >
            <p>{pick(result.advice)}</p>
            {result.no_care_team && (
              <p className="mt-1 text-xs font-semibold">
                {t('ft_noCareTeam')}
              </p>
            )}
            <ul className="mt-2 list-disc pl-4 text-xs">
              {result.triage_reasons.map((r, i) => (
                <li key={i}>{r}</li>
              ))}
            </ul>
          </Alert>
        )}
      </div>}

      <Card className={showForm ? 'lg:col-span-3' : 'lg:col-span-5'}>
        <h2 className="mb-3 text-base font-semibold text-slate-900">{t('symptomHistory')}</h2>
        {logs.length === 0 && <p className="text-sm text-slate-500">—</p>}
        <ol className="space-y-2.5">
          {logs.map((l) => (
            <li key={l.id} className="rounded-lg border border-slate-200 p-3 text-sm">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-semibold text-slate-900">{l.symptom}</span>
                  <TriageBadge level={l.triage_level} />
                  <Badge tone={l.status === 'open' ? 'amber' : l.status === 'acknowledged' ? 'blue' : 'neutral'}>{t(`status_${l.status}`)}</Badge>
                </div>
                <span className="text-xs text-slate-500">{new Date(l.created_at).toLocaleString(dateLocale(language))}</span>
              </div>
              <div className="mt-1 flex flex-wrap gap-3 text-xs text-slate-600">
                <span>
                  {t('severity')}: <strong>{l.severity}/10</strong>
                </span>
                {l.temperature_c != null && (
                  <span className="inline-flex items-center gap-1">
                    <Thermometer className="h-3 w-3" /> {l.temperature_c.toFixed(1)} °C
                  </span>
                )}
              </div>
              {l.notes && <p className="mt-1 text-xs text-slate-600">{l.notes}</p>}
              {l.doctor_response && (
                <div className="mt-2 rounded-md border border-sky-200 bg-sky-50 p-2 text-xs text-sky-900">
                  <p className="font-semibold">
                    {t('doctorResponse')}
                    {l.reviewed_by ? ` — ${drName(l.reviewed_by)}` : ''}
                  </p>
                  <p className="mt-0.5">{l.doctor_response}</p>
                </div>
              )}
            </li>
          ))}
        </ol>
      </Card>
    </div>
  );
};
