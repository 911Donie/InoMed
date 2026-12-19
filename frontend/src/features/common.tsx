import React from 'react';
import { Video } from 'lucide-react';
import { useAccessibility } from '../contexts/AccessibilityContext';
import { AppointmentRow, TriageLevel } from '../types/api';
import { Badge } from '../components/ui/Primitives';

export const LEVEL_TONE: Record<TriageLevel, 'green' | 'blue' | 'amber' | 'red'> = {
  routine: 'green',
  attention: 'amber',
  urgent: 'red',
  emergency: 'red',
};

export const TriageBadge: React.FC<{ level: TriageLevel }> = ({ level }) => {
  const { t } = useAccessibility();
  return <Badge tone={LEVEL_TONE[level]}>{t(`level_${level}`)}</Badge>;
};

/** Locale for toLocaleString()/toLocaleDateString() matching the UI language. */
export const dateLocale = (language: string): string => (language === 'ta' ? 'ta-IN' : language === 'hi' ? 'hi-IN' : 'en-IN');

/** District in the UI language; districts without a translation stay as recorded. */
export const districtName = (t: (key: string) => string, district: string): string => {
  const name = t(`cl_d_${district}`);
  return name.startsWith('cl_d_') ? district : name;
};

export const apiError = (err: any, fallback: string): string => {
  const detail = err?.response?.data?.detail;
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail) && detail[0]?.msg) return detail.map((d: any) => d.msg).join('; ');
  return fallback;
};

/** Join button / pending note for a teleconsultation, plus priority & follow-up badges. */
export const AppointmentMeta: React.FC<{ appt: AppointmentRow }> = ({ appt }) => {
  const { t } = useAccessibility();
  const isMeet = appt.teleconsultation_link?.startsWith('https://meet.google.com/');
  const active = appt.status === 'scheduled' || appt.status === 'rescheduled';
  return (
    <div className="mt-1.5 flex flex-wrap items-center gap-2">
      {appt.is_follow_up && <Badge tone="blue">{t('followUp')}</Badge>}
      {appt.priority && appt.priority !== 'routine' && (
        <Badge tone={appt.priority === 'urgent' ? 'red' : 'amber'}>{t(`priority_${appt.priority}`)}</Badge>
      )}
      {appt.appointment_type === 'teleconsultation' && active && isMeet && (
        <a
          href={appt.teleconsultation_link!}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-2.5 py-1 text-xs font-semibold text-white hover:bg-emerald-700"
        >
          <Video className="h-3.5 w-3.5" /> {t('joinMeet')}
        </a>
      )}
      {appt.appointment_type === 'teleconsultation' && active && !isMeet && (
        <span className="text-xs italic text-slate-500">{t('meetPending')}</span>
      )}
    </div>
  );
};

/** Prefix "Dr." unless the stored name already carries it. */
export const drName = (name?: string | null): string => {
  if (!name) return 'Doctor';
  return /(^|\s)dr\.?\s/i.test(name) ? name : `Dr. ${name}`;
};
