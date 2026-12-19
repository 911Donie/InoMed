import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Check, Minus, Printer, X } from 'lucide-react';
import { useAccessibility } from '../contexts/AccessibilityContext';
import { api } from '../services/api';
import { ConsumptionReport as Report, DoseStatus } from '../types/api';
import { Badge, Button, Card } from '../components/ui/Primitives';
import { escapeHtml, printHtml } from '../utils/print';
import { dateLocale } from './common';
import { doseKey } from './rxUtils';

const CELL: Record<DoseStatus, { cls: string; icon: React.ReactNode }> = {
  taken: { cls: 'bg-emerald-600 text-white', icon: <Check className="h-3 w-3" /> },
  missed: { cls: 'bg-rose-100 text-rose-700 ring-1 ring-inset ring-rose-300', icon: <X className="h-3 w-3" /> },
  skipped: { cls: 'bg-amber-100 text-amber-800 ring-1 ring-inset ring-amber-300', icon: <Minus className="h-3 w-3" /> },
  pending: { cls: 'bg-white text-slate-300 ring-1 ring-inset ring-slate-300', icon: null },
};

const TONE = { consistent: 'green', mostly_consistent: 'amber', inconsistent: 'red', no_data: 'neutral' } as const;

export const ConsumptionReport: React.FC<{ patientId: string; compact?: boolean; title?: string }> = ({ patientId, compact, title }) => {
  const { t, language } = useAccessibility();
  const locale = dateLocale(language);
  const [days, setDays] = useState(compact ? 7 : 14);

  const { data: report, isLoading } = useQuery<Report>({
    queryKey: ['consumption-report', patientId, days],
    queryFn: async () =>
      (await api.get(`/patients/${patientId}/consumption-report`, { params: { days, tz_offset_minutes: new Date().getTimezoneOffset() } })).data,
    refetchInterval: 60_000,
  });

  // Columns: every (medicine, slot) pair that appears in the period, in a stable order
  const columns: { key: string; name: string; dosage: string; slot: string }[] = [];
  const seen = new Set<string>();
  const slotOrder = ['morning', 'afternoon', 'evening', 'night'];
  (report?.daily || [])
    .flatMap((d) => d.doses)
    .sort((a, b) => a.medication_name.localeCompare(b.medication_name) || slotOrder.indexOf(a.slot) - slotOrder.indexOf(b.slot))
    .forEach((d) => {
      const key = `${d.medication_name}|${d.dosage}|${d.slot}`;
      if (!seen.has(key)) {
        seen.add(key);
        columns.push({ key, name: d.medication_name, dosage: d.dosage, slot: d.slot });
      }
    });

  const statusLabel = (s: DoseStatus) => t(`rp_legend_${s}`);

  const print = () => {
    if (!report) return;
    const head = columns.map((c) => `<th>${escapeHtml(c.name)}<br><span class="muted">${escapeHtml(t(doseKey(c.slot)))}</span></th>`).join('');
    const rows = report.daily
      .map((d) => {
        const cells = columns
          .map((c) => {
            const dose = d.doses.find((x) => `${x.medication_name}|${x.dosage}|${x.slot}` === c.key);
            return `<td>${dose ? escapeHtml(statusLabel(dose.status)) : '—'}</td>`;
          })
          .join('');
        return `<tr><td>${escapeHtml(new Date(d.date + 'T00:00:00').toLocaleDateString(locale))}</td>${cells}<td>${d.percent ?? '—'}${d.percent != null ? '%' : ''}</td></tr>`;
      })
      .join('');
    printHtml(
      t('rp_title'),
      `<div class="brand"><h1>${escapeHtml(t('rp_title'))}</h1><span class="muted">MediBridge</span></div>
<p><b>${escapeHtml(report.patient_name || '')}</b> — ${escapeHtml(report.from)} → ${escapeHtml(report.to)}</p>
<p>${escapeHtml(t('rp_overall'))}: <b>${report.doses_taken}/${report.doses_due}${report.overall_percent != null ? ` (${report.overall_percent}%)` : ''}</b> • ${escapeHtml(t('rp_missed'))}: ${report.doses_missed} • ${escapeHtml(t('rp_skipped'))}: ${report.doses_skipped} • ${escapeHtml(t(`rp_${report.consistency}`))}</p>
<table><thead><tr><th>${escapeHtml(t('rp_date'))}</th>${head}<th>%</th></tr></thead><tbody>${rows}</tbody></table>`,
      { lang: language, printLabel: t('print') }
    );
  };

  return (
    <Card>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-slate-900">{title || t('rp_title')}</h2>
          {!compact && <p className="mt-0.5 text-xs text-slate-500">{t('rp_sub', { name: report?.patient_name || '' })}</p>}
        </div>
        <div className="flex items-center gap-2">
          <select
            aria-label={t('rp_days', { n: days })}
            value={days}
            onChange={(e) => setDays(Number(e.target.value))}
            className="rounded-md border border-slate-300 bg-white px-2 py-1.5 text-xs"
          >
            {[7, 14, 30].map((n) => (
              <option key={n} value={n}>{t('rp_days', { n })}</option>
            ))}
          </select>
          {!compact && (
            <Button size="sm" variant="outline" onClick={print} disabled={!report}>
              <Printer className="h-3.5 w-3.5" /> {t('rp_print')}
            </Button>
          )}
        </div>
      </div>

      {isLoading && <p className="mt-3 text-sm text-slate-500">{t('ft_loading')}</p>}

      {report && (
        <>
          <div className="mt-4 grid gap-3 sm:grid-cols-4">
            <div className="rounded-lg border border-slate-200 p-3">
              <p className="text-[11px] font-medium uppercase tracking-wide text-slate-500">{t('rp_overall')}</p>
              <p className="mt-1 text-xl font-semibold tabular-nums text-slate-900">
                {report.overall_percent != null ? `${report.overall_percent}%` : '—'}
              </p>
              <p className="text-[11px] text-slate-500 tabular-nums">{report.doses_taken} / {report.doses_due}</p>
            </div>
            <div className="rounded-lg border border-slate-200 p-3">
              <p className="text-[11px] font-medium uppercase tracking-wide text-slate-500">{t('rp_missed')}</p>
              <p className="mt-1 text-xl font-semibold tabular-nums text-rose-700">{report.doses_missed}</p>
              <p className="text-[11px] text-slate-500">{t('rp_skipped')}: {report.doses_skipped}</p>
            </div>
            <div className="rounded-lg border border-slate-200 p-3">
              <p className="text-[11px] font-medium uppercase tracking-wide text-slate-500">{t('rp_streak')}</p>
              <p className="mt-1 text-xl font-semibold tabular-nums text-slate-900">{report.full_days_streak}</p>
            </div>
            <div className="flex flex-col justify-center rounded-lg border border-slate-200 p-3">
              <Badge tone={TONE[report.consistency]}>{t(`rp_${report.consistency}`)}</Badge>
            </div>
          </div>

          {report.medicines.length > 0 && (
            <div className="mt-4">
              <p className="mb-2 text-xs font-semibold text-slate-700">{t('rp_by_medicine')}</p>
              <div className="space-y-2">
                {report.medicines.map((m) => (
                  <div key={`${m.medication_name}|${m.dosage}`} className="text-xs">
                    <div className="flex items-center justify-between">
                      <span className="font-medium text-slate-800">{m.medication_name} <span className="text-slate-500">{m.dosage}</span></span>
                      <span className="tabular-nums text-slate-600">
                        {m.taken}/{m.expected - m.pending} {m.percent != null ? `(${m.percent}%)` : ''}
                      </span>
                    </div>
                    <div className="mt-1 h-1.5 w-full overflow-hidden rounded-full bg-slate-100">
                      <div
                        className={`h-full rounded-full ${m.percent == null ? '' : m.percent >= 90 ? 'bg-emerald-600' : m.percent >= 70 ? 'bg-amber-500' : 'bg-rose-500'}`}
                        style={{ width: `${m.percent ?? 0}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {columns.length === 0 ? (
            <p className="mt-4 text-sm text-slate-500">{t('rp_no_doses')}</p>
          ) : (
            <div className="mt-4">
              <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                <p className="text-xs font-semibold text-slate-700">{t('rp_day_by_day')}</p>
                <div className="flex flex-wrap gap-3 text-[11px] text-slate-600">
                  {(['taken', 'missed', 'skipped', 'pending'] as DoseStatus[]).map((s) => (
                    <span key={s} className="inline-flex items-center gap-1">
                      <span className={`inline-flex h-4 w-4 items-center justify-center rounded ${CELL[s].cls}`}>{CELL[s].icon}</span>
                      {statusLabel(s)}
                    </span>
                  ))}
                </div>
              </div>
              <div className="overflow-x-auto rounded-lg border border-slate-200">
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-50 text-slate-600">
                    <tr>
                      <th className="sticky left-0 bg-slate-50 px-3 py-2 font-medium">{t('rp_date')}</th>
                      {columns.map((c) => (
                        <th key={c.key} className="px-2 py-2 text-center font-medium">
                          <span className="block max-w-[110px] truncate text-slate-800" title={`${c.name} ${c.dosage}`}>{c.name}</span>
                          <span className="block font-normal text-slate-500">{t(doseKey(c.slot))}</span>
                        </th>
                      ))}
                      <th className="px-3 py-2 text-right font-medium">%</th>
                    </tr>
                  </thead>
                  <tbody>
                    {report.daily.map((d) => (
                      <tr key={d.date} className="border-t border-slate-100">
                        <td className="sticky left-0 whitespace-nowrap bg-white px-3 py-1.5 text-slate-700">
                          {d.is_today ? <strong>{t('rp_today')}</strong> : new Date(d.date + 'T00:00:00').toLocaleDateString(locale, { day: 'numeric', month: 'short', weekday: 'short' })}
                        </td>
                        {columns.map((c) => {
                          const dose = d.doses.find((x) => `${x.medication_name}|${x.dosage}|${x.slot}` === c.key);
                          return (
                            <td key={c.key} className="px-2 py-1.5 text-center">
                              {dose ? (
                                <span
                                  title={`${statusLabel(dose.status)}${dose.recorded_at ? ' • ' + new Date(dose.recorded_at).toLocaleTimeString(locale, { hour: '2-digit', minute: '2-digit' }) : ''}`}
                                  className={`mx-auto inline-flex h-5 w-5 items-center justify-center rounded ${CELL[dose.status].cls}`}
                                >
                                  {CELL[dose.status].icon}
                                </span>
                              ) : (
                                <span className="text-slate-300">·</span>
                              )}
                            </td>
                          );
                        })}
                        <td className="px-3 py-1.5 text-right tabular-nums text-slate-700">
                          {d.is_today && d.doses.length
                            ? `${d.doses.filter((x) => x.status === 'taken').length}/${d.doses.length}`
                            : d.percent != null ? `${d.percent}%` : '—'}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </>
      )}
    </Card>
  );
};
