import React, { useEffect, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Check, Info, Moon, Sun, Sunrise, Sunset } from 'lucide-react';
import { useAccessibility } from '../contexts/AccessibilityContext';
import { api } from '../services/api';
import { DoseSlot, MedicationSchedule } from '../types/api';
import { Alert, Badge, Card } from '../components/ui/Primitives';
import { apiError, dateLocale, drName } from './common';
import { ConsumptionReport } from './ConsumptionReport';
import { currentSlot, dosePattern, doseKey, localISODate, msUntilMidnight, SLOTS } from './rxUtils';

const SLOT_ICON: Record<DoseSlot['slot'], React.ReactNode> = {
  morning: <Sunrise className="h-4 w-4" />,
  afternoon: <Sun className="h-4 w-4" />,
  evening: <Sunset className="h-4 w-4" />,
  night: <Moon className="h-4 w-4" />,
};

/**
 * Today's date in the patient's time zone. A hidden timer fires just after local midnight, so the
 * page moves to the new day and every tick box starts empty again; the previous day's ticks stay
 * stored for the consumption report. Also re-checks when the tab wakes up (laptop lid, phone lock).
 */
const useLocalToday = (): string => {
  const [today, setToday] = useState(localISODate());
  useEffect(() => {
    let timer: number;
    const arm = () => {
      timer = window.setTimeout(() => {
        setToday(localISODate());
        arm();
      }, msUntilMidnight());
    };
    arm();
    const onWake = () => {
      if (document.visibilityState === 'visible') setToday(localISODate());
    };
    document.addEventListener('visibilitychange', onWake);
    window.addEventListener('focus', onWake);
    return () => {
      window.clearTimeout(timer);
      document.removeEventListener('visibilitychange', onWake);
      window.removeEventListener('focus', onWake);
    };
  }, []);
  return today;
};

