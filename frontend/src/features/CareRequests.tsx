import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { CalendarClock, Check, Inbox, MapPin, UserRound, X } from 'lucide-react';
import { useAccessibility } from '../contexts/AccessibilityContext';
import { api } from '../services/api';
import { CareRequest } from '../types/api';
import { Alert, Badge, Button, Card, Input, Select } from '../components/ui/Primitives';
import { apiError, dateLocale } from './common';

const statusTone = { pending: 'amber', accepted: 'green', declined: 'red', cancelled: 'neutral' } as const;

/** Next working-hour slot at least ~a day out, formatted for <input type="datetime-local">. */
const defaultVisitTime = (): string => {
  const d = new Date();
  d.setDate(d.getDate() + 1);
  d.setHours(10, 0, 0, 0);
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
};

const sexLabel = (t: (k: string) => string, s?: string | null) => {
  if (!s || s === 'unknown') return t('rx_unknown');
  const k = `cr_sex_${s}`;
  const v = t(k);
  return v === k ? s : v;
};

const RequestCard: React.FC<{ req: CareRequest; onDone: (msg: string, openPatient?: string) => void }> = ({ req, onDone }) => {
  const { t, language } = useAccessibility();
  const locale = dateLocale(language);
  const [mode, setMode] = useState<'view' | 'accept' | 'decline'>('view');
  const [when, setWhen] = useState(defaultVisitTime());
  const [duration, setDuration] = useState('30');
  const [location, setLocation] = useState('');
  const [instructions, setInstructions] = useState('');
  const [reason, setReason] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const p = req.patient;

  const accept = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      await api.post(`/care-requests/${req.id}/accept`, {
        scheduled_start: new Date(when).toISOString(),
        duration_minutes: Number(duration),
        visit_location: location,
        visit_instructions: instructions || null,
      });
      onDone(t('dq_accepted_fb'), p?.id);
    } catch (err) {
      setError(apiError(err, 'Could not accept'));
    } finally {
      setBusy(false);
    }
  };

  const decline = async () => {
    setError(null);
    setBusy(true);
    try {
      await api.post(`/care-requests/${req.id}/decline`, { reason: reason || null });
      onDone(t('dq_declined_fb'));
    } catch (err) {
      setError(apiError(err, 'Could not decline'));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card className={req.status === 'pending' ? 'border-amber-200' : ''}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-start gap-3">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-slate-100 text-slate-500">
            <UserRound className="h-5 w-5" />
          </div>
          <div>
            <p className="font-semibold text-slate-900">{p?.full_name}</p>
            <p className="text-xs text-slate-600">
              {sexLabel(t, p?.biological_sex)} • {p?.age != null ? t('dq_years', { n: p.age }) : t('rx_unknown')}
              {p?.medical_record_number ? ` • MRN ${p.medical_record_number}` : ''}
            </p>
            <p className="text-[11px] text-slate-400">{new Date(req.created_at).toLocaleString(locale, { dateStyle: 'medium', timeStyle: 'short' })}</p>
          </div>
        </div>
        <Badge tone={statusTone[req.status]}>{t(`cr_status_${req.status}`)}</Badge>
      </div>

      <div className="mt-3 space-y-1.5 rounded-lg bg-slate-50 p-3 text-sm">
        <p><span className="font-semibold text-slate-800">{t('dq_need')}:</span> {req.consultation_need}</p>
        {req.preliminary_symptoms && (
          <p><span className="font-semibold text-slate-800">{t('dq_reported_symptoms')}:</span> {req.preliminary_symptoms}</p>
        )}
      </div>

      {req.status === 'accepted' && req.first_appointment && (
        <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-slate-700">
          <span className="inline-flex items-center gap-1.5"><CalendarClock className="h-3.5 w-3.5 text-slate-400" />{new Date(req.first_appointment.scheduled_start).toLocaleString(locale, { dateStyle: 'medium', timeStyle: 'short' })}</span>
          {req.visit_location && <span className="inline-flex items-center gap-1.5"><MapPin className="h-3.5 w-3.5 text-slate-400" />{req.visit_location}</span>}
          <Button size="sm" variant="outline" onClick={() => onDone('', p?.id)}>{t('dq_open_pad')}</Button>
        </div>
      )}
      {req.status === 'declined' && req.doctor_response && <p className="mt-2 text-xs text-slate-500">{t('cr_reason')}: {req.doctor_response}</p>}

      {error && <div className="mt-3"><Alert tone="danger">{error}</Alert></div>}

      {req.status === 'pending' && mode === 'view' && (
        <div className="mt-4 flex flex-wrap gap-2">
          <Button onClick={() => setMode('accept')}><Check className="h-4 w-4" /> {t('dq_accept')}</Button>
          <Button variant="outline" onClick={() => setMode('decline')}><X className="h-4 w-4" /> {t('dq_decline')}</Button>
        </div>
      )}

      {req.status === 'pending' && mode === 'accept' && (
        <form onSubmit={accept} className="mt-4 space-y-3 rounded-lg border border-sky-200 bg-sky-50/40 p-4">
          <div>
            <p className="text-sm font-semibold text-slate-900">{t('dq_first_visit_title')}</p>
            <p className="text-xs text-slate-600">{t('dq_first_visit_help')}</p>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <Input id={`dt-${req.id}`} label={t('dq_datetime')} type="datetime-local" required value={when} onChange={(e) => setWhen(e.target.value)} />
            <Select id={`du-${req.id}`} label={t('dq_duration')} value={duration} onChange={(e) => setDuration(e.target.value)}>
              {[15, 20, 30, 45, 60].map((n) => (
                <option key={n} value={n}>{t('dq_minutes', { n })}</option>
              ))}
            </Select>
          </div>
          <Input id={`lo-${req.id}`} label={t('dq_location')} required minLength={3} value={location} onChange={(e) => setLocation(e.target.value)} placeholder={t('dq_location_ph')} />
          <Input id={`in-${req.id}`} label={t('dq_instructions')} value={instructions} onChange={(e) => setInstructions(e.target.value)} placeholder={t('dq_instructions_ph')} />
          <div className="flex gap-2">
            <Button type="submit" disabled={busy}>{t('dq_confirm_accept')}</Button>
            <Button type="button" variant="ghost" onClick={() => setMode('view')}>{t('ft_cancel')}</Button>
          </div>
        </form>
      )}

      {req.status === 'pending' && mode === 'decline' && (
        <div className="mt-4 space-y-3 rounded-lg border border-rose-200 bg-rose-50/40 p-4">
          <Input id={`dr-${req.id}`} label={t('dq_decline_reason')} value={reason} onChange={(e) => setReason(e.target.value)} />
          <div className="flex gap-2">
            <Button variant="danger" disabled={busy} onClick={decline}>{t('dq_confirm_decline')}</Button>
            <Button variant="ghost" onClick={() => setMode('view')}>{t('ft_cancel')}</Button>
          </div>
        </div>
      )}
    </Card>
  );
};

