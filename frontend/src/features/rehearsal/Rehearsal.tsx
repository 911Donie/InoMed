import React, { useEffect, useState } from 'react';
import { keepPreviousData, useQuery, useQueryClient } from '@tanstack/react-query';
import { ArrowRight, Check, ExternalLink, Minus, X } from 'lucide-react';
import { useAccessibility } from '../../contexts/AccessibilityContext';
import { api } from '../../services/api';
import { Alert, Button, Card } from '../../components/ui/Primitives';
import { apiError } from '../common';
import { Heard, Topic } from '../careloop/types';
import { HeardText, ListenButton, SpeakBox } from '../careloop/voice';
import { DayForm, DayStrip, EMPTY_DAY, Finding, FindingText, MedicineRun, RoutineView, Run, useDayText } from './day';

export interface DraftItem {
  medication_name: string;
  dosage: string;
  frequency: string;
  duration_days: number;
  food_timing: string | null;
  timing_slots: string[] | null;
}

interface Result {
  routine: RoutineView | null;
  run: Run | null;
  notes: { code: string; params: Record<string, string | number> }[];
  language: string;
  ai_allowed: boolean;
}

interface Practice {
  topics: Partial<Record<Topic, 'covered' | 'missing' | 'wrong'>>;
  hard_words: string[];
  spans: Heard['spans'];
  said: string;
  language: string;
  reply: string;
  reply_in_english: string;
  advice: string | null;
  engine: string | null;
  why: string | null;
}

