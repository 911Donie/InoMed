import React, { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { clsx } from 'clsx';
import { ArrowRight, Calendar, CalendarClock, CalendarPlus, History, MapPin, RefreshCw, Send, UserPlus, Video, X } from 'lucide-react';
import { api } from '../services/api';
import { useAccessibility } from '../contexts/AccessibilityContext';
import { Alert, Badge, Button, Card, EmptyState, PageHeader, SectionTitle, fieldClass } from '../components/ui/Primitives';
import { AppointmentRequest, AppointmentRow, DoctorCard, ScheduleSlot } from '../types/api';
import { AppointmentMeta, apiError, dateLocale, drName } from './common';
import { DaySchedule, slotText, useDoctorCalendar } from './DaySchedule';

const tz = () => new Date().getTimezoneOffset();

const STATUS_TONE: Record<string, 'amber' | 'green' | 'red' | 'neutral'> = {
  pending: 'amber',
  accepted: 'green',
  declined: 'red',
  cancelled: 'neutral',
};

const useMyRequests = () =>
  useQuery<AppointmentRequest[]>({
    queryKey: ['appointment-requests'],
    queryFn: async () => (await api.get('/appointment-requests')).data,
    refetchInterval: 30_000,
  });

/** Pick a free slot in the doctor's day schedule and send a follow-up or move request. */
const SlotRequestForm: React.FC<{
  doctorId: string;
  kind: 'follow_up' | 'reschedule';
  appointmentId?: string;
  allowVideo?: boolean;
  onDone: (msg: string) => void;
  onCancel?: () => void;
}> = ({ doctorId, kind, appointmentId, allowVideo, onDone, onCancel }) => {
  const { t, language } = useAccessibility();
  const locale = dateLocale(language);
  const qc = useQueryClient();
  const cal = useDoctorCalendar(doctorId, 14);
  const [slot, setSlot] = useState<ScheduleSlot | null>(null);
  const [mode, setMode] = useState<'in_person' | 'teleconsultation'>('in_person');
  const [reason, setReason] = useState('');
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => setSlot(null), [doctorId]);

  const send = async () => {
    if (!slot) {
      setErr(t('ap_pick_slot_first'));
      return;
    }
    setErr(null);
    setBusy(true);
    try {
      await api.post('/appointment-requests', {
        kind,
        doctor_id: kind === 'follow_up' ? doctorId : undefined,
        appointment_id: appointmentId,
        scheduled_start: slot.start,
        appointment_type: mode,
        reason: reason.trim() || undefined,
        tz_offset_minutes: tz(),
      });
      setSlot(null);
      setReason('');
      qc.invalidateQueries({ queryKey: ['appointment-requests'] });
      qc.invalidateQueries({ queryKey: ['doctor-calendar', doctorId] });
      onDone(t('ap_request_sent'));
    } catch (e) {
      setErr(apiError(e, t('pt_appt_book_failed')));
      cal.refetch();
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-4">
      {cal.data && !cal.data.has_schedule ? (
        <Alert tone="info">{t('sc_no_hours')}</Alert>
      ) : (
        <DaySchedule days={cal.data?.days} loading={cal.isLoading} selectable selectedStart={slot?.start} onSelect={setSlot} />
      )}

      {kind === 'follow_up' && (
        <div className="grid gap-3 sm:grid-cols-2">
          <div className="space-y-1">
            <span className="block text-xs font-medium text-slate-600">{t('ap_mode')}</span>
            <div className="inline-flex rounded-lg bg-slate-100 p-0.5">
              {(['in_person', 'teleconsultation'] as const).map((m) => (
                <button
                  key={m}
                  type="button"
                  disabled={m === 'teleconsultation' && !allowVideo}
                  onClick={() => setMode(m)}
                  className={clsx(
                    'inline-flex items-center gap-1.5 whitespace-nowrap rounded-md px-3 py-1.5 text-xs font-medium transition-colors disabled:opacity-40',
                    mode === m ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-500 hover:text-slate-700'
                  )}
                >
                  {m === 'in_person' ? <MapPin className="h-3.5 w-3.5" /> : <Video className="h-3.5 w-3.5" />}
                  {t(m === 'in_person' ? 'ap_mode_in_person' : 'ap_mode_video')}
                </button>
              ))}
            </div>
          </div>
          <label className="space-y-1 text-xs font-medium text-slate-600">
            {t('ap_reason')}
            <input className={fieldClass} value={reason} maxLength={500} placeholder={t('ap_reason_ph')} onChange={(e) => setReason(e.target.value)} />
          </label>
        </div>
      )}

      {err && <Alert tone="danger">{err}</Alert>}
      <div className="flex flex-wrap items-center gap-2">
        <Button onClick={send} disabled={busy || !slot}>
          <Send className="h-4 w-4" /> {kind === 'follow_up' ? t('ap_send_request') : t('ap_send_move')}
        </Button>
        {slot && <span className="text-xs text-slate-600">{t('sc_selected', { time: slotText(slot.start, slot.end, locale) })}</span>}
        {onCancel && (
          <Button variant="ghost" size="sm" onClick={onCancel}>
            {t('ft_cancel')}
          </Button>
        )}
      </div>
    </div>
  );
};

export const PatientAppointments: React.FC<{
  appointments: AppointmentRow[];
  careTeam: DoctorCard[];
  top?: React.ReactNode;
  onFeedback: (msg: string) => void;
}> = ({ appointments, careTeam, top, onFeedback }) => {
  const { t, language } = useAccessibility();
  const locale = dateLocale(language);
  const qc = useQueryClient();
  const { data: requests = [] } = useMyRequests();
  const [moving, setMoving] = useState<string | null>(null);
  const [doctorId, setDoctorId] = useState<string>('');
  const [showPast, setShowPast] = useState(false);

  useEffect(() => {
    if (!doctorId && careTeam[0]) setDoctorId(careTeam[0].id);
  }, [careTeam, doctorId]);

  const now = Date.now();
  const upcoming = useMemo(
    () =>
      appointments
        .filter((a) => a.status === 'scheduled' && new Date(a.scheduled_end).getTime() > now)
        .sort((a, b) => +new Date(a.scheduled_start) - +new Date(b.scheduled_start)),
    [appointments, now]
  );
  const past = appointments.filter((a) => !upcoming.includes(a));
  const pendingMove = (apptId: string) => requests.find((r) => r.kind === 'reschedule' && r.status === 'pending' && r.appointment?.id === apptId);
  const doctor = careTeam.find((d) => d.id === doctorId);

  const refresh = () => {
    qc.invalidateQueries({ queryKey: ['appointments'] });
    qc.invalidateQueries({ queryKey: ['appointment-requests'] });
  };

  return (
    <div className="space-y-6">
      <PageHeader icon={<Calendar />} title={t('appointments')} subtitle={t('ap_request_body')} />
      {top}

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
        <div className="space-y-6">
          <Card>
            <SectionTitle right={<Badge tone="blue">{upcoming.length}</Badge>}>{t('ap_upcoming')}</SectionTitle>
            {upcoming.length === 0 ? (
              <EmptyState icon={<CalendarClock />} title={t('ap_none_upcoming')} />
            ) : (
              <ul className="space-y-3">
                {upcoming.map((a) => {
                  const move = pendingMove(a.id);
                  const start = new Date(a.scheduled_start);
                  return (
                    <li key={a.id} className="rounded-xl border border-slate-200/80 p-4 transition-shadow hover:shadow-md">
                      <div className="flex gap-4">
                        <div className="flex w-14 shrink-0 flex-col items-center rounded-lg bg-sky-50 py-1.5 text-sky-800 ring-1 ring-inset ring-sky-100">
                          <span className="text-[10px] font-medium uppercase">{start.toLocaleDateString(locale, { month: 'short' })}</span>
                          <span className="font-display text-xl font-semibold leading-none">{start.getDate()}</span>
                          <span className="text-[10px]">{start.toLocaleDateString(locale, { weekday: 'short' })}</span>
                        </div>
                        <div className="min-w-0 flex-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <p className="font-semibold text-slate-900">{drName(a.doctor_name)}</p>
                            <Badge tone={a.appointment_type === 'teleconsultation' ? 'blue' : 'neutral'}>
                              {a.appointment_type === 'teleconsultation' ? <Video className="h-3 w-3" /> : <MapPin className="h-3 w-3" />}
                              {t(a.appointment_type === 'teleconsultation' ? 'ap_mode_video' : 'ap_mode_in_person')}
                            </Badge>
                          </div>
                          <p className="text-sm text-slate-600">{slotText(a.scheduled_start, a.scheduled_end, locale)}</p>
                          {a.reason && <p className="mt-0.5 text-xs text-slate-500">{a.reason}</p>}
                          <AppointmentMeta appt={a} />
                          {move ? (
                            <p className="mt-2 inline-flex items-center gap-1.5 rounded-full bg-amber-50 px-2.5 py-1 text-xs text-amber-800 ring-1 ring-inset ring-amber-200/70">
                              <RefreshCw className="h-3 w-3" /> {t('ap_waiting_move', { time: slotText(move.requested_start, move.requested_end, locale) })}
                            </p>
                          ) : (
                            moving !== a.id && (
                              <div className="mt-2 flex flex-wrap gap-2">
                                <Button size="sm" variant="soft" onClick={() => setMoving(a.id)}>
                                  <RefreshCw className="h-3.5 w-3.5" /> {t('ap_cant_make_it')}
                                </Button>
                                <Button
                                  size="sm"
                                  variant="ghost"
                                  onClick={async () => {
                                    if (!window.confirm(t('ap_cancel_confirm'))) return;
                                    await api.patch(`/appointments/${a.id}`, { status: 'cancelled', cancellation_reason: 'Patient cancelled' });
                                    refresh();
                                  }}
                                >
                                  <X className="h-3.5 w-3.5" /> {t('ap_cancel_visit')}
                                </Button>
                              </div>
                            )
                          )}
                        </div>
                      </div>
                      {moving === a.id && (
                        <div className="mt-4 rounded-xl border border-sky-100 bg-sky-50/40 p-4">
                          <p className="mb-1 text-sm font-semibold text-slate-900">{t('ap_move_title')}</p>
                          <p className="mb-3 text-xs text-slate-600">{t('ap_move_body', { doctor: drName(a.doctor_name) })}</p>
                          <SlotRequestForm
                            doctorId={a.doctor_id}
                            kind="reschedule"
                            appointmentId={a.id}
                            onCancel={() => setMoving(null)}
                            onDone={(m) => {
                              setMoving(null);
                              onFeedback(m);
                            }}
                          />
                        </div>
                      )}
                    </li>
                  );
                })}
              </ul>
            )}
          </Card>

          {requests.length > 0 && (
            <Card>
              <SectionTitle>{t('ap_my_requests')}</SectionTitle>
              <ul className="divide-y divide-slate-100">
                {requests.slice(0, 10).map((r) => (
                  <li key={r.id} className="flex flex-wrap items-start justify-between gap-2 py-3 first:pt-0 last:pb-0">
                    <div className="min-w-0 text-sm">
                      <p className="font-medium text-slate-900">
                        {t(`ap_kind_${r.kind}`)} · {drName(r.doctor_name)}
                      </p>
                      <p className="text-xs text-slate-600">
                        {r.kind === 'reschedule' && r.appointment ? (
                          <span className="inline-flex flex-wrap items-center gap-1">
                            {slotText(r.appointment.scheduled_start, undefined, locale)} <ArrowRight className="h-3 w-3" /> {slotText(r.requested_start, r.requested_end, locale)}
                          </span>
                        ) : (
                          slotText(r.requested_start, r.requested_end, locale)
                        )}
                      </p>
                      {r.doctor_response && <p className="mt-0.5 text-xs italic text-slate-500">{t('ap_doctor_said', { msg: r.doctor_response })}</p>}
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge tone={STATUS_TONE[r.status]}>{t(`ap_status_${r.status}`)}</Badge>
                      {r.status === 'pending' && (
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={async () => {
                            await api.post(`/appointment-requests/${r.id}/cancel`);
                            refresh();
                            qc.invalidateQueries({ queryKey: ['doctor-calendar'] });
                          }}
                        >
                          {t('ap_cancel_request')}
                        </Button>
                      )}
                    </div>
                  </li>
                ))}
              </ul>
            </Card>
          )}

          {past.length > 0 && (
            <Card>
              <button type="button" className="flex w-full items-center justify-between text-left" onClick={() => setShowPast(!showPast)}>
                <span className="flex items-center gap-2 text-[15px] font-semibold text-slate-900">
                  <History className="h-4 w-4 text-slate-400" /> {t('ap_past')}
                </span>
                <Badge>{past.length}</Badge>
              </button>
              {showPast && (
                <ul className="mt-3 divide-y divide-slate-100">
                  {past.map((a) => (
                    <li key={a.id} className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-sm">
                      <div>
                        <p className="font-medium text-slate-800">{drName(a.doctor_name)}</p>
                        <p className="text-xs text-slate-500">
                          {slotText(a.scheduled_start, a.scheduled_end, locale)} · {a.reason}
                        </p>
                      </div>
                      <Badge tone={a.status === 'completed' ? 'green' : a.status === 'cancelled' ? 'red' : 'neutral'}>{t(`pt_appt_status_${a.status}`)}</Badge>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          )}
        </div>

        <div>
          <Card className="lg:sticky lg:top-20">
            <SectionTitle hint={t('ap_request_body')} right={<CalendarPlus className="h-4 w-4 text-slate-400" />}>
              {t('ap_request_title')}
            </SectionTitle>
            {careTeam.length === 0 ? (
              <div className="space-y-3">
                <Alert tone="info">{t('cr_book_needs_doctor')}</Alert>
                <Link to="/patient/find-doctor" className="inline-flex h-10 items-center gap-2 rounded-lg bg-sky-700 px-4 text-sm font-medium text-white shadow-sm hover:bg-sky-800">
                  <UserPlus className="h-4 w-4" /> {t('nav_find_doctor')}
                </Link>
              </div>
            ) : (
              <div className="space-y-4">
                {careTeam.length > 1 && (
                  <label className="block space-y-1 text-xs font-medium text-slate-600">
                    {t('ap_doctor')}
                    <select className={fieldClass} value={doctorId} onChange={(e) => setDoctorId(e.target.value)}>
                      {careTeam.map((d) => (
                        <option key={d.id} value={d.id}>
                          {drName(d.full_name)} — {d.specialisation}
                        </option>
                      ))}
                    </select>
                  </label>
                )}
                {doctor && (
                  <div className="flex items-center gap-3 rounded-lg bg-slate-50 px-3 py-2">
                    <div className="flex h-8 w-8 items-center justify-center rounded-full bg-sky-100 text-xs font-semibold text-sky-800">
                      {doctor.full_name.replace(/^(demo\s+)?dr\.?\s*/i, '').charAt(0)}
                    </div>
                    <div className="min-w-0 text-xs">
                      <p className="truncate font-semibold text-slate-900">{drName(doctor.full_name)}</p>
                      <p className="truncate text-slate-500">{doctor.specialisation}</p>
                    </div>
                  </div>
                )}
                {doctorId && (
                  <SlotRequestForm doctorId={doctorId} kind="follow_up" allowVideo={!!doctor?.teleconsultation_enabled} onDone={onFeedback} />
                )}
              </div>
            )}
          </Card>
        </div>
      </div>
    </div>
  );
};
