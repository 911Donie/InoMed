import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { ArrowRight, Calendar, CalendarClock, CalendarPlus, Check, Inbox, MapPin, Settings2, Video, X } from 'lucide-react';
import { api } from '../services/api';
import { useAccessibility } from '../contexts/AccessibilityContext';
import { Alert, Badge, Button, Card, EmptyState, PageHeader, SectionTitle, fieldClass } from '../components/ui/Primitives';
import { AppointmentRequest, AppointmentRow } from '../types/api';
import { AppointmentMeta, apiError, dateLocale } from './common';
import { DaySchedule, slotText, useMySchedule } from './DaySchedule';
import { AttachMeetLink, FollowUpForm } from './DoctorFeatures';

export const useDoctorRequests = () =>
  useQuery<AppointmentRequest[]>({
    queryKey: ['doctor-appointment-requests'],
    queryFn: async () => (await api.get('/appointment-requests', { params: { status: 'pending' } })).data,
    refetchInterval: 30_000,
  });

const RequestCard: React.FC<{ r: AppointmentRequest; onDone: (msg: string) => void }> = ({ r, onDone }) => {
  const { t, language } = useAccessibility();
  const locale = dateLocale(language);
  const qc = useQueryClient();
  const [declining, setDeclining] = useState(false);
  const [reason, setReason] = useState('');
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const act = async (action: 'accept' | 'decline') => {
    setBusy(true);
    setErr(null);
    try {
      await api.post(`/appointment-requests/${r.id}/${action}`, action === 'decline' ? { reason: reason.trim() || undefined } : undefined);
      qc.invalidateQueries({ queryKey: ['doctor-appointment-requests'] });
      qc.invalidateQueries({ queryKey: ['doctor-appointments'] });
      qc.invalidateQueries({ queryKey: ['my-schedule'] });
      onDone(t(action === 'accept' ? 'da_accepted' : 'da_declined'));
    } catch (e) {
      setErr(apiError(e, t('ft_fuScheduleFailed')));
    } finally {
      setBusy(false);
    }
  };

  return (
    <li className="rounded-xl border border-amber-200/70 bg-amber-50/30 p-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 text-sm">
          <p className="text-slate-900">
            <span className="font-semibold">{r.patient_name}</span> <span className="text-slate-600">{t(r.kind === 'reschedule' ? 'da_wants_move' : 'da_wants_follow_up')}</span>
          </p>
          {r.kind === 'reschedule' && r.appointment ? (
            <p className="mt-1 flex flex-wrap items-center gap-1.5 text-xs text-slate-600">
              <span className="line-through decoration-slate-400">{slotText(r.appointment.scheduled_start, r.appointment.scheduled_end, locale)}</span>
              <ArrowRight className="h-3 w-3" />
              <span className="font-semibold text-slate-900">{slotText(r.requested_start, r.requested_end, locale)}</span>
            </p>
          ) : (
            <p className="mt-1 text-xs font-semibold text-slate-900">{slotText(r.requested_start, r.requested_end, locale)}</p>
          )}
          <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
            <Badge tone={r.appointment_type === 'teleconsultation' ? 'blue' : 'neutral'}>
              {r.appointment_type === 'teleconsultation' ? <Video className="h-3 w-3" /> : <MapPin className="h-3 w-3" />}
              {t(r.appointment_type === 'teleconsultation' ? 'ap_mode_video' : 'ap_mode_in_person')}
            </Badge>
            {r.reason && <span className="text-xs text-slate-500">“{r.reason}”</span>}
          </div>
        </div>
        {!declining && (
          <div className="flex gap-2">
            <Button size="sm" onClick={() => act('accept')} disabled={busy}>
              <Check className="h-3.5 w-3.5" /> {t('da_accept')}
            </Button>
            <Button size="sm" variant="outline" onClick={() => setDeclining(true)} disabled={busy}>
              <X className="h-3.5 w-3.5" /> {t('da_decline')}
            </Button>
          </div>
        )}
      </div>
      {declining && (
        <div className="mt-3 space-y-2">
          <label className="block space-y-1 text-xs font-medium text-slate-600">
            {t('da_decline_reason')}
            <input className={fieldClass} value={reason} maxLength={300} placeholder={t('da_decline_ph')} onChange={(e) => setReason(e.target.value)} />
          </label>
          <div className="flex gap-2">
            <Button size="sm" variant="danger" onClick={() => act('decline')} disabled={busy}>
              {t('da_decline')}
            </Button>
            <Button size="sm" variant="ghost" onClick={() => setDeclining(false)}>
              {t('ft_cancel')}
            </Button>
          </div>
        </div>
      )}
      {err && (
        <div className="mt-2">
          <Alert tone="danger">{err}</Alert>
        </div>
      )}
    </li>
  );
};

