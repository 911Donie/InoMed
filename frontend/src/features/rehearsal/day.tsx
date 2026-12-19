import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Coffee, Pill, Plus, Utensils, X } from 'lucide-react';
import { useAccessibility } from '../../contexts/AccessibilityContext';
import { api } from '../../services/api';
import { Button } from '../../components/ui/Primitives';
import { dateLocale } from '../common';

export interface Day {
  wake: string;
  sleep: string;
  breakfast: string | null;
  lunch: string | null;
  dinner: string | null;
  away_from: string | null;
  away_to: string | null;
  away_days: number[];
  can_take_away: boolean;
  tea: string[];
  fasts_ramadan: boolean;
  fast_days: number[];
}

export interface RoutineView {
  day: Day;
  recorded_by: 'patient' | 'doctor';
  updated_at: string;
}

export interface Finding {
  code: string;
  params: Record<string, string>;
  doses: number;
  first_date: string;
  serious: boolean;
  source: { title: string; url: string } | null;
}

export interface MedicineRun {
  medicine: string;
  slots: string[];
  as_needed: boolean;
  fit: number;
  doses: number;
  days: { date: string; fit: number; doses: number; codes: string[]; fast: string | null }[];
  findings: Finding[];
  suggestion: { timing_slots: string[]; fit: number; doses: number; source: { title: string; url: string } | null } | null;
  time_flexible: boolean;
}

export interface Run {
  routine: Day;
  start: string;
  medicines: MedicineRun[];
  typical_day: { medicine: string; slot: string; time: string | null; draft: boolean }[];
}

export interface AIStatus {
  engine: string | null;
  features: { rehearsal: boolean; listening: boolean; photo: boolean; assistant: boolean };
  my_choice: boolean | null;
}

export const useAIStatus = () => useQuery<AIStatus>({ queryKey: ['ai-status'], queryFn: async () => (await api.get('/ai/status')).data });

export const EMPTY_DAY: Day = {
  wake: '06:00', sleep: '22:00', breakfast: '08:00', lunch: '13:00', dinner: '20:00', away_from: null, away_to: null, away_days: [],
  can_take_away: true, tea: [], fasts_ramadan: false, fast_days: [],
};

const toMinutes = (hhmm: string) => Number(hhmm.slice(0, 2)) * 60 + Number(hhmm.slice(3));

export const useDayText = () => {
  const { language } = useAccessibility();
  const locale = dateLocale(language);
  return {
    clock: (hhmm: string) => new Date(2026, 0, 1, Number(hhmm.slice(0, 2)), Number(hhmm.slice(3))).toLocaleTimeString(locale, { hour: 'numeric', minute: '2-digit' }),
    // 5 January 2026 was a Monday
    weekday: (i: number, style: 'short' | 'narrow' | 'long' = 'short') => new Date(2026, 0, 5 + i).toLocaleDateString(locale, { weekday: style }),
    date: (iso: string) => new Date(`${iso}T00:00:00`).toLocaleDateString(locale, { day: 'numeric', month: 'short' }),
  };
};

/** One sentence for one finding, in the reader's language. */
export const FindingText: React.FC<{ f: Finding }> = ({ f }) => {
  const { t } = useAccessibility();
  const { clock, date } = useDayText();
  const p = f.params;
  return (
    <>
      {t(`rh_f_${f.code}`, {
        n: f.doses,
        slot: p.slot ? t(`slot_${p.slot}`).toLowerCase() : '',
        meal: p.meal ? t(`rh_${p.meal}`).toLowerCase() : '',
        time: p.time ? clock(p.time) : '',
        tea: p.tea ? clock(p.tea) : '',
        fast: p.fast ? t(`rh_fast_${p.fast}`) : '',
        other: p.other || '',
        date: date(f.first_date),
      })}
    </>
  );
};

const bands = (from: string, to: string): [number, number][] => {
  const a = toMinutes(from);
  const b = toMinutes(to);
  return a < b ? [[a, b]] : [[a, 1440], [0, b]];
};
const at = (m: number) => `${(m / 1440) * 100}%`;