export const MyMedicines: React.FC<{ patientId: string }> = ({ patientId }) => {
  const { t, language } = useAccessibility();
  const qc = useQueryClient();
  const today = useLocalToday();
  const [error, setError] = useState<string | null>(null);
  const [expanded, setExpanded] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  const { data: schedule, isLoading } = useQuery<MedicationSchedule>({
    queryKey: ['med-schedule', today],
    queryFn: async () => (await api.get('/medications/schedule', { params: { on: today, tz_offset_minutes: new Date().getTimezoneOffset() } })).data,
  });

  const toggle = async (itemId: string, slot: DoseSlot['slot'], checked: boolean) => {
    setError(null);
    const k = `${itemId}|${slot}`;
    setBusy(k);
    // Optimistic tick so the box responds instantly
    qc.setQueryData<MedicationSchedule>(['med-schedule', today], (old) =>
      old
        ? {
            ...old,
            doses_taken: old.doses_taken + (checked ? 1 : -1),
            items: old.items.map((i) =>
              i.prescription_item_id !== itemId
                ? i
                : { ...i, slots: i.slots.map((s) => (s.slot === slot ? { ...s, status: checked ? 'taken' : 'pending' } : s)) }
            ),
          }
        : old
    );
    try {
      await api.post('/medications/doses', { prescription_item_id: itemId, slot, status: checked ? 'taken' : 'pending', dose_date: today, tz_offset_minutes: new Date().getTimezoneOffset() });
    } catch (err) {
      setError(apiError(err, t('ft_doseRecordFailed')));
    } finally {
      setBusy(null);
      qc.invalidateQueries({ queryKey: ['med-schedule'] });
      qc.invalidateQueries({ queryKey: ['consumption-report', patientId] });
      qc.invalidateQueries({ queryKey: ['adherence', patientId] });
    }
  };

  const total = schedule?.doses_total ?? 0;
  const taken = schedule?.doses_taken ?? 0;
  const pct = total ? Math.round((100 * taken) / total) : 0;
  const nowSlot = currentSlot();
  const nowIdx = SLOTS.indexOf(nowSlot);

  return (
    <div className="space-y-5">
      <Card>
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h1 className="text-lg font-semibold text-slate-900">{t('md_title')}</h1>
            <p className="text-xs text-slate-500">
              {new Date(today + 'T00:00:00').toLocaleDateString(dateLocale(language), { weekday: 'long', day: 'numeric', month: 'long' })}
              {' • '}
              {t('md_sub')}
            </p>
          </div>
          <p className="text-sm font-medium tabular-nums text-slate-700">{t('md_ticked', { n: taken, total })}</p>
        </div>
        <div className="mt-3 h-2 w-full overflow-hidden rounded-full bg-slate-100" role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100}>
          <div className="h-full rounded-full bg-emerald-600 transition-all" style={{ width: `${pct}%` }} />
        </div>
        {total > 0 && taken === total && <p className="mt-2 text-sm font-medium text-emerald-700">{t('md_all_done')}</p>}
      </Card>

      {error && <Alert tone="danger">{error}</Alert>}
      {isLoading && <p className="text-sm text-slate-500">{t('ft_loading')}</p>}
      {schedule && schedule.items.length === 0 && <Alert tone="info">{t('noActiveMeds')}</Alert>}

      <div className="grid gap-4 lg:grid-cols-2">
        {schedule?.items.map((m) => (
          <Card key={m.prescription_item_id}>
            <div className="flex items-start justify-between gap-3">
              <div className="min-w-0">
                <p className="text-base font-semibold text-slate-900">
                  <span className="underline decoration-sky-600 decoration-2 underline-offset-4">{m.medication_name}</span>{' '}
                  <span className="font-medium text-slate-600">{m.dosage}</span>
                </p>
                <p className="mt-1 text-xs text-slate-500">
                  <span className="font-mono font-semibold text-slate-700">{dosePattern(m.slots.map((s) => s.slot))}</span>
                  {m.prescribed_by && ` • ${drName(m.prescribed_by)}`}
                </p>
                <div className="mt-1.5 flex flex-wrap gap-1.5">
                  {m.food_timing && m.food_timing !== 'any' && <Badge tone="blue">{t(`food_${m.food_timing}`)}</Badge>}
                  <Badge tone={m.days_left <= 2 ? 'amber' : 'neutral'}>
                    {m.days_left <= 1 ? t('lastDay') : `${m.days_left} ${t('daysLeft')}`}
                  </Badge>
                </div>
              </div>
              <button
                type="button"
                aria-expanded={expanded === m.prescription_item_id}
                aria-label={t('ft_medicineDetails')}
                onClick={() => setExpanded(expanded === m.prescription_item_id ? null : m.prescription_item_id)}
                className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100"
              >
                <Info className="h-4 w-4" />
              </button>
            </div>

            {m.purpose && (
              <p className="mt-2 text-sm text-slate-700">
                <span className="font-semibold">{t('purpose')}:</span> {m.purpose}
              </p>
            )}

            {expanded === m.prescription_item_id && (
              <dl className="mt-2 space-y-1.5 rounded-lg bg-slate-50 p-3 text-xs text-slate-700">
                {m.side_effects && (
                  <div>
                    <dt className="font-semibold text-slate-900">{t('sideEffects')}</dt>
                    <dd>{m.side_effects}</dd>
                  </div>
                )}
                {m.precautions && (
                  <div>
                    <dt className="font-semibold text-slate-900">{t('precautions')}</dt>
                    <dd>{m.precautions}</dd>
                  </div>
                )}
                {m.special_instructions && (
                  <div>
                    <dt className="font-semibold text-slate-900">{t('ft_instructions')}</dt>
                    <dd>{m.special_instructions}</dd>
                  </div>
                )}
                <div className="text-slate-500">
                  {m.start_date} → {m.end_date} • {m.route}
                </div>
                {!m.side_effects && !m.precautions && !m.special_instructions && <p>{t('ft_noExtraDetails')}</p>}
              </dl>
            )}

            <ul className="mt-3 grid gap-2 sm:grid-cols-2">
              {m.slots.map((s) => {
                const checked = s.status === 'taken';
                const k = `${m.prescription_item_id}|${s.slot}`;
                const idx = SLOTS.indexOf(s.slot);
                const hint = checked ? null : idx === nowIdx ? t('md_due_now') : idx < nowIdx ? t('md_earlier') : null;
                return (
                  <li key={s.slot}>
                    <label
                      className={`flex cursor-pointer items-center gap-3 rounded-lg border px-3 py-2.5 text-sm transition-colors ${
                        checked
                          ? 'border-emerald-300 bg-emerald-50'
                          : idx === nowIdx
                            ? 'border-sky-300 bg-sky-50/60 hover:bg-sky-50'
                            : 'border-slate-200 hover:bg-slate-50'
                      }`}
                    >
                      <input
                        type="checkbox"
                        className="peer sr-only"
                        checked={checked}
                        disabled={busy === k}
                        onChange={(e) => toggle(m.prescription_item_id, s.slot, e.target.checked)}
                      />
                      <span
                        aria-hidden="true"
                        className={`flex h-5 w-5 shrink-0 items-center justify-center rounded border-2 peer-focus-visible:ring-2 peer-focus-visible:ring-sky-400 ${
                          checked ? 'border-emerald-600 bg-emerald-600 text-white' : 'border-slate-400 bg-white'
                        }`}
                      >
                        {checked && <Check className="h-3.5 w-3.5" strokeWidth={3} />}
                      </span>
                      <span className="inline-flex items-center gap-1.5 font-medium text-slate-800">
                        <span className="text-slate-500">{SLOT_ICON[s.slot]}</span>
                        {t(doseKey(s.slot))}
                      </span>
                      <span className="ml-auto text-[11px] font-medium">
                        {checked ? (
                          <span className="text-emerald-700">{t('md_taken_at')}</span>
                        ) : hint ? (
                          <span className={idx === nowIdx ? 'text-sky-800' : 'text-amber-700'}>{hint}</span>
                        ) : null}
                      </span>
                    </label>
                  </li>
                );
              })}
            </ul>
          </Card>
        ))}
      </div>

      <div>
        <ConsumptionReport patientId={patientId} compact title={t('md_my_report')} />
        <p className="mt-2 text-xs text-slate-500">{t('md_report_shared')}</p>
      </div>
    </div>
  );
};