export const DoctorAppointments: React.FC<{
  appointments: AppointmentRow[];
  activePatientId?: string | null;
  activePatientName?: string;
  onFeedback: (msg: string) => void;
  label: (prefix: string, v: string) => string;
}> = ({ appointments, activePatientId, activePatientName, onFeedback, label }) => {
  const { t, language } = useAccessibility();
  const locale = dateLocale(language);
  const qc = useQueryClient();
  const { data: requests = [] } = useDoctorRequests();
  const schedule = useMySchedule(14);
  const [showFollowUp, setShowFollowUp] = useState(false);

  const sorted = [...appointments].sort((a, b) => {
    const up = (x: AppointmentRow) => (x.status === 'scheduled' && new Date(x.scheduled_end).getTime() > Date.now() ? 0 : 1);
    return up(a) - up(b) || (up(a) === 0 ? +new Date(a.scheduled_start) - +new Date(b.scheduled_start) : +new Date(b.scheduled_start) - +new Date(a.scheduled_start));
  });

  return (
    <div className="space-y-6">
      <PageHeader
        icon={<Calendar />}
        title={t('appointments')}
        actions={
          activePatientId && !showFollowUp ? (
            <Button onClick={() => setShowFollowUp(true)}>
              <CalendarPlus className="h-4 w-4" /> {t('dr_schedule_followup')}
            </Button>
          ) : undefined
        }
      />

      {showFollowUp && activePatientId && (
        <Card>
          <SectionTitle hint={t('dr_followup_desc', { name: activePatientName || t('dr_the_active_patient') })}>{t('followUp')}</SectionTitle>
          <FollowUpForm
            patientId={activePatientId}
            patientName={activePatientName}
            onDone={(m) => {
              onFeedback(m);
              setShowFollowUp(false);
              qc.invalidateQueries({ queryKey: ['doctor-appointments'] });
            }}
            onCancel={() => setShowFollowUp(false)}
          />
        </Card>
      )}

      <Card>
        <SectionTitle right={requests.length > 0 ? <Badge tone="amber">{requests.length}</Badge> : undefined}>{t('da_requests_title')}</SectionTitle>
        {requests.length === 0 ? (
          <EmptyState icon={<Inbox />} title={t('da_none_pending')} />
        ) : (
          <ul className="space-y-3">
            {requests.map((r) => (
              <RequestCard key={r.id} r={r} onDone={onFeedback} />
            ))}
          </ul>
        )}
      </Card>

      <Card>
        <SectionTitle
          right={
            <Link to="/doctor/availability" className="inline-flex items-center gap-1.5 text-xs font-medium text-sky-700 hover:underline">
              <Settings2 className="h-3.5 w-3.5" /> {t('wh_title')}
            </Link>
          }
        >
          {t('da_schedule_title')}
        </SectionTitle>
        {schedule.data && !schedule.data.has_schedule ? (
          <EmptyState
            icon={<CalendarClock />}
            title={t('sc_no_hours')}
            action={
              <Link to="/doctor/availability" className="inline-flex h-8 items-center rounded-lg bg-sky-700 px-3 text-xs font-medium text-white hover:bg-sky-800">
                {t('da_set_hours')}
              </Link>
            }
          />
        ) : (
          <DaySchedule days={schedule.data?.days} loading={schedule.isLoading} doctorView />
        )}
      </Card>

      <Card>
        <SectionTitle>{t('da_all_visits')}</SectionTitle>
        {sorted.length === 0 ? (
          <EmptyState icon={<CalendarClock />} title={t('dr_no_appts')} />
        ) : (
          <ul className="divide-y divide-slate-100">
            {sorted.map((a) => (
              <li key={a.id} className="flex flex-wrap items-start justify-between gap-2 py-3 first:pt-0 last:pb-0 text-sm">
                <div className="min-w-0 flex-1">
                  <p className="font-semibold text-slate-900">{a.patient_name}</p>
                  <p className="text-xs text-slate-600">
                    {slotText(a.scheduled_start, a.scheduled_end, locale)} · {label('dr_appt_type_', a.appointment_type)} · {a.reason}
                  </p>
                  <AppointmentMeta appt={a} />
                  {a.status === 'scheduled' && a.appointment_type === 'teleconsultation' && (
                    <div className="mt-2">
                      <AttachMeetLink appt={a} onDone={onFeedback} />
                    </div>
                  )}
                </div>
                <div className="flex items-center gap-2">
                  <Badge tone={a.status === 'completed' ? 'green' : a.status === 'cancelled' ? 'red' : 'blue'}>{label('dr_appt_status_', a.status)}</Badge>
                  {a.status === 'scheduled' && (
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={async () => {
                        await api.patch(`/appointments/${a.id}`, { status: 'completed' });
                        qc.invalidateQueries({ queryKey: ['doctor-appointments'] });
                        qc.invalidateQueries({ queryKey: ['my-schedule'] });
                      }}
                    >
                      {t('dr_mark_completed')}
                    </Button>
                  )}
                </div>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </div>
  );
};