/** Twenty-four hours of this person's day, with the doses placed where the instruction puts them. */
export const DayStrip: React.FC<{ day: Day; doses: Run['typical_day']; problemSlots?: string[] }> = ({ day, doses, problemSlots = [] }) => {
  const { t } = useAccessibility();
  const { clock } = useDayText();
  const meals = (['breakfast', 'lunch', 'dinner'] as const).filter((m) => day[m]);
  const placed = new Map<string, typeof doses>();
  doses.forEach((d) => d.time && placed.set(d.time, [...(placed.get(d.time) || []), d]));
  const clashes = (d: (typeof doses)[number]) => d.draft && (d.time === null || problemSlots.includes(d.slot));

  return (
    <div>
      <div className="relative h-[7.25rem] overflow-hidden rounded-lg bg-slate-50" aria-hidden>
        {[360, 720, 1080].map((m) => <span key={m} className="absolute inset-y-0 w-px bg-slate-200" style={{ left: at(m) }} />)}
        {bands(day.sleep, day.wake).map(([a, b]) => (
          <span key={`s${a}`} className="absolute top-0 flex h-9 items-center justify-center overflow-hidden bg-slate-700 text-xs text-white" style={{ left: at(a), width: at(b - a) }}>
            {b - a > 180 && t('rh_asleep')}
          </span>
        ))}
        {day.away_from && day.away_to && bands(day.away_from, day.away_to).map(([a, b]) => (
          <span key={`a${a}`} className="absolute top-0 flex h-9 items-center justify-center overflow-hidden bg-sky-200 text-xs text-sky-950" style={{ left: at(a), width: at(b - a) }}>
            {b - a > 180 && t('rh_away')}
          </span>
        ))}
        {meals.map((m) => (
          <Utensils key={m} className="absolute top-11 h-4 w-4 -translate-x-1/2 text-slate-700" style={{ left: at(toMinutes(day[m]!)) }} />
        ))}
        {day.tea.map((x) => (
          <Coffee key={x} className="absolute top-[3.85rem] h-3.5 w-3.5 -translate-x-1/2 text-amber-700" style={{ left: at(toMinutes(x)) }} />
        ))}
        {[...placed].map(([time, list]) => {
          const draft = list.some((d) => d.draft);
          const bad = list.some(clashes);
          return (
            <span
              key={time}
              className={`absolute bottom-1.5 flex -translate-x-1/2 items-center justify-center rounded-full text-white transition-[left] duration-500 ${draft ? 'h-8 w-8' : 'h-6 w-6'} ${bad ? 'bg-rose-600' : draft ? 'bg-teal-600' : 'bg-slate-500'}`}
              style={{ left: `clamp(1rem, ${at(toMinutes(time))}, calc(100% - 1rem))` }}
            >
              {bad ? <X className="h-4 w-4" /> : <Pill className="h-3.5 w-3.5" />}
            </span>
          );
        })}
      </div>
      <div className="mt-1 flex justify-between text-xs tabular-nums text-slate-600" aria-hidden>
        {['00:00', '06:00', '12:00', '18:00', '23:59'].map((x) => <span key={x}>{x === '23:59' ? clock('00:00') : clock(x)}</span>)}
      </div>
      <p className="sr-only">
        {t('rh_strip_sr', { wake: clock(day.wake), sleep: clock(day.sleep), meals: meals.map((m) => `${t(`rh_${m}`)} ${clock(day[m]!)}`).join(', ') })}
      </p>
      <ul className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-sm">
        {doses.map((d, i) => (
          <li key={i} className={clashes(d) ? 'font-semibold text-rose-700' : d.draft ? 'font-semibold text-teal-800' : 'text-slate-600'}>
            {d.time ? clock(d.time) : t('rh_no_time')} {d.medicine}
          </li>
        ))}
      </ul>
    </div>
  );
};

const Chips: React.FC<{ label: string; value: number[]; onChange: (v: number[]) => void }> = ({ label, value, onChange }) => {
  const { weekday } = useDayText();
  return (
    <div role="group" aria-label={label} className="flex flex-wrap gap-1.5">
      {[0, 1, 2, 3, 4, 5, 6].map((i) => {
        const on = value.includes(i);
        return (
          <button
            key={i}
            type="button"
            aria-pressed={on}
            onClick={() => onChange(on ? value.filter((x) => x !== i) : [...value, i].sort())}
            className={`min-h-9 rounded-lg border px-2.5 text-sm ${on ? 'border-sky-700 bg-sky-700 text-white' : 'border-slate-300 bg-white text-slate-700 hover:border-sky-500'}`}
          >
            {weekday(i)}
          </button>
        );
      })}
    </div>
  );
};

const Time: React.FC<{ label: string; value: string; onChange: (v: string) => void; hideLabel?: boolean }> = ({ label, value, onChange, hideLabel }) => (
  <label className="block text-sm font-semibold text-slate-800">
    <span className={hideLabel ? 'sr-only' : undefined}>{label}</span>
    <input
      type="time"
      required
      value={value}
      onChange={(e) => onChange(e.target.value)}
      className="mt-1 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-base font-normal text-slate-900 focus:border-sky-600 focus:outline-none"
    />
  </label>
);

