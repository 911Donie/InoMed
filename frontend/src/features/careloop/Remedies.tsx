import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { ExternalLink } from 'lucide-react';
import { useAccessibility } from '../../contexts/AccessibilityContext';
import { api } from '../../services/api';
import { Localised } from '../../types/api';
import { Alert, Badge, Button, Card, Input } from '../../components/ui/Primitives';
import { apiError } from '../common';
import { ListenButton } from './voice';
import { Remedy, SafetyFlag, Severity } from './types';

export const SEVERITY_TONE: Record<Severity, 'red' | 'amber' | 'neutral'> = { stop: 'red', avoid: 'red', caution: 'amber', info: 'neutral' };

export const FlagSource: React.FC<{ flag: SafetyFlag }> = ({ flag }) => {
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

const RemedyRow: React.FC<{ r: Remedy; onStop: () => void }> = ({ r, onStop }) => {
  const { t, pick } = useAccessibility();
  const known = pick(r.known_as);
  return (
    <li>
      <Card className={r.status === 'stopped' ? 'opacity-70' : undefined}>
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <p className="text-lg font-bold text-slate-900">{r.name}</p>
            <p className="text-sm text-slate-600">{[known && known !== r.name ? known : null, r.how_taken].filter(Boolean).join(' · ')}</p>
          </div>
          <div className="flex items-center gap-2">
            {r.status === 'stopped' ? (
              <Badge>{t('cl_rem_stopped')}</Badge>
            ) : (
              <>
                {r.severity && <Badge tone={SEVERITY_TONE[r.severity]}>{t(`cl_sev_${r.severity}`)}</Badge>}
                <Button variant="outline" size="sm" onClick={onStop}>{t('cl_rem_stop')}</Button>
              </>
            )}
          </div>
        </div>
        {r.flags.map((f, i) => (
          <div key={i} className={`mt-3 rounded-lg p-4 ${f.severity === 'caution' ? 'bg-amber-100' : 'bg-rose-100'}`}>
            <p className="text-base text-slate-900">{pick(f.patient_message)}</p>
            <FlagSource flag={f} />
            <div className="mt-3"><ListenButton text={f.patient_message!} /></div>
          </div>
        ))}
        {r.status === 'active' && r.flags.length === 0 && (
          <p className="mt-2 text-sm text-slate-700">{t(r.known_as ? 'cl_rem_no_rule' : 'cl_rem_unknown')}</p>
        )}
      </Card>
    </li>
  );
};

/** Patient screen: tell the doctor about home remedies and see whether one clashes with a medicine. */
export const Remedies: React.FC = () => {
  const { t, pick } = useAccessibility();
  const qc = useQueryClient();
  const [name, setName] = useState('');
  const [how, setHow] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [told, setTold] = useState(false);
  const [busy, setBusy] = useState(false);
  const { data } = useQuery<{ remedies: Remedy[]; suggestions: { key: string; label: Localised }[] }>({
    queryKey: ['remedies'],
    queryFn: async () => (await api.get('/remedies/me')).data,
  });
  const refresh = () => {
    qc.invalidateQueries({ queryKey: ['remedies'] });
    qc.invalidateQueries({ queryKey: ['care-loop-me'] });
  };

  const add = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    setTold(false);
    try {
      const res = await api.post<Remedy>('/remedies', { name: name.trim(), how_taken: how.trim() || null });
      setTold((res.data.doctors_notified || 0) > 0);
      setName('');
      setHow('');
      refresh();
    } catch (err) {
      setError(apiError(err, t('cl_err_generic')));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="max-w-3xl space-y-5">
      <div>
        <h1 className="text-3xl font-bold text-slate-900">{t('cl_rem_title')}</h1>
        <p className="mt-1 max-w-prose text-base text-slate-700">{t('cl_rem_intro')}</p>
      </div>
      <Card>
        <form onSubmit={add} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <Input id="remedy-name" label={t('cl_rem_name')} required maxLength={160} value={name} onChange={(e) => setName(e.target.value)} />
            <Input id="remedy-how" label={t('cl_rem_how')} maxLength={255} value={how} onChange={(e) => setHow(e.target.value)} placeholder={t('cl_rem_how_ph')} />
          </div>
          <div className="flex flex-wrap gap-2">
            {data?.suggestions.map((s) => (
              <button
                key={s.key}
                type="button"
                onClick={() => setName(pick(s.label) || '')}
                className="rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-sm text-slate-700 hover:border-sky-500 hover:bg-sky-50"
              >
                {pick(s.label)}
              </button>
            ))}
          </div>
          <Button type="submit" disabled={busy || name.trim().length < 2}>{t('cl_rem_add')}</Button>
        </form>
      </Card>
      {error && <Alert tone="danger">{error}</Alert>}
      {told && <Alert tone="warning">{t('cl_rem_told')}</Alert>}
      <ul className="space-y-3">
        {data?.remedies.map((r) => (
          <RemedyRow key={r.id} r={r} onStop={async () => { await api.post(`/remedies/${r.id}/stop`); refresh(); }} />
        ))}
      </ul>
    </div>
  );
};
