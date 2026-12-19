import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { CalendarPlus, ExternalLink } from 'lucide-react';
import { useAccessibility } from '../../contexts/AccessibilityContext';
import { api } from '../../services/api';
import { Alert, Badge, Button, Card } from '../../components/ui/Primitives';
import { FollowUpForm } from '../DoctorFeatures';
import { apiError, dateLocale, districtName } from '../common';
import { OutcomeBadge } from './SayItBack';
import { FlagSource, SEVERITY_TONE } from './Remedies';
import { HeardText } from './voice';
import { CareLoop, Pulse, PulseReason, PulseRow, SideEffectLink, Understanding } from './types';

const BAND_TONE = { today: 'red', this_week: 'amber', steady: 'green' } as const;

/** Turns a reason code into one readable sentence in the doctor's language. */
export const useReasonText = () => {
  const { t, pick } = useAccessibility();
  return (r: PulseReason) => {
    const vars: Record<string, string | number> = {};
    Object.entries(r.params).forEach(([k, v]) => {
      vars[k] = k === 'topic' ? t(`cl_topic_${v}`) : v && typeof v === 'object' ? String(pick(v) ?? '') : v;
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

const UnderstandingPanel: React.FC<{ u: Understanding; patientId: string }> = ({ u, patientId }) => {
  const { t, pick, language } = useAccessibility();
  const qc = useQueryClient();
  const [error, setError] = useState<string | null>(null);
  const missed = u.last?.topics.filter((x) => x.status !== 'understood') ?? [];
  const ask = async () => {
    try {
      await api.post(`/patients/${patientId}/teach-back-request`, { prescription_item_id: u.prescription_item_id });
      qc.invalidateQueries({ queryKey: ['care-loop', patientId] });
    } catch (err) {
      setError(apiError(err, t('cl_err_generic')));
    }
  };
  return (
    <div className="py-4 first:pt-0 last:pb-0">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="font-semibold text-slate-900">
          {u.medicine} <span className="font-normal text-slate-600">{u.dosage}</span>
        </p>
        {u.state === 'requested' ? (
          <Badge tone="blue">{t('cl_u_requested')}</Badge>
        ) : (
          <Button size="sm" variant="outline" onClick={ask}>{t(u.last ? 'cl_u_ask_again' : 'cl_u_ask')}</Button>
        )}
      </div>
      {error && <p className="mt-1 text-sm text-rose-700">{error}</p>}
      {!u.last && <p className="mt-1 text-sm text-slate-600">{t('cl_u_never')}</p>}
      {u.last?.said && (
        <blockquote className="mt-2 text-lg leading-relaxed text-slate-900">
          “<HeardText heard={u.last.said} />”
        </blockquote>
      )}
      {u.last && (
        <p className="mt-1 text-sm text-slate-600">
          {t('cl_u_score', { first: u.last.first_try_percent ?? 0, date: new Date(u.last.completed_at!).toLocaleDateString(dateLocale(language)) })}
        </p>
      )}
      {missed.length > 0 && (
        <table className="mt-3 w-full text-left text-sm">
          <thead className="text-slate-600">
            <tr>
              <th className="py-1 pr-3 font-medium">{t('cl_u_col_said')}</th>
              <th className="py-1 pr-3 font-medium">{t('cl_u_col_rx')}</th>
              <th className="py-1 font-medium">{t('cl_u_col_now')}</th>
            </tr>
          </thead>
          <tbody>
            {missed.map((x) => (
              <tr key={x.topic} className="border-t border-slate-200 align-top">
                <td className="py-2 pr-3 text-slate-900">{pick(x.first_said) || '–'}</td>
                <td className="py-2 pr-3 text-slate-700">{pick(x.teach)}</td>
                <td className="py-2"><OutcomeBadge status={x.status} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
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

/** Everything that happened to one patient since the last visit. */
export const PatientLoop: React.FC<{ patientId: string }> = ({ patientId }) => {
  const { t, pick } = useAccessibility();
  const { data } = useQuery<CareLoop>({ queryKey: ['care-loop', patientId], queryFn: async () => (await api.get(`/patients/${patientId}/care-loop`)).data });
  if (!data) return <p className="text-sm text-slate-600">{t('ly_loading')}</p>;
  const open = data.side_effects.filter((l) => l.status === 'open');
  return (
    <div className="space-y-5">
      <Card>
        <h3 className="mb-4 text-lg font-bold text-slate-900">{t('cl_p_understanding')}</h3>
        <div className="divide-y divide-slate-200">
          {data.understanding.map((u) => <UnderstandingPanel key={u.prescription_item_id} u={u} patientId={patientId} />)}
        </div>
        {data.understanding.length === 0 && <p className="text-sm text-slate-600">{t('cl_sib_empty')}</p>}
      </Card>
      {open.length > 0 && (
        <Card>
          <h3 className="mb-8 text-lg font-bold text-slate-900">{t('cl_p_side_effects')}</h3>
          <div className="divide-y divide-slate-200">{open.map((l) => <SideEffectRow key={l.symptom_log_id + l.prescription_item_id} l={l} />)}</div>
        </Card>
      )}
      <Card>
        <h3 className="mb-3 text-lg font-bold text-slate-900">{t('cl_p_remedies')}</h3>
        {data.remedies.length === 0 && <p className="text-sm text-slate-600">{t('cl_p_remedies_none')}</p>}
        <ul className="space-y-3">
          {data.remedies.map((r) => (
            <li key={r.id}>
              <p className="flex flex-wrap items-center gap-2 text-base text-slate-900">
                <strong>{pick(r.known_as) || r.name}</strong>
                {r.severity && <Badge tone={SEVERITY_TONE[r.severity]}>{t(`cl_sev_${r.severity}`)}</Badge>}
                {r.how_taken && <span className="text-sm text-slate-600">{r.how_taken}</span>}
              </p>
              {r.flags.map((f, i) => (
                <div key={i}>
                  <p className="text-sm text-slate-700"><strong>{f.against}:</strong> {f.doctor_message}</p>
                  <FlagSource flag={f} />
                </div>
              ))}
            </li>
          ))}
        </ul>
      </Card>
    </div>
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
