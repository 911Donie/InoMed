import React, { useEffect, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { CalendarPlus, ExternalLink, Lightbulb, Link2, MessageSquareReply, Thermometer, Video } from 'lucide-react';
import { useAccessibility } from '../contexts/AccessibilityContext';
import { api } from '../services/api';
import { Adherence, AppointmentRow, FollowUpSuggestion, SymptomLog } from '../types/api';
import { Alert, Badge, Button, Card, Input, Select } from '../components/ui/Primitives';
import { TriageBadge, apiError, dateLocale } from './common';
import { DaySchedule, useMySchedule } from './DaySchedule';

const MEET_RE = /^https:\/\/meet\.google\.com\/[a-z]{3}-[a-z]{4}-[a-z]{3}(\?[\w=&.-]*)?$/;

/** Translated label for an API enum value; falls back to the raw value when no key exists. */
const useEnumLabel = () => {
  const { t } = useAccessibility();
  return (prefix: string, v: string) => {
    const k = prefix + v;
    const s = t(k);
    return s === k ? v : s;
  };
};

const toLocalInput = (d: Date) => {
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
};

const defaultStart = (withinDays: number) => {
  const d = new Date();
  if (withinDays <= 0) {
    d.setHours(d.getHours() + 1, 0, 0, 0);
  } else {
    d.setDate(d.getDate() + withinDays);
    d.setHours(10, 0, 0, 0);
  }
  return toLocalInput(d);
};

export const FollowUpForm: React.FC<{
  patientId: string;
  patientName?: string;
  symptomLogId?: string;
  onDone: (msg: string) => void;
  onCancel?: () => void;
}> = ({ patientId, patientName, symptomLogId, onDone, onCancel }) => {
  const { t } = useAccessibility();
  const label = useEnumLabel();
  const qc = useQueryClient();
  const { data: sugg } = useQuery<FollowUpSuggestion>({
    queryKey: ['follow-up-suggestion', patientId, symptomLogId ?? null],
    queryFn: async () =>
      (await api.get('/follow-ups/suggestion', { params: { patient_id: patientId, symptom_log_id: symptomLogId || undefined } })).data,
  });

  const [mode, setMode] = useState<'in_person' | 'teleconsultation'>('teleconsultation');
  const [priority, setPriority] = useState<'routine' | 'soon' | 'urgent'>('routine');
  const [start, setStart] = useState(defaultStart(7));
  const [duration, setDuration] = useState('20');
  const [reason, setReason] = useState('');
  const [meetLink, setMeetLink] = useState('');
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const mySchedule = useMySchedule(14);
  const pickedIso = (() => {
    const d = new Date(start);
    return isNaN(d.getTime()) ? null : d.toISOString();
  })();

  useEffect(() => {
    if (!sugg) return;
    setMode(sugg.suggested_mode);
    setPriority(sugg.suggested_priority);
    setStart(defaultStart(sugg.within_days));
    if (sugg.based_on_symptom && !reason) setReason(t('ft_reasonDefault', { symptom: sugg.based_on_symptom.symptom.toLowerCase() }));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sugg]);

  const linkInvalid = meetLink.trim() !== '' && !MEET_RE.test(meetLink.trim());

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr(null);
    setBusy(true);
    try {
      const res = await api.post('/follow-ups', {
        patient_id: patientId,
        scheduled_start: new Date(start).toISOString(),
        duration_minutes: Number(duration),
        mode,
        priority,
        reason,
        meet_link: mode === 'teleconsultation' && meetLink.trim() ? meetLink.trim() : null,
        symptom_log_id: symptomLogId || null,
      });
      qc.invalidateQueries({ queryKey: ['doctor-appointments'] });
      qc.invalidateQueries({ queryKey: ['symptom-alerts'] });
      qc.invalidateQueries({ queryKey: ['my-schedule'] });
      onDone(
        res.data.meeting_link_pending
          ? t('ft_fuScheduledPending')
          : mode === 'teleconsultation'
            ? t('ft_fuScheduledMeet')
            : t('ft_fuScheduledInPerson')
      );
    } catch (error) {
      setErr(apiError(error, t('ft_fuScheduleFailed')));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-3">
      {sugg && (
        <div
          className={`flex gap-2 rounded-lg border p-3 text-xs ${
            sugg.based_on_symptom?.triage_level === 'emergency' ? 'border-rose-300 bg-rose-50 text-rose-900' : 'border-sky-200 bg-sky-50 text-sky-900'
          }`}
        >
          <Lightbulb className="mt-0.5 h-4 w-4 shrink-0" />
          <div>
            <p className="font-semibold">
              {t('ft_suggestedBy')} {sugg.suggested_mode === 'teleconsultation' ? t('ft_modeMeetVideo') : t('ft_modeInPersonVisit')} •{' '}
              {label('priority_', sugg.suggested_priority)} •{' '}
              {sugg.within_days === 0 ? t('ft_withinToday') : t('ft_withinDays', { days: sugg.within_days })}
            </p>
            <p className="mt-0.5">{sugg.rationale}</p>
            {sugg.based_on_symptom && (
              <p className="mt-0.5 text-[11px] opacity-80">
                {t('ft_basedOn', { symptom: sugg.based_on_symptom.symptom, level: label('level_', sugg.based_on_symptom.triage_level) })}
              </p>
            )}
          </div>
        </div>
      )}
      <form className="grid gap-3 sm:grid-cols-2" onSubmit={submit}>
        {patientName && (
          <p className="text-sm font-semibold text-slate-900 sm:col-span-2">
            {t('ft_patientLabel', { name: patientName })}
          </p>
        )}
        <Select label={t('ft_visitMode')} value={mode} onChange={(e) => setMode(e.target.value as typeof mode)}>
          <option value="teleconsultation">{t('ft_optVideoMeet')}</option>
          <option value="in_person">{t('ft_optInPersonClinic')}</option>
        </Select>
        <Select label={t('ft_priority')} value={priority} onChange={(e) => setPriority(e.target.value as typeof priority)}>
          <option value="routine">{t('priority_routine')}</option>
          <option value="soon">{t('priority_soon')}</option>
          <option value="urgent">{t('priority_urgent')}</option>
        </Select>
        {mySchedule.data?.has_schedule && (
          <div className="space-y-1.5 sm:col-span-2">
            <span className="block text-xs font-medium text-slate-600">{t('da_pick_time')}</span>
            <DaySchedule
              days={mySchedule.data.days}
              doctorView
              selectable
              selectedStart={mySchedule.data.days.some((d) => d.slots.some((sl) => sl.start === pickedIso)) ? pickedIso : null}
              onSelect={(sl) => {
                setStart(toLocalInput(new Date(sl.start)));
                setDuration('30');
              }}
            />
          </div>
        )}
        <Input
          label={mySchedule.data?.has_schedule ? t('da_or_custom') : t('ft_dateTime')}
          type="datetime-local"
          required
          value={start}
          min={toLocalInput(new Date())}
          onChange={(e) => setStart(e.target.value)}
        />
        <Select label={t('ft_duration')} value={duration} onChange={(e) => setDuration(e.target.value)}>
          {['15', '20', '30', '45'].map((d) => (
            <option key={d} value={d}>
              {t('ft_minutes', { n: d })}
            </option>
          ))}
        </Select>
        <div className="sm:col-span-2">
          <Input label={t('ft_reason')} required minLength={3} value={reason} onChange={(e) => setReason(e.target.value)} />
        </div>
        {mode === 'teleconsultation' &&
          (sugg?.google_meet_auto ? (
            <p className="flex items-center gap-1.5 text-xs text-emerald-700 sm:col-span-2">
              <Video className="h-4 w-4" /> {t('ft_meetAuto')}
            </p>
          ) : (
            <div className="space-y-1 sm:col-span-2">
              <Input
                label={t('ft_meetLinkOptional')}
                placeholder="https://meet.google.com/abc-defg-hij"
                value={meetLink}
                onChange={(e) => setMeetLink(e.target.value)}
              />
              <div className="flex flex-wrap items-center gap-3 text-xs">
                <a href="https://meet.google.com/new" target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 font-semibold text-sky-700 hover:underline">
                  <ExternalLink className="h-3.5 w-3.5" /> {t('ft_createNewMeet')}
                </a>
                {linkInvalid && <span className="text-rose-700">{t('ft_meetLinkHint')}</span>}
              </div>
            </div>
          ))}
        {err && (
          <div className="sm:col-span-2">
            <Alert tone="danger">{err}</Alert>
          </div>
        )}
        <div className="flex gap-2 sm:col-span-2">
          <Button type="submit" disabled={busy || linkInvalid}>
            <CalendarPlus className="h-4 w-4" /> {t('ft_scheduleFollowUp')}
          </Button>
          {onCancel && (
            <Button type="button" variant="ghost" onClick={onCancel}>
              {t('ft_cancel')}
            </Button>
          )}
        </div>
      </form>
    </div>
  );
};

export const AttachMeetLink: React.FC<{ appt: AppointmentRow; onDone: (msg: string) => void }> = ({ appt, onDone }) => {
  const { t } = useAccessibility();
  const qc = useQueryClient();
  const [open, setOpen] = useState(false);
  const [link, setLink] = useState('');
  const [err, setErr] = useState<string | null>(null);
  const valid = MEET_RE.test(link.trim());

  if (!open) {
    return (
      <Button size="sm" variant="outline" onClick={() => setOpen(true)}>
        <Link2 className="h-3.5 w-3.5" /> {appt.teleconsultation_link ? t('ft_changeMeetLink') : t('ft_addMeetLink')}
      </Button>
    );
  }
  return (
    <form
      className="mt-2 flex w-full flex-wrap items-center gap-2"
      onSubmit={async (e) => {
        e.preventDefault();
        setErr(null);
        try {
          await api.patch(`/appointments/${appt.id}`, { teleconsultation_link: link.trim() });
          qc.invalidateQueries({ queryKey: ['doctor-appointments'] });
          setOpen(false);
          onDone(t('ft_meetLinkSaved'));
        } catch (error) {
          setErr(apiError(error, t('ft_meetLinkSaveFailed')));
        }
      }}
    >
      <input
        aria-label={t('ft_meetLink')}
        placeholder="https://meet.google.com/abc-defg-hij"
        value={link}
        onChange={(e) => setLink(e.target.value)}
        className="min-w-[240px] flex-1 rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs focus:border-sky-600 focus:outline-none"
      />
      <a href="https://meet.google.com/new" target="_blank" rel="noopener noreferrer" className="text-xs font-semibold text-sky-700 hover:underline">
        {t('ft_newMeet')}
      </a>
      <Button size="sm" type="submit" disabled={!valid}>
        {t('ft_save')}
      </Button>
      <Button size="sm" type="button" variant="ghost" onClick={() => setOpen(false)}>
        {t('ft_cancel')}
      </Button>
      {err && <span className="w-full text-xs text-rose-700">{err}</span>}
    </form>
  );
};

const AlertRow: React.FC<{ alert: SymptomLog; onMsg: (m: string) => void }> = ({ alert, onMsg }) => {
  const { t, language } = useAccessibility();
  const label = useEnumLabel();
  const qc = useQueryClient();
  const [panel, setPanel] = useState<'none' | 'reply' | 'followup'>('none');
  const [reply, setReply] = useState('');

  const respond = async (status: 'acknowledged' | 'resolved') => {
    try {
      await api.post(`/symptoms/${alert.id}/review`, { status, doctor_response: reply });
      setPanel('none');
      setReply('');
      qc.invalidateQueries({ queryKey: ['symptom-alerts'] });
      qc.invalidateQueries({ queryKey: ['doctor-patient-symptoms', alert.patient_id] });
      onMsg(t('ft_responseSent'));
    } catch (err) {
      onMsg(apiError(err, t('ft_responseFailed')));
    }
  };

  return (
    <Card className={alert.triage_level === 'emergency' ? 'border-rose-300' : alert.triage_level === 'urgent' ? 'border-amber-300' : ''}>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <p className="font-semibold text-slate-900">{alert.patient_name}</p>
            <span className="font-mono text-xs text-slate-500">{alert.medical_record_number}</span>
            <TriageBadge level={alert.triage_level} />
            {alert.status !== 'open' && <Badge tone="neutral">{label('status_', alert.status)}</Badge>}
          </div>
          <p className="mt-1 text-sm text-slate-800">
            <strong>{alert.symptom}</strong> — {t('ft_severityOf', { value: alert.severity })}
            {alert.temperature_c != null && (
              <span className="ml-2 inline-flex items-center gap-0.5 text-xs text-slate-600">
                <Thermometer className="h-3 w-3" />
                {alert.temperature_c.toFixed(1)} °C
              </span>
            )}
          </p>
          {alert.notes && <p className="mt-0.5 text-xs text-slate-600">“{alert.notes}”</p>}
          <ul className="mt-1 list-disc pl-4 text-[11px] text-slate-500">
            {alert.triage_reasons.map((r, i) => (
              <li key={i}>{r}</li>
            ))}
          </ul>
          {alert.doctor_response && <p className="mt-1 text-xs text-sky-800">{t('ft_responseLabel', { text: alert.doctor_response })}</p>}
        </div>
        <div className="text-right">
          <p className="text-xs text-slate-500">{new Date(alert.created_at).toLocaleString(dateLocale(language))}</p>
          {alert.status === 'open' && (
            <div className="mt-2 flex flex-wrap justify-end gap-1.5">
              <Button size="sm" variant="outline" onClick={() => setPanel(panel === 'reply' ? 'none' : 'reply')}>
                <MessageSquareReply className="h-3.5 w-3.5" /> {t('ft_respond')}
              </Button>
              <Button size="sm" onClick={() => setPanel(panel === 'followup' ? 'none' : 'followup')}>
                <CalendarPlus className="h-3.5 w-3.5" /> {t('followUp')}
              </Button>
            </div>
          )}
        </div>
      </div>
      {panel === 'reply' && (
        <div className="mt-3 space-y-2 border-t border-slate-100 pt-3">
          <textarea
            aria-label={t('ft_responseToPatient')}
            rows={3}
            value={reply}
            onChange={(e) => setReply(e.target.value)}
            placeholder={t('ft_responsePlaceholder')}
            className="w-full rounded-lg border border-slate-300 p-2 text-sm focus:border-sky-600 focus:outline-none"
          />
          <div className="flex gap-2">
            <Button size="sm" variant="secondary" disabled={reply.trim().length < 2} onClick={() => respond('acknowledged')}>
              {t('ft_sendKeepMonitoring')}
            </Button>
            <Button size="sm" variant="outline" disabled={reply.trim().length < 2} onClick={() => respond('resolved')}>
              {t('ft_sendClose')}
            </Button>
          </div>
        </div>
      )}
      {panel === 'followup' && (
        <div className="mt-3 border-t border-slate-100 pt-3">
          <FollowUpForm
            patientId={alert.patient_id}
            symptomLogId={alert.id}
            onDone={(m) => {
              setPanel('none');
              onMsg(m);
            }}
            onCancel={() => setPanel('none')}
          />
        </div>
      )}
    </Card>
  );
};

export const SymptomAlerts: React.FC = () => {
  const { t } = useAccessibility();
  const [includeClosed, setIncludeClosed] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const { data: alerts = [], isLoading } = useQuery<SymptomLog[]>({
    queryKey: ['symptom-alerts', includeClosed],
    queryFn: async () => (await api.get('/doctors/me/symptom-alerts', { params: { include_closed: includeClosed } })).data,
    refetchInterval: 60_000,
  });

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-2">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">{t('symptomAlerts')}</h1>
          <p className="text-sm text-slate-600">{t('ft_alertsIntro')}</p>
        </div>
        <label className="flex items-center gap-2 text-xs text-slate-700">
          <input type="checkbox" checked={includeClosed} onChange={(e) => setIncludeClosed(e.target.checked)} />
          {t('ft_showReviewed')}
        </label>
      </div>
      {msg && (
        <Alert tone="info">
          <div className="flex items-center justify-between gap-2">
            <span>{msg}</span>
            <button className="text-xs font-semibold underline" onClick={() => setMsg(null)}>
              {t('ft_dismiss')}
            </button>
          </div>
        </Alert>
      )}
      {isLoading && <p className="text-sm text-slate-500">{t('ft_loading')}</p>}
      {!isLoading && alerts.length === 0 && <Alert tone="success">{t('ft_noOpenAlerts')}</Alert>}
      {alerts.map((a) => (
        <AlertRow key={a.id} alert={a} onMsg={setMsg} />
      ))}
    </div>
  );
};

