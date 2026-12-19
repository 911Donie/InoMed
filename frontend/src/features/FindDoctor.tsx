import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Award, Building2, CalendarClock, CheckCircle2, Clock, MapPin, Search, Stethoscope, XCircle } from 'lucide-react';
import { useAccessibility } from '../contexts/AccessibilityContext';
import { api } from '../services/api';
import { CareRequest, DirectoryDoctor, MyCare } from '../types/api';
import { Alert, Badge, Button, Card, Input, Select } from '../components/ui/Primitives';
import { apiError, dateLocale, drName } from './common';

type Directory = { need_areas: { area: string; label: string }[]; doctors: DirectoryDoctor[] };

const statusTone = { pending: 'amber', accepted: 'green', declined: 'red', cancelled: 'neutral' } as const;

/** Status card for the newest request: waiting / declined / accepted with the first in-person visit. */
export const RequestStatusCard: React.FC<{ req: CareRequest; onChanged: () => void }> = ({ req, onChanged }) => {
  const { t, language } = useAccessibility();
  const locale = dateLocale(language);
  const name = drName(req.doctor?.full_name);
  const [err, setErr] = useState<string | null>(null);

  if (req.status === 'pending') {
    return (
      <Card className="border-amber-200 bg-amber-50/50">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="flex items-start gap-3">
            <Clock className="mt-0.5 h-5 w-5 text-amber-700" />
            <div>
              <p className="font-semibold text-slate-900">{t('cr_pending_title', { name })}</p>
              <p className="text-xs text-slate-600">{req.doctor?.specialisation}</p>
              <p className="mt-1 text-xs text-slate-600">{t('cr_pending_body', { date: new Date(req.created_at).toLocaleString(locale, { dateStyle: 'medium', timeStyle: 'short' }) })}</p>
              <p className="mt-2 text-xs text-slate-700"><strong>{t('dq_need')}:</strong> {req.consultation_need}</p>
            </div>
          </div>
          <Button
            size="sm"
            variant="outline"
            onClick={async () => {
              try {
                await api.post(`/care-requests/${req.id}/cancel`);
                onChanged();
              } catch (e) {
                setErr(apiError(e, 'Could not cancel'));
              }
            }}
          >
            {t('cr_cancel_request')}
          </Button>
        </div>
        {err && <div className="mt-2"><Alert tone="danger">{err}</Alert></div>}
      </Card>
    );
  }
  if (req.status === 'declined') {
    return (
      <Alert tone="warning" title={t('cr_declined_title', { name })}>
        {req.doctor_response && <p className="mb-1">{t('cr_reason')}: {req.doctor_response}</p>}
        <p>{t('cr_declined_body')}</p>
      </Alert>
    );
  }
  if (req.status === 'accepted') {
    const appt = req.first_appointment;
    return (
      <Card className="border-emerald-200 bg-emerald-50/40">
        <div className="flex items-start gap-3">
          <CheckCircle2 className="mt-0.5 h-5 w-5 text-emerald-700" />
          <div className="min-w-0 flex-1">
            <p className="font-semibold text-slate-900">{t('cr_accepted_title', { name })}</p>
            <p className="text-xs text-slate-600">{req.doctor?.specialisation}</p>
            {appt && (
              <div className="mt-3 rounded-lg border border-emerald-200 bg-white p-3 text-sm">
                <p className="mb-1.5 text-xs font-semibold uppercase tracking-wide text-emerald-800">{t('cr_first_visit')}</p>
                <p className="flex items-center gap-2 text-slate-800">
                  <CalendarClock className="h-4 w-4 text-slate-500" />
                  <span>{new Date(appt.scheduled_start).toLocaleString(locale, { weekday: 'long', day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' })}</span>
                </p>
                {req.visit_location && (
                  <p className="mt-1 flex items-center gap-2 text-slate-800">
                    <MapPin className="h-4 w-4 text-slate-500" />
                    <span>{req.visit_location}</span>
                  </p>
                )}
                {req.visit_instructions && <p className="mt-1.5 text-xs text-slate-600"><strong>{t('cr_bring')}:</strong> {req.visit_instructions}</p>}
              </div>
            )}
          </div>
        </div>
      </Card>
    );
  }
  return null;
};

export const FindDoctor: React.FC<{ onboarding?: boolean }> = ({ onboarding }) => {
  const { t, language } = useAccessibility();
  const qc = useQueryClient();
  const [need, setNeed] = useState('');
  const [symptoms, setSymptoms] = useState('');
  const [searched, setSearched] = useState('');
  const [dob, setDob] = useState('');
  const [sex, setSex] = useState('');
  const [confirming, setConfirming] = useState<DirectoryDoctor | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);
  const [sending, setSending] = useState(false);

  const { data: care } = useQuery<MyCare>({
    queryKey: ['my-care'],
    queryFn: async () => (await api.get('/care/me')).data,
  });

  const { data: directory, isFetching } = useQuery<Directory>({
    queryKey: ['doctor-directory', searched],
    queryFn: async () => (await api.get('/doctors/directory', { params: searched ? { need: searched } : {} })).data,
  });

  const refresh = () => {
    qc.invalidateQueries({ queryKey: ['my-care'] });
    qc.invalidateQueries({ queryKey: ['doctor-directory'] });
  };

  const needsProfile = care && (!care.profile.date_of_birth || !care.profile.biological_sex || care.profile.biological_sex === 'unknown');
  const pending = care?.requests.find((r) => r.status === 'pending');
  const latest = care?.requests[0];
  const topScore = directory?.doctors[0]?.match_score ?? 0;

  const send = async (doc: DirectoryDoctor) => {
    setError(null);
    setInfo(null);
    if (need.trim().length < 3) {
      setError(t('cr_need_required'));
      setConfirming(null);
      return;
    }
    setSending(true);
    try {
      await api.post('/care-requests', {
        doctor_id: doc.id,
        consultation_need: need.trim(),
        preliminary_symptoms: symptoms.trim() || null,
        date_of_birth: dob || null,
        biological_sex: sex || null,
      });
      setInfo(t('cr_request_sent'));
      setConfirming(null);
      refresh();
    } catch (e) {
      setError(apiError(e, 'Could not send the request'));
    } finally {
      setSending(false);
    }
  };

  return (
    <div className="space-y-5">
      {onboarding && (
        <div className="relative overflow-hidden rounded-xl border border-sky-200 bg-gradient-to-br from-sky-800 to-teal-700 p-6 text-white">
          <Stethoscope className="absolute -right-4 -top-4 h-32 w-32 text-white/10" />
          <h1 className="text-xl font-semibold">{t('cr_hero_title')}</h1>
          <p className="mt-1 max-w-2xl text-sm text-sky-50">{t('cr_hero_body')}</p>
        </div>
      )}

      {care && care.care_team.length > 0 && (
        <Card>
          <h2 className="mb-2 text-sm font-semibold text-slate-900">{t('cr_your_doctors')}</h2>
          <div className="flex flex-wrap gap-2">
            {care.care_team.map((d) => (
              <span key={d.id} className="inline-flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-1.5 text-sm">
                <CheckCircle2 className="h-4 w-4 text-emerald-700" />
                <span className="font-medium text-slate-900">{drName(d.full_name)}</span>
                <span className="text-xs text-slate-600">{d.specialisation}</span>
              </span>
            ))}
          </div>
        </Card>
      )}

      {latest && latest.status !== 'cancelled' && (latest.status !== 'accepted' || !care?.care_team.length || onboarding) && (
        <RequestStatusCard req={latest} onChanged={refresh} />
      )}

      {info && <Alert tone="success">{info}</Alert>}
      {error && <Alert tone="danger">{error}</Alert>}

      {!pending && (
        <>
          <Card>
            {!onboarding && care && care.care_team.length > 0 && (
              <h2 className="mb-3 text-sm font-semibold text-slate-900">{t('cr_add_another')}</h2>
            )}
            <form
              className="space-y-3"
              onSubmit={(e) => {
                e.preventDefault();
                setSearched(need.trim());
              }}
            >
              <div className="grid gap-3 lg:grid-cols-2">
                <div className="space-y-1">
                  <label htmlFor="cr-need" className="block text-xs font-medium text-slate-600">{t('cr_need_label')}</label>
                  <textarea
                    id="cr-need"
                    rows={2}
                    maxLength={1000}
                    value={need}
                    onChange={(e) => setNeed(e.target.value)}
                    placeholder={t('cr_need_ph')}
                    className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm focus:border-sky-600 focus:outline-none focus:ring-2 focus:ring-sky-100"
                  />
                </div>
                <div className="space-y-1">
                  <label htmlFor="cr-sym" className="block text-xs font-medium text-slate-600">{t('cr_symptoms_label')}</label>
                  <textarea
                    id="cr-sym"
                    rows={2}
                    maxLength={2000}
                    value={symptoms}
                    onChange={(e) => setSymptoms(e.target.value)}
                    placeholder={t('cr_symptoms_ph')}
                    className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm focus:border-sky-600 focus:outline-none focus:ring-2 focus:ring-sky-100"
                  />
                </div>
              </div>
              {needsProfile && (
                <div className="grid gap-3 rounded-lg border border-slate-200 bg-slate-50 p-3 sm:grid-cols-3">
                  <Input id="cr-dob" label={t('cr_dob')} type="date" max={new Date().toISOString().slice(0, 10)} value={dob} onChange={(e) => setDob(e.target.value)} />
                  <Select id="cr-sex" label={t('cr_sex')} value={sex} onChange={(e) => setSex(e.target.value)}>
                    <option value="">—</option>
                    <option value="female">{t('cr_sex_female')}</option>
                    <option value="male">{t('cr_sex_male')}</option>
                    <option value="other">{t('cr_sex_other')}</option>
                    <option value="unknown">{t('cr_sex_unknown')}</option>
                  </Select>
                  <p className="self-end pb-2 text-xs text-slate-500">{t('cr_profile_hint')}</p>
                </div>
              )}
              <Button type="submit" disabled={isFetching}>
                <Search className="h-4 w-4" /> {t('cr_find_btn')}
              </Button>
            </form>
          </Card>

          <div>
            <p className="mb-2 text-sm font-medium text-slate-700">
              {directory && directory.need_areas.length > 0
                ? t('cr_matches_for', { areas: directory.need_areas.map((a) => a.label).join(', ') })
                : t('cr_all_doctors')}
            </p>
            {directory && directory.doctors.length === 0 && <Alert tone="info">{t('cr_no_doctors')}</Alert>}
            <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
              {directory?.doctors.map((d, i) => {
                const best = searched && i === 0 && d.is_match && d.match_score === topScore;
                const general = d.match_reasons.some((r) => r.area === 'general') && !d.is_match;
                return (
                  <Card
                    key={d.id}
                    className={`flex flex-col ${best ? 'border-sky-400 ring-2 ring-sky-100' : ''}`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="flex items-center gap-3">
                        <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-sky-100 text-sm font-semibold text-sky-800">
                          {d.full_name.replace(/^dr\.?\s*/i, '').split(' ').map((p) => p[0]).slice(0, 2).join('').toUpperCase()}
                        </div>
                        <div className="min-w-0">
                          <p className="truncate font-semibold text-slate-900">{drName(d.full_name)}</p>
                          <p className="truncate text-xs text-sky-800">{d.specialisation}</p>
                        </div>
                      </div>
                      {best ? (
                        <Badge tone="blue"><Award className="mr-1 h-3 w-3" />{t('cr_best_match')}</Badge>
                      ) : d.is_match && searched ? (
                        <Badge tone="green">{t('cr_good_match')}</Badge>
                      ) : general && searched ? (
                        <Badge tone="neutral">{t('cr_general_fit')}</Badge>
                      ) : null}
                    </div>
                    <div className="mt-3 space-y-1 text-xs text-slate-600">
                      <p>{d.qualifications} • {t('cr_years_exp', { n: d.years_of_experience })}</p>
                      <p className="flex items-center gap-1.5">
                        <Building2 className="h-3.5 w-3.5 text-slate-400" />
                        {d.hospital_name || t('cr_independent')}
                        {d.hospital_city ? `, ${d.hospital_city}` : ''}
                      </p>
                      {d.match_reasons.filter((r) => r.matched_words.length).map((r) => (
                        <p key={r.area} className="text-teal-700">✓ {r.label}: “{r.matched_words.join('”, “')}”</p>
                      ))}
                    </div>
                    <div className="mt-auto pt-4">
                      {d.is_my_doctor ? (
                        <Badge tone="green">{t('cr_already_yours')}</Badge>
                      ) : (
                        <>
                          {d.my_request_status === 'declined' && (
                            <p className="mb-2 flex items-center gap-1 text-[11px] text-rose-700">
                              <XCircle className="h-3.5 w-3.5" /> {t('cr_status_declined')}
                            </p>
                          )}
                          <Button className="w-full" variant={best ? 'primary' : 'outline'} onClick={() => setConfirming(d)}>
                            {t('cr_choose_btn')}
                          </Button>
                        </>
                      )}
                    </div>
                  </Card>
                );
              })}
            </div>
          </div>
        </>
      )}

      {care && care.requests.length > 1 && (
        <Card>
          <h2 className="mb-2 text-sm font-semibold text-slate-900">{t('cr_request_history')}</h2>
          <div className="space-y-1.5">
            {care.requests.map((r) => (
              <div key={r.id} className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 py-1.5 text-xs last:border-0">
                <span className="text-slate-800">{drName(r.doctor?.full_name)} — <span className="text-slate-500">{r.consultation_need}</span></span>
                <span className="flex items-center gap-2">
                  <span className="text-slate-400">{new Date(r.created_at).toLocaleDateString(dateLocale(language))}</span>
                  <Badge tone={statusTone[r.status]}>{t(`cr_status_${r.status}`)}</Badge>
                </span>
              </div>
            ))}
          </div>
        </Card>
      )}

      {confirming && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4" role="dialog" aria-modal="true">
          <Card className="w-full max-w-md shadow-lg">
            <h3 className="text-base font-semibold text-slate-900">{t('cr_confirm_title', { name: drName(confirming.full_name) })}</h3>
            <p className="mt-1 text-xs text-slate-600">{confirming.specialisation}</p>
            <div className="mt-3 rounded-lg bg-slate-50 p-3 text-sm">
              <p><strong>{t('dq_need')}:</strong> {need.trim() || '—'}</p>
              {symptoms.trim() && <p className="mt-1"><strong>{t('dq_reported_symptoms')}:</strong> {symptoms.trim()}</p>}
            </div>
            {need.trim().length < 3 && <div className="mt-3"><Alert tone="warning">{t('cr_need_required')}</Alert></div>}
            <p className="mt-3 text-xs text-slate-500">{t('cr_confirm_body')}</p>
            <div className="mt-4 flex justify-end gap-2">
              <Button variant="ghost" onClick={() => setConfirming(null)}>{t('ft_cancel')}</Button>
              <Button disabled={sending || need.trim().length < 3} onClick={() => send(confirming)}>{t('cr_send_request')}</Button>
            </div>
          </Card>
        </div>
      )}
    </div>
  );
};
