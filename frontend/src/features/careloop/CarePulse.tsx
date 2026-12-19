import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { CalendarPlus, ExternalLink } from 'lucide-react';
import { useAccessibility } from '../../contexts/AccessibilityContext';
import { api } from '../../services/api';
import { Alert, Badge, Button, Card } from '../../components/ui/Primitives';
import { FollowUpForm } from '../DoctorFeatures';
import { dateLocale, districtName } from '../common';
import { CareLoop, Pulse, PulseReason, PulseRow, SideEffectLink } from './types';

const BAND_TONE = { today: 'red', this_week: 'amber', steady: 'green' } as const;

/** Turns a reason code into one readable sentence in the doctor's language. */
export const useReasonText = () => {
  const { t, pick } = useAccessibility();
  return (r: PulseReason) => {
    const vars: Record<string, string | number> = {};
    Object.entries(r.params).forEach(([k, v]) => {
      vars[k] = v && typeof v === 'object' ? String(pick(v) ?? '') : v;
    });
    return t(`cl_r_${r.code}`, vars);
  };
};

const Reasons: React.FC<{ pulse: Pulse }> = ({ pulse }) => {
  const text = useReasonText();
  return (
    <ul className="space-y-1.5">
      {pulse.reasons.map((r) => (
        <li key={r.code + JSON.stringify(r.params)} className="flex gap-3 text-base text-slate-900">
          <span className="w-8 shrink-0 text-right tabular-nums text-slate-500">+{r.points}</span>
          <span>{text(r)}</span>
        </li>
      ))}
    </ul>
  );
};

type Tri = 'yes' | 'no' | 'unknown';
const band = (n: number) => (n >= 9 ? 'definite' : n >= 5 ? 'probable' : n >= 1 ? 'possible' : 'doubtful');