export const CareRequests: React.FC<{ onOpenPatient: (patientId: string) => void; onFeedback: (msg: string) => void }> = ({ onOpenPatient, onFeedback }) => {
  const { t } = useAccessibility();
  const qc = useQueryClient();
  const { data: requests = [], isLoading } = useQuery<CareRequest[]>({
    queryKey: ['care-requests'],
    queryFn: async () => (await api.get('/doctors/me/care-requests')).data,
    refetchInterval: 30_000,
  });
  const pending = requests.filter((r) => r.status === 'pending');
  const answered = requests.filter((r) => r.status !== 'pending' && r.status !== 'cancelled');

  const done = (msg: string, openPatient?: string) => {
    if (msg) onFeedback(msg);
    qc.invalidateQueries({ queryKey: ['care-requests'] });
    qc.invalidateQueries({ queryKey: ['doctor-patients'] });
    qc.invalidateQueries({ queryKey: ['doctor-appointments'] });
    if (openPatient && !msg) onOpenPatient(openPatient);
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-slate-900">{t('dq_title')}</h1>
        <p className="text-sm text-slate-600">{t('dq_sub')}</p>
      </div>

      <section>
        <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-slate-500">{t('dq_pending')} ({pending.length})</h2>
        {isLoading && <p className="text-sm text-slate-500">{t('ft_loading')}</p>}
        {!isLoading && pending.length === 0 && (
          <Card className="flex items-center gap-3 text-sm text-slate-500">
            <Inbox className="h-5 w-5 text-slate-400" /> {t('dq_none_pending')}
          </Card>
        )}
        <div className="grid gap-4 xl:grid-cols-2">
          {pending.map((r) => (
            <RequestCard key={r.id} req={r} onDone={done} />
          ))}
        </div>
      </section>

      {answered.length > 0 && (
        <section>
          <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-slate-500">{t('dq_answered')}</h2>
          <div className="grid gap-4 xl:grid-cols-2">
            {answered.slice(0, 20).map((r) => (
              <RequestCard key={r.id} req={r} onDone={done} />
            ))}
          </div>
        </section>
      )}
    </div>
  );
};
