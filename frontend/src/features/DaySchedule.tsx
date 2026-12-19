import React, { useEffect, useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { clsx } from 'clsx';
import { CalendarOff, Check, Video } from 'lucide-react';
import { api } from '../services/api';
import { useAccessibility } from '../contexts/AccessibilityContext';
import { DoctorCalendar, ScheduleDay, ScheduleSlot } from '../types/api';
import { dateLocale } from './common';

const tz = () => new Date().getTimezoneOffset();

/** A doctor's next days in 30-minute slots, as patients see them (other patients' details are never sent). */
export const useDoctorCalendar = (doctorId: string | undefined, days = 14) =>
  useQuery<DoctorCalendar>({
    queryKey: ['doctor-calendar', doctorId, days],
    enabled: !!doctorId,
    queryFn: async () => (await api.get(`/doctors/${doctorId}/calendar`, { params: { days, tz_offset_minutes: tz() } })).data,
    refetchInterval: 60_000,
  });

/** The signed-in doctor's own days, with the patient in each booked or requested slot. */
export const useMySchedule = (days = 14) =>
  useQuery<DoctorCalendar>({
    queryKey: ['my-schedule', days],
    queryFn: async () => (await api.get('/doctors/me/schedule', { params: { days, tz_offset_minutes: tz() } })).data,
    refetchInterval: 60_000,
  });

const STATUS_STYLE: Record<string, string> = {
  available: 'border-emerald-200 bg-white text-emerald-800 hover:border-emerald-300 hover:bg-emerald-50',
  booked: 'border-slate-200 bg-slate-100 text-slate-500',
  requested: 'border-amber-200 bg-amber-50 text-amber-800',
  break: 'border-dashed border-slate-200 bg-[repeating-linear-gradient(135deg,#f5f7f8,#f5f7f8_6px,#eceff2_6px,#eceff2_7px)] text-slate-400',
  past: 'border-slate-100 bg-white text-slate-300',
};

const dayLabel = (iso: string, locale: string, t: (k: string) => string) => {
  const d = new Date(`${iso}T00:00:00`);
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const diff = Math.round((d.getTime() - today.getTime()) / 86400000);
  if (diff === 0) return t('sc_today');
  if (diff === 1) return t('sc_tomorrow');
  return d.toLocaleDateString(locale, { weekday: 'short' });
};

export const SlotLegend: React.FC<{ doctorView?: boolean }> = ({ doctorView }) => {
  const { t } = useAccessibility();
  const items: [string, string][] = [
    ['available', t('sc_legend_available')],
    ['booked', t('sc_legend_booked')],
    ['requested', t('sc_legend_requested')],
    ['break', t('sc_legend_break')],
  ];
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-slate-500">
      {items.map(([k, label]) => (
        <span key={k} className="inline-flex items-center gap-1.5">
          <span className={clsx('h-3 w-3 rounded border', STATUS_STYLE[k])} />
          {label}
        </span>
      ))}
      {!doctorView && (
        <span className="inline-flex items-center gap-1.5">
          <span className="h-3 w-3 rounded border border-sky-300 bg-sky-100" />
          {t('sc_legend_mine')}
        </span>
      )}
    </div>
  );
};

