import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Check, Info, Moon, Pill, Sun, Sunrise, Sunset, X } from 'lucide-react';
import { useAccessibility } from '../contexts/AccessibilityContext';
import { api } from '../services/api';
import { Adherence, DoseSlot, MedicationSchedule } from '../types/api';
import { Alert, Badge, Button, Card } from '../components/ui/Primitives';
import { apiError, drName } from './common';

const SLOT_ICON: Record<DoseSlot['slot'], React.ReactNode> = {
  morning: <Sunrise className="h-4 w-4" />,
  afternoon: <Sun className="h-4 w-4" />,
  evening: <Sunset className="h-4 w-4" />,
  night: <Moon className="h-4 w-4" />,
};

export const MyMedicines: React.FC<{ patientId: string }> = ({ patientId }) => {
  const { t } = useAccessibility();
  const qc = useQueryClient();
  const [error, setError] = useState<string | null>(null);
  const [expanded, setExpanded] = useState<string | null>(null);

  const { data: schedule, isLoading } = useQuery<MedicationSchedule>({
    queryKey: ['med-schedule'],
    queryFn: async () => (await api.get('/medications/schedule')).data,
  });
  const { data: adherence } = useQuery<Adherence>({
    queryKey: ['adherence', patientId],
    queryFn: async () => (await api.get(`/patients/${patientId}/adherence`, { params: { days: 7 } })).data,
  });

  const mark = async (itemId: string, slot: DoseSlot['slot'], status: 'taken' | 'skipped') => {
    setError(null);
    try {
      await api.post('/medications/doses', { prescription_item_id: itemId, slot, status });
      qc.invalidateQueries({ queryKey: ['med-schedule'] });
      qc.invalidateQueries({ queryKey: ['adherence', patientId] });
    } catch (err) {
      setError(apiError(err, t('ft_doseRecordFailed')));
    }
  };

  const pct = schedule && schedule.doses_total ? Math.round((100 * schedule.doses_taken) / schedule.doses_total) : 0;

  return (
    <div className="space-y-5">
      <div className="grid gap-4 sm:grid-cols-2">
        <Card>
          <p className="text-xs font-medium uppercase tracking-wide text-slate-500">{t('todaysDoses')}</p>
          <p className="mt-1 text-2xl font-semibold text-slate-900">
            {schedule?.doses_taken ?? 0} / {schedule?.doses_total ?? 0}
          </p>
          <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-slate-100" role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100}>
            <div className="h-full rounded-full bg-emerald-600 transition-all" style={{ width: `${pct}%` }} />
          </div>
        </Card>
        <Card>
          <p className="text-xs font-medium uppercase tracking-wide text-slate-500">{t('adherence7d')}</p>
          <p className="mt-1 text-2xl font-semibold text-slate-900">{adherence?.overall_percent != null ? `${adherence.overall_percent}%` : '—'}</p>
          <p className="mt-1 text-xs text-slate-500">{t('ft_adherenceShared')}</p>
        </Card>
      </div>

      {error && <Alert tone="danger">{error}</Alert>}
      {isLoading && <p className="text-sm text-slate-500">{t('ft_loading')}</p>}
      {schedule && schedule.items.length === 0 && <Alert tone="info">{t('noActiveMeds')}</Alert>}

      <div className="grid gap-4 lg:grid-cols-2">
        {schedule?.items.map((m) => (
          <Card key={m.prescription_item_id}>
            <div className="flex items-start justify-between gap-3">
              <div className="flex items-start gap-3">
                <div className="rounded-lg bg-sky-50 p-2 text-sky-700">
                  <Pill className="h-5 w-5" />
                </div>
                <div>
                  <p className="font-semibold text-slate-900">
                    {m.medication_name} <span className="font-medium text-slate-600">{m.dosage}</span>
                  </p>
                  <p className="text-xs text-slate-500">
                    {m.frequency}
                    {m.prescribed_by && ` • ${drName(m.prescribed_by)}`}
                  </p>
                  <div className="mt-1 flex flex-wrap gap-1.5">
                    {m.food_timing && <Badge tone="blue">{t(`food_${m.food_timing}`)}</Badge>}
                    <Badge tone={m.days_left <= 3 ? 'amber' : 'neutral'}>
                      {m.days_left} {t('daysLeft')}
                    </Badge>
                  </div>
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
              {m.slots.map((s) => (
                <li
                  key={s.slot}
                  className={`flex items-center justify-between rounded-lg border px-3 py-2 text-xs ${
                    s.status === 'taken' ? 'border-emerald-200 bg-emerald-50' : s.status === 'skipped' ? 'border-rose-200 bg-rose-50' : 'border-slate-200'
                  }`}
                >
                  <span className="inline-flex items-center gap-1.5 font-semibold text-slate-800">
                    {SLOT_ICON[s.slot]} {t(`slot_${s.slot}`)}
                  </span>
                  {s.status === 'pending' ? (
                    <span className="flex gap-1">
                      <Button size="sm" variant="secondary" onClick={() => mark(m.prescription_item_id, s.slot, 'taken')}>
                        <Check className="h-3.5 w-3.5" /> {t('markTaken')}
                      </Button>
                      <Button size="sm" variant="ghost" aria-label={t('skip')} onClick={() => mark(m.prescription_item_id, s.slot, 'skipped')}>
                        <X className="h-3.5 w-3.5" />
                      </Button>
                    </span>
                  ) : (
                    <button
                      type="button"
                      className="font-semibold underline-offset-2 hover:underline"
                      onClick={() => mark(m.prescription_item_id, s.slot, s.status === 'taken' ? 'skipped' : 'taken')}
                      title={t('ft_change')}
                    >
                      {s.status === 'taken' ? `✓ ${t('taken')}` : t('skipped')}
                    </button>
                  )}
                </li>
              ))}
            </ul>
          </Card>
        ))}
      </div>
    </div>
  );
};
