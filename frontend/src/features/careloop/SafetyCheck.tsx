import React, { useEffect, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { ExternalLink, ShieldCheck } from 'lucide-react';
import { useAccessibility } from '../../contexts/AccessibilityContext';
import { api } from '../../services/api';
import { Badge, Input } from '../../components/ui/Primitives';
import { SafetyFlag, Severity, SideEffectLink } from './types';

interface Result {
  flags: SafetyFlag[];
  severity: Severity | null;
  checked: { medicines: number; allergies: number };
  possible_side_effects: SideEffectLink[];
}

const SEVERITY_TONE: Record<Severity, 'red' | 'amber' | 'neutral'> = { stop: 'red', avoid: 'red', caution: 'amber', info: 'neutral' };

const FlagSource: React.FC<{ flag: SafetyFlag }> = ({ flag }) => {
  const { t } = useAccessibility();
  return (
    <p className="mt-1.5 text-xs text-slate-700">
      {t(`cl_ev_${flag.evidence}`)}.{' '}
      {flag.source.url ? (
        <a href={flag.source.url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 underline underline-offset-2">
          {flag.source.title} <ExternalLink className="h-3 w-3" />
        </a>
      ) : (
        flag.source.title
      )}
    </p>
  );
};

/** Runs while the doctor types a prescription. An allergy conflict asks for a reason, which the audit log keeps. */
export const SafetyCheck: React.FC<{
  patientId: string;
  items: { medication_name: string; dosage: string }[];
  /** The prescription being edited: its own medicines are not duplicates */
  replaces?: string;
  reason: string;
  onReason: (v: string) => void;
}> = ({ patientId, items, replaces, reason, onReason }) => {
  const { t, pick } = useAccessibility();
  const key = JSON.stringify(items.filter((i) => i.medication_name.trim().length > 2).map((i) => ({ medication_name: i.medication_name.trim(), dosage: i.dosage })));
  const [settled, setSettled] = useState('[]');
  useEffect(() => {
    const id = setTimeout(() => setSettled(key), 400);
    return () => clearTimeout(id);
  }, [key]);

  const { data } = useQuery<Result>({
    queryKey: ['safety-check', patientId, settled, replaces],
    enabled: settled !== '[]',
    queryFn: async () => (await api.post(`/patients/${patientId}/safety-check`, { items: JSON.parse(settled), replaces_prescription_id: replaces || null })).data,
  });
  if (!data || settled === '[]') return null;

  return (
    <div className="space-y-2" aria-live="polite">
      {data.flags.map((f, i) => (
        <div key={i} className={`rounded-lg p-3 ${f.severity === 'caution' ? 'bg-amber-100' : 'bg-rose-100'}`}>
          <Badge tone={SEVERITY_TONE[f.severity]}>{t(`cl_sev_${f.severity}`)}</Badge>
          <p className="mt-1 text-sm text-slate-900">{f.doctor_message}</p>
          <FlagSource flag={f} />
        </div>
      ))}
      {data.possible_side_effects.map((l) => (
        <p key={l.symptom_log_id + l.prescription_item_id} className="rounded-lg bg-amber-100 p-3 text-sm text-slate-900">
          {t('cl_sc_cascade', { symptom: (pick(l.symptom) || '').toLowerCase(), medicine: l.medicine })}
        </p>
      ))}
      {data.flags.length === 0 && (
        <p className="flex items-start gap-2 text-sm text-slate-700">
          <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-teal-700" />
          {t('cl_sc_clear', { medicines: data.checked.medicines, allergies: data.checked.allergies })}
        </p>
      )}
      {data.severity === 'stop' && (
        <Input id="override-reason" label={t('cl_sc_reason')} required minLength={5} maxLength={500} value={reason} onChange={(e) => onReason(e.target.value)} />
      )}
    </div>
  );
};