export const DaySchedule: React.FC<{
  days: ScheduleDay[] | undefined;
  loading?: boolean;
  /** Free slots become buttons */
  selectable?: boolean;
  selectedStart?: string | null;
  onSelect?: (slot: ScheduleSlot) => void;
  doctorView?: boolean;
  /** Called when a booked/requested slot is clicked in the doctor's view */
  onOpenSlot?: (slot: ScheduleSlot) => void;
  emptyText?: string;
}> = ({ days, loading, selectable, selectedStart, onSelect, doctorView, onOpenSlot, emptyText }) => {
  const { t, language } = useAccessibility();
  const locale = dateLocale(language);
  const [active, setActive] = useState<string | null>(null);

  // Open the first day that has free time (or today)
  useEffect(() => {
    if (!days?.length || (active && days.some((d) => d.date === active))) return;
    const firstFree = days.find((d) => d.available_count > 0) || days[0];
    setActive(firstFree.date);
  }, [days, active]);

  const day = useMemo(() => days?.find((d) => d.date === active), [days, active]);

  if (loading) return <p className="py-6 text-center text-sm text-slate-500">{t('sc_loading')}</p>;
  if (!days?.length) return <p className="py-6 text-center text-sm text-slate-500">{emptyText || t('sc_no_hours')}</p>;

  return (
    <div className="space-y-3">
      <div className="-mx-1 flex gap-1.5 overflow-x-auto px-1 pb-1">
        {days.map((d) => {
          const on = d.date === active;
          const date = new Date(`${d.date}T00:00:00`);
          return (
            <button
              key={d.date}
              type="button"
              onClick={() => setActive(d.date)}
              className={clsx(
                'flex min-w-[4.25rem] shrink-0 flex-col items-center rounded-xl border px-2.5 py-1.5 text-center transition-colors',
                on ? 'border-sky-600 bg-sky-700 text-white shadow-sm' : 'border-slate-200 bg-white text-slate-700 hover:border-slate-300'
              )}
            >
              <span className={clsx('text-[10px] font-medium uppercase tracking-wide', on ? 'text-sky-100' : 'text-slate-500')}>{dayLabel(d.date, locale, t)}</span>
              <span className="font-display text-base font-semibold leading-tight">{date.getDate()}</span>
              <span className={clsx('text-[10px]', on ? 'text-sky-100' : d.is_day_off ? 'text-slate-400' : d.available_count ? 'text-emerald-700' : 'text-slate-400')}>
                {d.is_day_off && d.slots.length === 0 ? t('wh_off') : t('sc_free_count', { n: d.available_count })}
              </span>
            </button>
          );
        })}
      </div>

      {day && day.is_day_off && day.slots.length === 0 && (
        <div className="flex items-center gap-2 rounded-xl border border-dashed border-slate-200 bg-slate-50/60 px-4 py-6 text-sm text-slate-500">
          <CalendarOff className="h-4 w-4" /> {t('sc_day_off')}
        </div>
      )}

      {day && (!day.is_day_off || day.slots.length > 0) && (
        <>
          <div className={clsx('grid gap-1.5', doctorView ? 'sm:grid-cols-2 lg:grid-cols-3' : 'grid-cols-2 sm:grid-cols-3 lg:grid-cols-4')}>
            {day.slots.map((s) => {
              const selected = selectedStart && s.start === selectedStart;
              const clickable = (selectable && s.status === 'available') || (doctorView && onOpenSlot && (s.status === 'booked' || s.status === 'requested'));
              const mine = s.mine && !doctorView;
              let note = '';
              if (doctorView && (s.status === 'booked' || s.status === 'requested')) note = s.patient_name || '';
              else if (mine && s.status === 'booked') note = t('sc_legend_mine');
              else if (mine && s.status === 'requested') note = t('sc_legend_requested');
              else if (s.status !== 'available') note = t(`sc_legend_${s.status}`);
              return (
                <button
                  key={s.start}
                  type="button"
                  disabled={!clickable}
                  aria-pressed={!!selected}
                  onClick={() => {
                    if (s.status === 'available' && selectable) onSelect?.(s);
                    else if (doctorView) onOpenSlot?.(s);
                  }}
                  className={clsx(
                    'group flex min-h-[2.75rem] items-center justify-between gap-2 rounded-lg border px-2.5 py-1.5 text-left text-xs transition-all disabled:cursor-default',
                    selected ? 'border-sky-700 bg-sky-700 text-white shadow-sm' : mine ? 'border-sky-300 bg-sky-50 text-sky-800' : STATUS_STYLE[s.status],
                    clickable && !selected && 'cursor-pointer'
                  )}
                >
                  <span className="min-w-0">
                    <span className={clsx('block whitespace-nowrap font-semibold tabular-nums', s.status === 'past' && 'line-through')}>{s.time_label.replace(' - ', '–')}</span>
                    {note && <span className={clsx('block truncate text-[10.5px]', selected ? 'text-sky-100' : 'opacity-80')}>{note}</span>}
                  </span>
                  {selected && <Check className="h-4 w-4 shrink-0" />}
                  {doctorView && s.status === 'booked' && s.appointment_type === 'teleconsultation' && <Video className="h-3.5 w-3.5 shrink-0 opacity-70" />}
                </button>
              );
            })}
          </div>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <SlotLegend doctorView={doctorView} />
            {selectable && !selectedStart && <span className="text-[11px] text-slate-500">{t('sc_pick_hint')}</span>}
          </div>
        </>
      )}
    </div>
  );
};

/** "Sat, 20 Dec · 10:00–10:30" */
export const slotText = (startIso: string, endIso: string | undefined, locale: string) => {
  const s = new Date(startIso);
  const day = s.toLocaleDateString(locale, { weekday: 'short', day: 'numeric', month: 'short' });
  const tm = (d: Date) => d.toLocaleTimeString(locale, { hour: '2-digit', minute: '2-digit' });
  return endIso ? `${day} · ${tm(s)}–${tm(new Date(endIso))}` : `${day} · ${tm(s)}`;
};