/** Naranjo scale with the two answers the record holds already filled in; the doctor completes the rest. */
const NaranjoSheet: React.FC<{ link: SideEffectLink }> = ({ link }) => {
  const { t } = useAccessibility();
  const [answers, setAnswers] = useState<Record<string, Tri>>(link.naranjo.answers);
  const score = link.naranjo.items.reduce((sum, i) => sum + i[answers[i.key] || 'unknown'], 0);
  return (
    <div className="mt-3 rounded-lg bg-slate-100 p-4">
      <p className="text-base font-semibold text-slate-900" aria-live="polite">
        {t('cl_nj_score', { score })}: {t(`cl_nj_band_${band(score)}`)}
      </p>
      <p className="text-sm text-slate-600">{t('cl_nj_hint')}</p>
      <ul className="mt-3 divide-y divide-slate-200">
        {link.naranjo.items.map((i) => (
          <li key={i.key} className="flex flex-wrap items-center justify-between gap-2 py-2 text-sm sm:flex-nowrap">
            <span className="min-w-0 text-slate-900">
              {t(`cl_nj_${i.key}`)}
              {link.naranjo.answers[i.key] && <span className="ml-1.5 text-slate-600">({t('cl_nj_from_record')})</span>}
            </span>
            <span className="inline-flex shrink-0 overflow-hidden rounded-lg border border-slate-300" role="group" aria-label={t(`cl_nj_${i.key}`)}>
              {(['yes', 'no', 'unknown'] as Tri[]).map((a) => {
                const on = (answers[i.key] || 'unknown') === a;
                return (
                  <button key={a} type="button" aria-pressed={on} onClick={() => setAnswers({ ...answers, [i.key]: a })} className={`px-3 py-1 text-sm ${on ? 'bg-sky-700 text-white' : 'bg-white text-slate-700 hover:bg-sky-50'}`}>
                    {t(`cl_nj_a_${a}`)}
                  </button>
                );
              })}
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
};

const SideEffectRow: React.FC<{ l: SideEffectLink }> = ({ l }) => {
  const { t, pick, language } = useAccessibility();
  const [open, setOpen] = useState(false);
  const d = (iso: string) => new Date(iso).toLocaleDateString(dateLocale(language), { day: 'numeric', month: 'short' });
  return (
    <div className="py-4 first:pt-0 last:pb-0">
      <div className="flex items-center gap-3 text-sm">
        <div>
          <p className="font-semibold text-slate-900">{l.medicine}</p>
          <p className="text-slate-600">{t('cl_se_started', { date: d(l.started) })}</p>
        </div>
        <div className="relative mx-1 h-0.5 min-w-16 flex-1 bg-amber-400">
          <span className="absolute inset-x-0 -top-6 text-center text-slate-700">{t('cl_se_days', { n: l.days_after_start })}</span>
          <span className="absolute -left-1 -top-1 h-2.5 w-2.5 rounded-full bg-sky-700" />
          <span className="absolute -right-1 -top-1 h-2.5 w-2.5 rounded-full bg-rose-600" />
        </div>
        <div className="text-right">
          <p className="font-semibold text-slate-900">{pick(l.symptom)}</p>
          <p className="text-slate-600">{t('cl_se_reported', { date: d(l.onset), severity: l.severity })}</p>
        </div>
      </div>
      <p className="mt-3 text-sm text-slate-700">
        {t('cl_se_listed', { by: l.listed_by.map((b) => t(`cl_se_by_${b}`)).join(', ') })}{' '}
        {l.source && (
          <a href={l.source.url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 underline underline-offset-2">
            {l.source.title} <ExternalLink className="h-3 w-3" />
          </a>
        )}
      </p>
      <p className="mt-1 text-sm font-medium text-slate-900">{t('cl_se_cascade')}</p>
      <Button className="mt-2" size="sm" variant="outline" aria-expanded={open} onClick={() => setOpen(!open)}>
        {t(open ? 'cl_nj_close' : 'cl_nj_open')}
      </Button>
      {open && <NaranjoSheet link={l} />}
    </div>
  );
};

/** Symptoms that began after a medicine known to cause them. Nothing is shown when there are none. */
const PatientLoop: React.FC<{ patientId: string }> = ({ patientId }) => {
  const { t } = useAccessibility();
  const { data } = useQuery<CareLoop>({ queryKey: ['care-loop', patientId], queryFn: async () => (await api.get(`/patients/${patientId}/care-loop`)).data });
  const open = data?.side_effects.filter((l) => l.status === 'open') ?? [];
  if (!open.length) return null;
  return (
    <Card>
      <h3 className="mb-8 text-lg font-bold text-slate-900">{t('cl_p_side_effects')}</h3>
      <div className="divide-y divide-slate-200">{open.map((l) => <SideEffectRow key={l.symptom_log_id + l.prescription_item_id} l={l} />)}</div>
    </Card>
  );
};

/** Doctor's home: whom to call first, and why. */
export const CarePulse: React.FC<{ selectedId: string | null; onSelect: (id: string) => void }> = ({ selectedId, onSelect }) => {
  const { t } = useAccessibility();
  const text = useReasonText();
  const [followUp, setFollowUp] = useState(false);
  const [note, setNote] = useState<string | null>(null);
  const { data: rows } = useQuery<PulseRow[]>({ queryKey: ['care-pulse'], queryFn: async () => (await api.get('/doctors/me/care-pulse')).data, refetchInterval: 60_000 });
  if (!rows) return <p className="text-sm text-slate-600">{t('ly_loading')}</p>;
  const current = rows.find((r) => r.patient_id === selectedId) || rows[0];
  const today = rows.filter((r) => r.band === 'today').length;
  const who = (r: PulseRow) => [r.age != null ? t('cl_p_age', { n: r.age }) : null, r.district && districtName(t, r.district)].filter(Boolean).join(', ');

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-3xl font-bold text-slate-900">{today ? t('cl_p_title', { n: today }) : t('cl_p_title_none')}</h1>
        <p className="mt-1 max-w-prose text-base text-slate-700">{t('cl_p_intro')}</p>
      </div>
      <div className="grid items-start gap-5 lg:grid-cols-5">
        <ol className="space-y-2 lg:col-span-2">
          {rows.map((r) => (
            <li key={r.patient_id}>
              <button
                type="button"
                aria-pressed={r.patient_id === current?.patient_id}
                onClick={() => { onSelect(r.patient_id); setFollowUp(false); setNote(null); }}
                className={`card-surface w-full rounded-xl border bg-white p-4 text-left transition-colors ${
                  r.patient_id === current?.patient_id ? 'border-sky-700 ring-1 ring-sky-700' : 'border-slate-200 hover:border-sky-400'
                }`}
              >
                <span className="flex items-baseline justify-between gap-2">
                  <span className="text-base font-bold text-slate-900">{r.name}</span>
                  <Badge tone={BAND_TONE[r.band]}>{t(`cl_band_${r.band}`)}</Badge>
                </span>
                <span className="block text-sm text-slate-600">{who(r)}</span>
                <span className="mt-1 block text-sm text-slate-800">{r.reasons[0] ? text(r.reasons[0]) : t('cl_p_nothing')}</span>
              </button>
            </li>
          ))}
        </ol>
        {current && (
          <div className="space-y-5 lg:col-span-3">
            <Card>
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <h2 className="text-xl font-bold text-slate-900">{current.name}</h2>
                  <p className="text-sm text-slate-600">{who(current)} · {current.medical_record_number}</p>
                </div>
                <Button onClick={() => setFollowUp(!followUp)}><CalendarPlus className="h-4 w-4" /> {t('cl_p_follow_up')}</Button>
              </div>
              <div className="mt-4">
                {current.reasons.length ? <Reasons pulse={current} /> : <p className="text-base text-slate-700">{t('cl_p_nothing')}</p>}
              </div>
              <p className="mt-3 text-xs text-slate-600">{t('cl_p_heuristic')}</p>
              {note && <div className="mt-3"><Alert tone="success">{note}</Alert></div>}
              {followUp && (
                <div className="mt-4 border-t border-slate-200 pt-4">
                  <FollowUpForm key={current.patient_id} patientId={current.patient_id} patientName={current.name} onDone={(m) => { setNote(m); setFollowUp(false); }} onCancel={() => setFollowUp(false)} />
                </div>
              )}
            </Card>
            <PatientLoop key={current.patient_id} patientId={current.patient_id} />
          </div>
        )}
      </div>
    </div>
  );
};
