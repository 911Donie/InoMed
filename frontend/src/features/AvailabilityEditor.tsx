import React, { useEffect, useMemo, useRef, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { clsx } from 'clsx';
import { CalendarClock, ChevronDown, Clock, Copy, Eraser, Save, Video, Wand2 } from 'lucide-react';
import { api } from '../services/api';
import { useAccessibility } from '../contexts/AccessibilityContext';
import { Alert, Badge, Button, Card, PageHeader, SectionTitle, fieldClass } from '../components/ui/Primitives';
import { DaySchedule, useMySchedule } from './DaySchedule';
import { apiError } from './common';

const DAYS = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday'] as const;
type Day = (typeof DAYS)[number];
const FIRST = 6 * 60; // grid from 06:00
const LAST = 22 * 60; // to 22:00
const STEP = 30;
const ROWS = Array.from({ length: (LAST - FIRST) / STEP }, (_, i) => FIRST + i * STEP);

const fmt = (m: number) => `${String(Math.floor(m / 60)).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}`;
const key = (d: Day, m: number) => `${d}|${m}`;

const parse = (schedule: Record<string, string[]> | undefined): Set<string> => {
  const on = new Set<string>();
  for (const d of DAYS) {
    for (const range of schedule?.[d] || []) {
      const m = /^(\d{1,2}):(\d{2})-(\d{1,2}):(\d{2})$/.exec(range.trim());
      if (!m) continue;
      const start = +m[1] * 60 + +m[2];
      const end = +m[3] * 60 + +m[4];
      for (let x = Math.ceil(start / STEP) * STEP; x + STEP <= end; x += STEP) on.add(key(d, x));
    }
  }
  return on;
};

const toSchedule = (on: Set<string>): Record<Day, string[]> => {
  const out = {} as Record<Day, string[]>;
  for (const d of DAYS) {
    const mins = [...on].filter((k) => k.startsWith(`${d}|`)).map((k) => +k.split('|')[1]).sort((a, b) => a - b);
    const ranges: string[] = [];
    let s: number | null = null;
    let prev = -1;
    for (const m of mins) {
      if (s === null) s = m;
      else if (m !== prev + STEP) {
        ranges.push(`${fmt(s)}-${fmt(prev + STEP)}`);
        s = m;
      }
      prev = m;
    }
    if (s !== null) ranges.push(`${fmt(s)}-${fmt(prev + STEP)}`);
    out[d] = ranges;
  }
  return out;
};

export const AvailabilityEditor: React.FC<{ onSaved?: (msg: string) => void }> = ({ onSaved }) => {
  const { t } = useAccessibility();
  const qc = useQueryClient();
  const { data } = useQuery<{ availability_schedule: Record<string, string[]>; teleconsultation_enabled: boolean }>({
    queryKey: ['my-availability'],
    queryFn: async () => (await api.get('/doctors/me/availability')).data,
  });
  const schedule = useMySchedule(7);

  const [on, setOn] = useState<Set<string>>(new Set());
  const [tele, setTele] = useState(true);
  const [dirty, setDirty] = useState(false);
  const [paint, setPaint] = useState<boolean | null>(null);
  const [from, setFrom] = useState(10 * 60);
  const [to, setTo] = useState(17 * 60);
  const [lunch, setLunch] = useState(true);
  const [saving, setSaving] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [quickOpen, setQuickOpen] = useState(false);
  const quickRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!data) return;
    setOn(parse(data.availability_schedule));
    setTele(data.teleconsultation_enabled);
    setDirty(false);
  }, [data]);

  useEffect(() => {
    if (!quickOpen) return;
    const close = (e: MouseEvent | KeyboardEvent) => {
      if (e instanceof KeyboardEvent ? e.key === 'Escape' : !quickRef.current?.contains(e.target as Node)) setQuickOpen(false);
    };
    window.addEventListener('mousedown', close);
    window.addEventListener('keydown', close);
    return () => {
      window.removeEventListener('mousedown', close);
      window.removeEventListener('keydown', close);
    };
  }, [quickOpen]);

  useEffect(() => {
    const stop = () => setPaint(null);
    window.addEventListener('mouseup', stop);
    return () => window.removeEventListener('mouseup', stop);
  }, []);

  const update = (fn: (next: Set<string>) => void) => {
    setOn((prev) => {
      const next = new Set(prev);
      fn(next);
      return next;
    });
    setDirty(true);
  };

  const setCell = (d: Day, m: number, value: boolean) => update((n) => (value ? n.add(key(d, m)) : n.delete(key(d, m))));

  const fill = (days: readonly Day[]) =>
    update((n) => {
      for (const d of days) {
        for (const m of ROWS) n.delete(key(d, m));
        for (let m = from; m + STEP <= to; m += STEP) {
          if (lunch && m >= 13 * 60 && m < 14 * 60) continue;
          n.add(key(d, m));
        }
      }
    });

  const copyMonday = () =>
    update((n) => {
      for (const d of DAYS.slice(1, 5)) {
        for (const m of ROWS) {
          if (n.has(key('monday', m))) n.add(key(d, m));
          else n.delete(key(d, m));
        }
      }
    });

  const hours = (d?: Day) => [...on].filter((k) => !d || k.startsWith(`${d}|`)).length / 2;
  const used = useMemo(() => {
    // Show the rows that matter: working hours ± 1 h, but always 08:00–20:00
    const mins = [...on].map((k) => +k.split('|')[1]);
    const lo = Math.min(8 * 60, ...(mins.length ? [Math.min(...mins) - 60] : []));
    const hi = Math.max(20 * 60, ...(mins.length ? [Math.max(...mins) + 90] : []));
    return ROWS.filter((m) => m >= Math.max(FIRST, lo) && m < Math.min(LAST, hi));
  }, [on]);

  const save = async () => {
    setErr(null);
    setSaving(true);
    try {
      await api.put('/doctors/me/availability', { availability_schedule: toSchedule(on), teleconsultation_enabled: tele });
      setDirty(false);
      qc.invalidateQueries({ queryKey: ['my-availability'] });
      qc.invalidateQueries({ queryKey: ['my-schedule'] });
      onSaved?.(t('wh_saved'));
    } catch (e) {
      setErr(apiError(e, t('wh_saved')));
    } finally {
      setSaving(false);
    }
  };

  const timeOptions = ROWS.concat([LAST]).map((m) => (
    <option key={m} value={m}>
      {fmt(m)}
    </option>
  ));

  return (
    <div className="space-y-6">
      <PageHeader
        icon={<Clock />}
        title={t('wh_title')}
        subtitle={t('wh_desc')}
        actions={
          <>
            {dirty && <Badge tone="amber">{t('wh_unsaved')}</Badge>}
            <Button onClick={save} disabled={saving || !dirty}>
              <Save className="h-4 w-4" /> {t('wh_save')}
            </Button>
          </>
        }
      />
      {err && <Alert tone="danger">{err}</Alert>}

      <Card className="!p-0">
        {/* Toolbar: quick fill, video consults and the weekly total all live with the grid */}
        <div className="flex flex-wrap items-center gap-3 border-b border-slate-100 px-5 py-3">
          <div ref={quickRef} className="relative">
            <Button variant="soft" size="sm" aria-expanded={quickOpen} aria-haspopup="dialog" onClick={() => setQuickOpen((o) => !o)}>
              <Wand2 className="h-3.5 w-3.5" /> {t('wh_quick')}
              <ChevronDown className={clsx('h-3.5 w-3.5 transition-transform', quickOpen && 'rotate-180')} />
            </Button>
            {quickOpen && (
              <div role="dialog" aria-label={t('wh_quick')} className="absolute left-0 top-full z-30 mt-2 w-80 rounded-xl border border-slate-200 bg-white p-4 shadow-lg">
                <div className="grid grid-cols-2 gap-2">
                  <label className="space-y-1 text-xs font-medium text-slate-600">
                    {t('wh_from')}
                    <select className={fieldClass} value={from} onChange={(e) => setFrom(+e.target.value)}>
                      {timeOptions}
                    </select>
                  </label>
                  <label className="space-y-1 text-xs font-medium text-slate-600">
                    {t('wh_to')}
                    <select className={fieldClass} value={to} onChange={(e) => setTo(+e.target.value)}>
                      {timeOptions}
                    </select>
                  </label>
                </div>
                <label className="mt-3 flex items-center gap-2 text-sm text-slate-700">
                  <input type="checkbox" className="h-4 w-4 rounded border-slate-300 text-sky-700" checked={lunch} onChange={(e) => setLunch(e.target.checked)} />
                  {t('wh_lunch')}
                </label>
                <div className="mt-3 grid grid-cols-2 gap-2">
                  <Button variant="primary" size="sm" disabled={to <= from} onClick={() => { fill(DAYS.slice(0, 5)); setQuickOpen(false); }}>
                    {t('wh_apply_weekdays')}
                  </Button>
                  <Button variant="outline" size="sm" disabled={to <= from} onClick={() => { fill(DAYS); setQuickOpen(false); }}>
                    {t('wh_apply_all')}
                  </Button>
                </div>
                <p className="mb-1.5 mt-3 text-[11px] font-medium text-slate-500">{t('wh_apply_one')}</p>
                <div className="grid grid-cols-7 gap-1">
                  {DAYS.map((d) => (
                    <button
                      key={d}
                      type="button"
                      disabled={to <= from}
                      onClick={() => fill([d])}
                      className="rounded-md border border-slate-200 py-1 text-[11px] font-medium text-slate-600 hover:border-sky-300 hover:bg-sky-50 hover:text-sky-800 disabled:opacity-40"
                    >
                      {t(`day_${d}`).slice(0, 2)}
                    </button>
                  ))}
                </div>
                <Button variant="ghost" size="sm" className="mt-2 w-full" onClick={() => { copyMonday(); setQuickOpen(false); }}>
                  <Copy className="h-3.5 w-3.5" /> {t('wh_copy_mon')}
                </Button>
              </div>
            )}
          </div>

          <label className="flex items-center gap-2 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700">
            <input
              type="checkbox"
              className="h-3.5 w-3.5 rounded border-slate-300 text-sky-700"
              checked={tele}
              onChange={(e) => {
                setTele(e.target.checked);
                setDirty(true);
              }}
            />
            <Video className="h-3.5 w-3.5 text-slate-400" /> {t('wh_tele')}
          </label>

          <p className="hidden text-xs text-slate-500 lg:block">{t('wh_drag_hint')}</p>
          <Badge tone="blue" className="ml-auto">{t('wh_hours_total', { h: hours() })}</Badge>
        </div>

        <div className="overflow-x-auto px-3 pb-4 pt-1">
          <table className="w-full min-w-[720px] table-fixed select-none border-separate border-spacing-0 text-xs">
            <colgroup>
              <col className="w-32" />
              {DAYS.map((d) => (
                <col key={d} />
              ))}
            </colgroup>
            <thead>
              <tr>
                <th className="sticky left-0 z-10 bg-white px-3 py-2" />
                {DAYS.map((d) => (
                  <th key={d} className="px-1 py-2 text-center font-medium text-slate-700">
                    <div className="font-display text-[13px]">{t(`day_${d}`)}</div>
                    <div className="mt-0.5 flex h-4 items-center justify-center gap-1 text-[10.5px] font-normal text-slate-500">
                      {hours(d) ? t('wh_day_hours', { h: hours(d) }) : t('wh_off')}
                      <button
                        type="button"
                        title={t('wh_fill_day')}
                        aria-label={`${t('wh_fill_day')} ${t(`day_${d}`)} (${fmt(from)}–${fmt(to)})`}
                        disabled={to <= from}
                        onClick={() => fill([d])}
                        className="rounded p-0.5 text-slate-400 hover:bg-sky-50 hover:text-sky-700"
                      >
                        <Wand2 className="h-3 w-3" />
                      </button>
                      {hours(d) > 0 && (
                        <button
                          type="button"
                          title={t('wh_clear_day')}
                          aria-label={`${t('wh_clear_day')} ${t(`day_${d}`)}`}
                          onClick={() => update((n) => ROWS.forEach((m) => n.delete(key(d, m))))}
                          className="rounded p-0.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
                        >
                          <Eraser className="h-3 w-3" />
                        </button>
                      )}
                    </div>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {used.map((m) => (
                <tr key={m}>
                  <td className={clsx('sticky left-0 z-10 whitespace-nowrap bg-white px-3 py-0.5 text-right tabular-nums text-slate-500', m % 60 === 0 && 'font-medium text-slate-700')}>
                    {fmt(m)}–{fmt(m + STEP)}
                  </td>
                  {DAYS.map((d) => {
                    const active = on.has(key(d, m));
                    return (
                      <td key={d} className="px-1 py-0.5">
                        <button
                          type="button"
                          aria-pressed={active}
                          aria-label={`${t(`day_${d}`)} ${fmt(m)}–${fmt(m + STEP)}`}
                          onMouseDown={(e) => {
                            e.preventDefault();
                            setPaint(!active);
                            setCell(d, m, !active);
                          }}
                          onMouseEnter={() => paint !== null && setCell(d, m, paint)}
                          onKeyDown={(e) => {
                            if (e.key === 'Enter' || e.key === ' ') {
                              e.preventDefault();
                              setCell(d, m, !active);
                            }
                          }}
                          className={clsx(
                            'block h-6 w-full rounded-md border transition-colors',
                            active
                              ? 'border-sky-600 bg-sky-600 hover:bg-sky-700'
                              : m >= 13 * 60 && m < 14 * 60
                                ? 'border-slate-100 bg-slate-50 hover:border-sky-200 hover:bg-sky-50'
                                : 'border-slate-100 bg-white hover:border-sky-200 hover:bg-sky-50'
                          )}
                        />
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <Card>
        <SectionTitle right={<CalendarClock className="h-4 w-4 text-slate-400" />}>{t('wh_my_week')}</SectionTitle>
        <DaySchedule days={schedule.data?.days} loading={schedule.isLoading} doctorView />
      </Card>
    </div>
  );
};