export const SourceLink: React.FC<{ source: { title: string; url: string } | null }> = ({ source }) =>
  source && (
    <a href={source.url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 text-xs underline underline-offset-2">
      {source.title} <ExternalLink className="h-3 w-3" />
    </a>
  );

/** Every day of the course as one square. A cross means no dose fits that day, a dash means only some do. */
const CourseGrid: React.FC<{ m: MedicineRun }> = ({ m }) => {
  const { t } = useAccessibility();
  const { weekday, date } = useDayText();
  const lead = (new Date(`${m.days[0].date}T00:00:00`).getDay() + 6) % 7;
  return (
    <div>
      <div className="relative flex gap-2 overflow-x-auto p-0.5 pb-1">
        <div className="grid shrink-0 grid-rows-7 gap-1 text-xs leading-5 text-slate-600" aria-hidden>
          {[0, 1, 2, 3, 4, 5, 6].map((i) => <span key={i} className="h-5">{weekday(i)}</span>)}
        </div>
        <ul className="grid grid-flow-col grid-rows-7 gap-1" aria-label={t('rh_grid_label', { medicine: m.medicine })}>
          {Array.from({ length: lead }, (_, i) => <li key={`x${i}`} aria-hidden className="h-5 w-5" />)}
          {m.days.map((d) => {
            const state = d.fit === d.doses ? 'fits' : d.fit === 0 ? 'none' : 'some';
            const tone = { fits: 'bg-teal-300 text-teal-900', some: 'bg-amber-300 text-amber-950', none: 'bg-rose-600 text-white' }[state];
            const text = `${date(d.date)}: ${t(`rh_day_${state}`)}${d.fast ? `, ${t('rh_day_fast')}` : ''}`;
            return (
              <li key={d.date} title={text} className={`flex h-5 w-5 items-center justify-center rounded ${tone} ${d.fast ? 'ring-2 ring-slate-900' : ''}`}>
                <span className="sr-only">{text}</span>
                {state === 'none' && <X className="h-3.5 w-3.5" aria-hidden />}
                {state === 'some' && <Minus className="h-3.5 w-3.5" aria-hidden />}
              </li>
            );
          })}
        </ul>
      </div>
      <p className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-600" aria-hidden>
        <span className="inline-flex items-center gap-1.5"><span className="h-3 w-3 rounded-sm bg-teal-300" /> {t('rh_day_fits')}</span>
        {m.slots.length > 1 && <span className="inline-flex items-center gap-1.5"><span className="h-3 w-3 rounded-sm bg-amber-300" /> {t('rh_day_some')}</span>}
        <span className="inline-flex items-center gap-1.5"><span className="h-3 w-3 rounded-sm bg-rose-600" /> {t('rh_day_none')}</span>
        {m.days.some((d) => d.fast) && <span className="inline-flex items-center gap-1.5"><span className="h-3 w-3 rounded-sm ring-2 ring-slate-900" /> {t('rh_day_fast')}</span>}
      </p>
      {m.days.some((d) => d.fast === 'ramadan') && <p className="mt-1 text-xs text-slate-600">{t('rh_moon')}</p>}
    </div>
  );
};

export const Findings: React.FC<{ list: Finding[] }> = ({ list }) => (
  <ul className="space-y-2">
    {list.map((f, i) => (
      <li key={i} className={`rounded-lg p-3 text-sm text-slate-900 ${f.serious ? 'bg-rose-100' : 'bg-amber-100'}`}>
        <p><FindingText f={f} /></p>
        <SourceLink source={f.source} />
      </li>
    ))}
  </ul>
);

const TOPIC_TONE = { covered: 'bg-teal-100 text-teal-900', missing: 'bg-amber-100 text-amber-950', wrong: 'bg-rose-600 text-white' };

/** The doctor explains the draft out loud; a simulated patient answers the way this patient might. */
const Practise: React.FC<{ patientId: string; firstName: string; item: DraftItem }> = ({ patientId, firstName, item }) => {
  const { t } = useAccessibility();
  const [got, setGot] = useState<Practice | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const say = async (said: string) => {
    setBusy(true);
    setError(null);
    try {
      setGot((await api.post<Practice>(`/patients/${patientId}/rehearsal/practise`, { item, said })).data);
    } catch (err) {
      setError(apiError(err, t('cl_err_generic')));
    } finally {
      setBusy(false);
    }
  };

  const left = got ? Object.values(got.topics).filter((x) => x !== 'covered').length : 0;
  return (
    <div className="space-y-4">
      <SpeakBox id="practise" label={t('rh_pr_label', { name: firstName })} placeholder={t('rh_pr_ph')} submitLabel={busy ? t('rh_pr_busy') : t('rh_pr_submit')} busy={busy} onSubmit={say} />
      {error && <Alert tone="danger">{error}</Alert>}
      {got && (
        <div className="space-y-4" aria-live="polite">
          <p className="text-base text-slate-900"><HeardText heard={{ text: got.said, spans: got.spans }} /></p>
          <ul className="flex flex-wrap gap-2">
            {(Object.entries(got.topics) as [Topic, keyof typeof TOPIC_TONE][]).map(([topic, state]) => (
              <li key={topic} className={`inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1 text-sm ${TOPIC_TONE[state]}`}>
                {state === 'covered' ? <Check className="h-3.5 w-3.5" /> : state === 'wrong' ? <X className="h-3.5 w-3.5" /> : <Minus className="h-3.5 w-3.5" />}
                {t(`cl_topic_${topic}`)}: {t(`rh_pr_${state}`)}
              </li>
            ))}
          </ul>
          {got.hard_words.length > 0 && <p className="text-sm text-slate-900">{t('rh_pr_hard', { words: got.hard_words.join(', ') })}</p>}
          <figure className="rounded-2xl rounded-bl-none bg-sky-100 p-4">
            <figcaption className="text-xs text-sky-900">{got.engine ? t('rh_pr_simulated_ai', { engine: got.engine }) : t('rh_pr_simulated')}</figcaption>
            <blockquote lang={got.language} className="mt-1 text-lg text-slate-900">{got.reply}</blockquote>
            {got.language !== 'en' && <p lang="en" className="mt-1 text-sm text-slate-700">{got.reply_in_english}</p>}
            <div className="mt-3"><ListenButton text={{ en: got.reply, ta: got.reply, hi: got.reply }} speakAs={got.language} /></div>
          </figure>
          {got.advice && <p className="text-sm text-slate-900"><strong>{t('rh_pr_advice')}</strong> {got.advice}</p>}
          {left === 0 && got.hard_words.length === 0 && <p className="text-sm font-semibold text-teal-800">{t('rh_pr_all')}</p>}
        </div>
      )}
    </div>
  );
};

/** Plays the draft through the patient's own days, before it is signed. */
export const Rehearsal: React.FC<{ patientId: string; patientName: string; item: DraftItem; onSlots: (slots: string[]) => void }> = ({ patientId, patientName, item, onSlots }) => {
  const { t } = useAccessibility();
  const { date } = useDayText();
  const qc = useQueryClient();
  const firstName = patientName.replace(/^DEMO /, '').split(' ')[0];
  const ready = item.medication_name.trim().length > 2 && item.frequency.trim().length > 0 && item.duration_days >= 1 && item.duration_days <= 365;
  const draft = { ...item, medication_name: item.medication_name.trim(), dosage: item.dosage.trim() || '-' };
  const key = ready ? JSON.stringify(draft) : '';
  const [settled, setSettled] = useState('');
  const [was, setWas] = useState<{ key: string; fit: number } | null>(null);
  const [filling, setFilling] = useState(false);
  const [asked, setAsked] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const id = setTimeout(() => setSettled(key), 400);
    return () => clearTimeout(id);
  }, [key]);
  useEffect(() => {
    setWas(null);
    setFilling(false);
    setAsked(false);
  }, [patientId]);

  const { data } = useQuery<Result>({
    queryKey: ['rehearsal', patientId, settled],
    enabled: settled !== '',
    placeholderData: (old, q) => (q?.queryKey[1] === patientId ? keepPreviousData(old) : undefined),
    queryFn: async () => (await api.post(`/patients/${patientId}/rehearsal`, { items: [JSON.parse(settled)] })).data,
  });

  const act = async (work: () => Promise<unknown>) => {
    setError(null);
    try {
      await work();
    } catch (err) {
      setError(apiError(err, t('cl_err_generic')));
    }
  };

  const title = <h2 className="text-lg font-bold text-slate-900">{t('rh_title', { name: firstName })}</h2>;
  if (!ready || !data) {
    return (
      <Card>
        {title}
        <p className="mt-1 max-w-prose text-sm text-slate-600">{t('rh_waiting')}</p>
      </Card>
    );
  }

  if (!data.routine || !data.run || filling) {
    return (
      <Card className="space-y-4">
        {title}
        {!filling && <p className="max-w-prose text-sm text-slate-700">{t('rh_unknown_day', { name: firstName })}</p>}
        {error && <Alert tone="danger">{error}</Alert>}
        {filling ? (
          <DayForm
            start={data.routine?.day || EMPTY_DAY}
            submitLabel={t('rh_save_day')}
            onSave={(day) =>
              act(async () => {
                await api.put(`/patients/${patientId}/routine`, day);
                setFilling(false);
                qc.invalidateQueries({ queryKey: ['rehearsal'] });
              })
            }
          />
        ) : (
          <div className="flex flex-wrap items-center gap-3">
            <Button type="button" onClick={() => setFilling(true)}>{t('rh_fill_together')}</Button>
            {asked ? (
              <p role="status" className="text-sm text-teal-800">{t('rh_asked')}</p>
            ) : (
              <Button type="button" variant="outline" onClick={() => act(async () => { await api.post(`/patients/${patientId}/routine-request`); setAsked(true); })}>
                {t('rh_ask_patient', { name: firstName })}
              </Button>
            )}
          </div>
        )}
      </Card>
    );
  }

  const m = data.run.medicines[0];
  const perfect = m.fit === m.doses;
  const base = `${patientId}|${m.medicine}|${item.duration_days}`;
  return (
    <Card className="space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div aria-live="polite">
          {title}
          {m.as_needed ? (
            <p className="mt-1 text-sm text-slate-700">{t('rh_as_needed')}</p>
          ) : (
            <p className="mt-1 flex flex-wrap items-baseline gap-x-2 text-slate-900">
              <span className={`text-4xl font-bold tabular-nums ${perfect ? 'text-teal-700' : 'text-rose-700'}`}>{m.fit}</span>
              <span className="text-base">{t('rh_of_fit', { total: m.doses })}</span>
              {was?.key === base && was.fit < m.fit && <span className="text-sm text-slate-600">{t('rh_was', { n: was.fit })}</span>}
            </p>
          )}
        </div>
        <Button type="button" size="sm" variant="ghost" onClick={() => setFilling(true)}>{t('rh_edit_day')}</Button>
      </div>

      <DayStrip day={data.run.routine} doses={data.run.typical_day} problemSlots={m.findings.map((f) => f.params.slot)} />

      {!m.as_needed && (
        <>
          <Findings list={m.findings} />
          {m.suggestion ? (
            <div className="rounded-lg bg-teal-100 p-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <p className="text-base font-semibold text-teal-950">
                  {t('rh_suggest', { slots: m.suggestion.timing_slots.map((s) => t(`slot_${s}`).toLowerCase()).join(', '), fit: m.suggestion.fit, total: m.suggestion.doses })}
                </p>
                <Button type="button" variant="secondary" onClick={() => { setWas({ key: base, fit: m.fit }); onSlots(m.suggestion!.timing_slots); }}>
                  {t('rh_apply')} <ArrowRight className="h-4 w-4" />
                </Button>
              </div>
              <p className="mt-1 text-sm text-teal-950">{t('rh_suggest_note')}</p>
              <SourceLink source={m.suggestion.source} />
            </div>
          ) : (
            !perfect && <p className="text-sm text-slate-700">{t(m.time_flexible ? 'rh_no_better' : 'rh_not_flexible', { medicine: m.medicine })}</p>
          )}
          {m.days.length > 0 && <CourseGrid m={m} />}
        </>
      )}

      {data.notes.length > 0 && (
        <div>
          <h3 className="text-sm font-semibold text-slate-900">{t('rh_notes', { name: firstName })}</h3>
          <ul className="mt-1 list-disc space-y-1 pl-5 text-sm text-slate-800">
            {data.notes.map((n, i) => (
              <li key={i}>
                {t(`rh_n_${n.code}`, {
                  ...n.params,
                  slot: n.params.slot ? t(`slot_${n.params.slot}`).toLowerCase() : '',
                  topic: n.params.topic ? t(`cl_topic_${n.params.topic}`).toLowerCase() : '',
                  ends: n.params.ends ? date(String(n.params.ends)) : '',
                  visit: n.params.visit ? date(String(n.params.visit)) : '',
                })}
              </li>
            ))}
          </ul>
        </div>
      )}

      <details className="border-t border-slate-200 pt-4">
        <summary className="cursor-pointer text-base font-semibold text-sky-800">{t('rh_pr_title')}</summary>
        <div className="mt-3"><Practise key={`${patientId}${m.medicine}`} patientId={patientId} firstName={firstName} item={draft} /></div>
      </details>
      <p className="text-xs text-slate-600">{t('rh_disclaimer')}</p>
    </Card>
  );
};

