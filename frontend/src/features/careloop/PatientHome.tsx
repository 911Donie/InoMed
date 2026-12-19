import React from 'react';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { ArrowRight, MapPin } from 'lucide-react';
import { useAccessibility } from '../../contexts/AccessibilityContext';
import { api } from '../../services/api';
import { MedicationSchedule } from '../../types/api';
import { dateLocale, districtName, drName } from '../common';
import { SideEffectNote } from './CheckIn';
import { MyCareLoop } from './types';

/** The patient's home: one thing to do now, then where each part of the loop stands. */
export const PatientHome: React.FC<{ firstName: string }> = ({ firstName }) => {
  const { t, pick, language } = useAccessibility();
  const { data: loop } = useQuery<MyCareLoop>({ queryKey: ['care-loop-me'], queryFn: async () => (await api.get('/care-loop/me')).data });
  const { data: doses, isLoading: dosesLoading } = useQuery<MedicationSchedule>({ queryKey: ['med-schedule'], queryFn: async () => (await api.get('/medications/schedule')).data });

  if (!loop || dosesLoading) return <p className="text-sm text-slate-600">{t('ly_loading')}</p>;

  const link = loop.side_effects.find((l) => l.status === 'open');
  const dosesLeft = doses ? doses.doses_total - doses.doses_taken : 0;

  const now = dosesLeft > 0
    ? { to: '/patient/medicines', title: t('cl_home_doses', { n: dosesLeft }), body: null, cta: t('cl_home_doses_cta') }
    : { to: '/patient/symptoms', title: t(doses?.doses_total ? 'cl_home_checkin' : 'cl_ci_title'), body: t('cl_home_checkin_body'), cta: t('cl_home_checkin_cta') };

  const date = (iso: string) => new Date(iso).toLocaleDateString(dateLocale(language), { day: 'numeric', month: 'short' });
  const steps = [
    { to: '/patient/medicines', name: t('myMedicines'), state: doses?.doses_total ? t('cl_step_doses_state', { done: doses.doses_taken, total: doses.doses_total }) : t('cl_step_none'), ok: dosesLeft <= 0 },
    { to: '/patient/symptoms', name: t('cl_nav_checkin'), state: loop.last_check_in ? t('cl_step_notice_state', { date: date(loop.last_check_in.at) }) : t('cl_step_notice_empty'), ok: !!loop.last_check_in },
    { to: '/patient/symptoms', name: t('cl_step_act'), state: loop.waiting_for_reply ? t('cl_step_act_waiting', { n: loop.waiting_for_reply }) : t('cl_step_act_ok'), ok: !loop.waiting_for_reply },
  ];

  return (
    <div className="space-y-6">
      <section className="rounded-2xl bg-sky-900 p-6 text-white sm:p-9">
        <p className="text-base text-sky-200">{t('cl_home_hello', { name: firstName })}</p>
        <h1 className="mt-2 max-w-2xl text-3xl font-bold leading-tight sm:text-4xl">{now.title}</h1>
        {now.body && <p className="mt-3 max-w-prose text-base text-sky-100">{now.body}</p>}
        <Link to={now.to} className="mt-6 inline-flex items-center gap-2 rounded-lg bg-amber-300 px-5 py-3 text-base font-semibold text-slate-900 hover:bg-amber-200">
          {now.cta} <ArrowRight className="h-4 w-4" />
        </Link>
      </section>

      <section aria-label={t('cl_grp_between')} className="card-surface grid divide-y divide-slate-200 rounded-xl border border-slate-200 bg-white sm:grid-cols-3 sm:divide-x sm:divide-y-0">
        {steps.map((s) => (
          <Link key={s.name} to={s.to} className="group p-5 hover:bg-sky-50">
            <p className="flex items-center gap-2 font-semibold text-slate-900">
              <span aria-hidden className={`h-2.5 w-2.5 rounded-full ${s.ok ? 'bg-teal-500' : 'bg-amber-400 ring-4 ring-amber-100'}`} />
              {s.name}
            </p>
            <p className="mt-1 text-sm text-slate-600">{s.state}</p>
          </Link>
        ))}
      </section>

      {link && <SideEffectNote link={link} />}

      {loop.last_reply && (
        <section className="card-surface rounded-xl border border-slate-200 bg-white p-5">
          <p className="text-sm text-slate-600">
            {t('cl_home_reply', { doctor: drName(loop.last_reply.doctor), symptom: loop.last_reply.symptom, date: date(loop.last_reply.at) })}
          </p>
          <p className="mt-1 text-lg text-slate-900">{loop.last_reply.text}</p>
        </section>
      )}

      {loop.advisories.map((a) => (
        <section key={a.id} className="rounded-xl bg-amber-100 p-5 text-amber-950">
          <h2 className="flex items-center gap-2 text-lg font-bold">
            <MapPin className="h-5 w-5 shrink-0" /> {t(`cl_adv_${a.syndrome}`, { district: districtName(t, a.district) })}
          </h2>
          <p className="mt-1 text-sm">{t('cl_adv_by', { doctor: drName(a.published_by), guide: pick(a.guide_name) || '' })}</p>
          <ul className="mt-3 list-disc space-y-1 pl-5 text-base">
            {(pick(a.steps) || []).map((s) => <li key={s}>{s}</li>)}
          </ul>
        </section>
      ))}
    </div>
  );
};