const Tick: React.FC<{ label: string; checked: boolean; onChange: (v: boolean) => void }> = ({ label, checked, onChange }) => (
  <label className="flex items-center gap-2 text-sm text-slate-800">
    <input type="checkbox" className="h-4 w-4 accent-sky-700" checked={checked} onChange={(e) => onChange(e.target.checked)} />
    {label}
  </label>
);

const USUAL = { breakfast: '08:00', lunch: '13:00', dinner: '20:00' };

export const DayForm: React.FC<{ start: Day; busy?: boolean; submitLabel: string; onSave: (d: Day) => void }> = ({ start, busy, submitLabel, onSave }) => {
  const { t } = useAccessibility();
  const [d, setD] = useState<Day>(start);
  const set = (part: Partial<Day>) => setD((old) => ({ ...old, ...part }));
  return (
    <form
      className="space-y-6"
      onSubmit={(e) => {
        e.preventDefault();
        onSave(d);
      }}
    >
      <div className="grid max-w-md grid-cols-2 gap-3">
        <Time label={t('rh_wake')} value={d.wake} onChange={(v) => set({ wake: v })} />
        <Time label={t('rh_sleep')} value={d.sleep} onChange={(v) => set({ sleep: v })} />
      </div>

      <fieldset>
        <legend className="text-sm font-semibold text-slate-800">{t('rh_meals')}</legend>
        <div className="mt-2 grid gap-4 sm:grid-cols-3">
          {(['breakfast', 'lunch', 'dinner'] as const).map((m) => (
            <div key={m} className="space-y-2">
              {d[m] !== null ? <Time label={t(`rh_${m}`)} value={d[m]!} onChange={(v) => set({ [m]: v })} /> : <p className="text-sm font-semibold text-slate-800">{t(`rh_${m}`)}</p>}
              <Tick label={t('rh_skip')} checked={d[m] === null} onChange={(v) => set({ [m]: v ? null : USUAL[m] })} />
            </div>
          ))}
        </div>
      </fieldset>

      <fieldset className="space-y-3">
        <legend className="sr-only">{t('rh_away')}</legend>
        <Tick
          label={t('rh_goes_out')}
          checked={d.away_from !== null}
          onChange={(v) => set(v ? { away_from: '09:00', away_to: '18:00', away_days: [0, 1, 2, 3, 4, 5] } : { away_from: null, away_to: null, away_days: [], can_take_away: true })}
        />
        {d.away_from !== null && d.away_to !== null && (
          <div className="space-y-3">
            <div className="grid max-w-md grid-cols-2 gap-3">
              <Time label={t('rh_leave')} value={d.away_from} onChange={(v) => set({ away_from: v })} />
              <Time label={t('rh_return')} value={d.away_to} onChange={(v) => set({ away_to: v })} />
            </div>
            <Chips label={t('rh_goes_out')} value={d.away_days} onChange={(v) => set({ away_days: v })} />
            <Tick label={t('rh_cannot_take')} checked={!d.can_take_away} onChange={(v) => set({ can_take_away: !v })} />
          </div>
        )}
      </fieldset>

      <fieldset>
        <legend className="text-sm font-semibold text-slate-800">{t('rh_tea')}</legend>
        <div className="mt-2 flex flex-wrap items-end gap-2">
          {d.tea.map((x, i) => (
            <div key={i} className="flex items-center gap-1">
              <div className="w-36"><Time hideLabel label={t('rh_tea_n', { n: i + 1 })} value={x} onChange={(v) => set({ tea: d.tea.map((o, j) => (j === i ? v : o)) })} /></div>
              <button type="button" aria-label={t('rh_tea_remove', { n: i + 1 })} onClick={() => set({ tea: d.tea.filter((_, j) => j !== i) })} className="rounded-lg p-2 text-slate-600 hover:bg-slate-100">
                <X className="h-4 w-4" />
              </button>
            </div>
          ))}
          {d.tea.length < 6 && (
            <Button type="button" variant="outline" onClick={() => set({ tea: [...d.tea, '16:00'] })}>
              <Plus className="h-4 w-4" /> {t('rh_tea_add')}
            </Button>
          )}
        </div>
      </fieldset>

      <fieldset className="space-y-3">
        <legend className="text-sm font-semibold text-slate-800">{t('rh_fasting')}</legend>
        <Tick label={t('rh_fast_ramadan_tick')} checked={d.fasts_ramadan} onChange={(v) => set({ fasts_ramadan: v })} />
        <div>
          <p className="mb-1.5 text-sm text-slate-700">{t('rh_fast_weekly_tick')}</p>
          <Chips label={t('rh_fast_weekly_tick')} value={d.fast_days} onChange={(v) => set({ fast_days: v })} />
        </div>
      </fieldset>

      <Button type="submit" disabled={busy}>{submitLabel}</Button>
    </form>
  );
};