interface Side { doses: number; missed: number }
interface Review {
  days: number;
  total: { fit: Side; no_fit: Side };
  patients: { patient_id: string; name: string; fit: Side; no_fit: Side }[];
  includes_demo_data: boolean;
}
const percent = (s: Side) => (s.doses ? Math.round((100 * s.missed) / s.doses) : 0);

/** Was the rehearsal right? Its judgement on past doses, next to what patients ticked off. */
export const RehearsalReview: React.FC = () => {
  const { t } = useAccessibility();
  const { data } = useQuery<Review>({ queryKey: ['rehearsal-review'], queryFn: async () => (await api.get('/doctors/me/rehearsal-review')).data });
  if (!data) return <p className="text-sm text-slate-600">{t('ly_loading')}</p>;
  const rows = [
    { key: 'no_fit', side: data.total.no_fit, bar: 'bg-rose-600' },
    { key: 'fit', side: data.total.fit, bar: 'bg-teal-600' },
  ] as const;
  return (
    <div className="max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">{t('rh_rv_title')}</h1>
        <p className="mt-1 max-w-prose text-base text-slate-700">{t('rh_rv_intro', { days: data.days })}</p>
      </div>
      {data.includes_demo_data && <Alert tone="warning">{t('rh_rv_demo')}</Alert>}
      {data.patients.length === 0 ? (
        <p className="text-sm text-slate-700">{t('rh_rv_empty')}</p>
      ) : (
        <>
          <Card className="space-y-5">
            {rows.map(({ key, side, bar }) => (
              <div key={key}>
                <p className="text-sm text-slate-900">
                  {t(`rh_rv_${key}`)}: <strong className="tabular-nums">{t('rh_rv_missed', { p: percent(side), missed: side.missed, doses: side.doses })}</strong>
                </p>
                <div className="mt-1.5 h-4 rounded bg-slate-100"><div className={`h-4 rounded ${bar}`} style={{ width: `${percent(side)}%` }} /></div>
              </div>
            ))}
          </Card>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-300 text-slate-700">
                <tr>
                  <th scope="col" className="py-2 pr-4">{t('cl_grp_patients')}</th>
                  <th scope="col" className="py-2 pr-4">{t('rh_rv_no_fit')}</th>
                  <th scope="col" className="py-2">{t('rh_rv_fit')}</th>
                </tr>
              </thead>
              <tbody>
                {data.patients.map((p) => (
                  <tr key={p.patient_id} className="border-b border-slate-200">
                    <th scope="row" className="py-2 pr-4 font-semibold text-slate-900">{p.name}</th>
                    {[p.no_fit, p.fit].map((s, i) => (
                      <td key={i} className="py-2 pr-4 tabular-nums">{s.doses ? t('rh_rv_cell', { missed: s.missed, doses: s.doses }) : '–'}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
};