/** Compact symptom + adherence panel for the doctor's active patient. */
export const PatientMonitoringCard: React.FC<{ patientId: string }> = ({ patientId }) => {
  const { t, language } = useAccessibility();
  const { data: symptoms = [] } = useQuery<SymptomLog[]>({
    queryKey: ['doctor-patient-symptoms', patientId],
    queryFn: async () => (await api.get(`/patients/${patientId}/symptoms`)).data,
  });
  const { data: adherence } = useQuery<Adherence>({
    queryKey: ['doctor-adherence', patientId],
    queryFn: async () => (await api.get(`/patients/${patientId}/adherence`, { params: { days: 7 } })).data,
  });
  return (
    <Card>
      <h2 className="mb-3 text-base font-semibold text-slate-900">{t('ft_homeMonitoring')}</h2>
      <div className="mb-3 flex flex-wrap gap-4 text-xs">
        <div>
          <p className="uppercase tracking-wide text-slate-500">{t('ft_adherence7dMeds')}</p>
          <p className={`text-xl font-semibold ${adherence?.overall_percent != null && adherence.overall_percent < 70 ? 'text-rose-700' : 'text-slate-900'}`}>
            {adherence?.overall_percent != null ? `${adherence.overall_percent}%` : '—'}
          </p>
        </div>
        <div>
          <p className="uppercase tracking-wide text-slate-500">{t('ft_openSymptomReports')}</p>
          <p className="text-xl font-semibold text-slate-900">{symptoms.filter((s) => s.status === 'open').length}</p>
        </div>
      </div>
      {adherence && adherence.items.length > 0 && (
        <ul className="mb-3 space-y-1 text-xs text-slate-700">
          {adherence.items.map((i) => (
            <li key={i.prescription_item_id} className="flex justify-between border-b border-slate-100 py-1">
              <span>
                {i.medication_name} {i.dosage}
              </span>
              <span>
                {t('ft_dosesCount', { taken: i.taken, expected: i.expected })} {i.percent != null && `(${i.percent}%)`}
              </span>
            </li>
          ))}
        </ul>
      )}
      <p className="mb-1 text-xs font-semibold uppercase text-slate-500">{t('ft_recentSymptoms')}</p>
      <ul className="max-h-48 space-y-1.5 overflow-y-auto text-xs">
        {symptoms.slice(0, 8).map((s) => (
          <li key={s.id} className="flex items-center justify-between gap-2 border-b border-slate-100 py-1">
            <span>
              <strong>{s.symptom}</strong> {s.severity}/10 • {new Date(s.created_at).toLocaleDateString(dateLocale(language))}
            </span>
            <TriageBadge level={s.triage_level} />
          </li>
        ))}
        {symptoms.length === 0 && <li className="text-slate-500">{t('ft_noSymptoms')}</li>}
      </ul>
    </Card>
  );
};
