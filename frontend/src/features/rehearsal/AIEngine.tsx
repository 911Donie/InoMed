import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Check, TriangleAlert } from 'lucide-react';
import { useAccessibility } from '../../contexts/AccessibilityContext';
import { api } from '../../services/api';
import { Alert, Badge, Button, Card, Input } from '../../components/ui/Primitives';
import { apiError, dateLocale } from '../common';

type ProviderId = 'anthropic' | 'openai' | 'gemini';
const FEATURES = ['rehearsal', 'listening', 'photo', 'assistant', 'reports'] as const;

interface Provider {
  id: ProviderId;
  label: string;
  key_source: 'saved' | 'server' | 'unreadable' | 'none';
  key_hint: string | null;
  model: string;
  default_model: string;
  test_result: string | null;
  tested_at: string | null;
}
interface Engine {
  active_provider: ProviderId | null;
  daily_limit: number;
  calls_today: number;
  features: Record<(typeof FEATURES)[number], boolean>;
  providers: Provider[];
  usage: { provider: ProviderId; feature: string; calls: number; failed: number; input_tokens: number; output_tokens: number; average_ms: number }[];
}

const Setup: React.FC<{ p: Provider; busy: boolean; run: (work: () => Promise<{ data: Engine }>) => Promise<void> }> = ({ p, busy, run }) => {
  const { t } = useAccessibility();
  const [key, setKey] = useState('');
  const [model, setModel] = useState(p.model);
  const hasKey = p.key_source === 'saved' || p.key_source === 'server';
  const { data: list, isFetching } = useQuery<{ models: string[]; error: string | null }>({
    queryKey: ['admin-ai-models', p.id, p.key_hint],
    enabled: hasKey,
    staleTime: 10 * 60 * 1000,
    queryFn: async () => (await api.get(`/admin/ai/providers/${p.id}/models`)).data,
  });

  const saveAndTest = () =>
    run(async () => {
      if (key.trim() || model.trim() !== p.model) await api.put(`/admin/ai/providers/${p.id}`, { api_key: key.trim() || null, model: model.trim() || null });
      setKey('');
      return api.post(`/admin/ai/providers/${p.id}/test`);
    });

  return (
    <form
      className="mt-4 space-y-4 border-t border-slate-200 pt-4"
      autoComplete="off"
      onSubmit={(e) => {
        e.preventDefault();
        saveAndTest();
      }}
    >
      <div>
        <Input
          id={`key-${p.id}`}
          type="password"
          autoComplete="new-password"
          spellCheck={false}
          label={t(hasKey ? 'ai_key_replace' : 'ai_key')}
          value={key}
          required={!hasKey}
          minLength={8}
          maxLength={400}
          onChange={(e) => setKey(e.target.value)}
        />
        <p className="mt-1 text-xs text-slate-600">{t('ai_key_note')}</p>
      </div>
      <div>
        <Input id={`model-${p.id}`} label={t('ai_model')} list={`models-${p.id}`} required value={model} onChange={(e) => setModel(e.target.value)} />
        <datalist id={`models-${p.id}`}>{list?.models.map((m) => <option key={m} value={m} />)}</datalist>
        <p className="mt-1 text-xs text-slate-600">
          {!hasKey ? t('ai_models_need_key') : isFetching ? t('ai_models_loading') : list?.error ? t(`ai_e_${list.error}`) : t('ai_models_n', { n: list?.models.length ?? 0 })}
        </p>
      </div>
      <div className="flex flex-wrap gap-2">
        <Button type="submit" disabled={busy}>{t(busy ? 'ai_testing' : 'ai_save_test')}</Button>
        {p.key_source === 'saved' && (
          <Button type="button" variant="outline" disabled={busy} onClick={() => run(() => api.delete(`/admin/ai/providers/${p.id}/key`))}>{t('ai_remove_key')}</Button>
        )}
      </div>
    </form>
  );
};

/** Admin page: pick the engine, give it a key, decide what it may be used for. */
export const AIEngine: React.FC = () => {
  const { t, language } = useAccessibility();
  const qc = useQueryClient();
  const { data } = useQuery<Engine>({ queryKey: ['admin-ai'], queryFn: async () => (await api.get('/admin/ai')).data });
  const [open, setOpen] = useState<ProviderId | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [limit, setLimit] = useState<string | null>(null);
  if (!data) return <p className="text-sm text-slate-600">{t('ly_loading')}</p>;

  const run = async (work: () => Promise<{ data: Engine }>) => {
    setBusy(true);
    setError(null);
    try {
      qc.setQueryData(['admin-ai'], (await work()).data);
      qc.invalidateQueries({ queryKey: ['ai-status'] });
    } catch (err) {
      setError(apiError(err, t('cl_err_generic')));
      qc.invalidateQueries({ queryKey: ['admin-ai'] });
    } finally {
      setBusy(false);
    }
  };
  const save = (part: Partial<Pick<Engine, 'active_provider' | 'daily_limit' | 'features'>>) =>
    run(() => api.put('/admin/ai', { active_provider: data.active_provider, daily_limit: data.daily_limit, features: data.features, ...part }));
  const number = (n: number) => n.toLocaleString(dateLocale(language));
  const newLimit = Number(limit);

  return (
    <div className="max-w-4xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">{t('ai_title')}</h1>
        <p className="mt-1 max-w-prose text-base text-slate-700">{t('ai_intro')}</p>
      </div>
      {error && <Alert tone="danger">{error}</Alert>}

      <section aria-label={t('ai_title')} className="space-y-3">
        <Card className={data.active_provider === null ? '!border-2 !border-sky-700' : undefined}>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-lg font-bold text-slate-900">{t('ai_rules')}</h2>
              <p className="text-sm text-slate-600">{t('ai_rules_note')}</p>
            </div>
            {data.active_provider === null ? <Badge tone="blue">{t('ai_in_use')}</Badge> : <Button variant="outline" disabled={busy} onClick={() => save({ active_provider: null })}>{t('ai_use')}</Button>}
          </div>
        </Card>
        {data.providers.map((p) => {
          const active = data.active_provider === p.id;
          return (
            <Card key={p.id} className={active ? '!border-2 !border-sky-700' : undefined}>
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h2 className="text-lg font-bold text-slate-900">{p.label}</h2>
                  <p className="text-sm text-slate-600">{t(`ai_key_${p.key_source}`, { hint: p.key_hint || '' })} · {p.model}</p>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  {active && <Badge tone="blue">{t('ai_in_use')}</Badge>}
                  <Button variant="outline" aria-expanded={open === p.id} onClick={() => setOpen(open === p.id ? null : p.id)}>{t('ai_setup')}</Button>
                  {!active && <Button disabled={busy || p.test_result !== 'ok'} title={p.test_result !== 'ok' ? t('ai_use_first') : undefined} onClick={() => save({ active_provider: p.id })}>{t('ai_use')}</Button>}
                </div>
              </div>
              {p.test_result && (
                <p className={`mt-2 flex items-start gap-1.5 text-sm ${p.test_result === 'ok' ? 'text-teal-800' : 'text-rose-700'}`}>
                  {p.test_result === 'ok' ? <Check className="mt-0.5 h-4 w-4 shrink-0" /> : <TriangleAlert className="mt-0.5 h-4 w-4 shrink-0" />}
                  {p.test_result === 'ok' ? t('ai_test_ok', { at: new Date(p.tested_at!).toLocaleString(dateLocale(language)) }) : t(`ai_e_${p.test_result}`)}
                </p>
              )}
              {open === p.id && <Setup key={`${p.id}-${p.model}`} p={p} busy={busy} run={run} />}
            </Card>
          );
        })}
      </section>

      <Card className="space-y-4">
        <div>
          <h2 className="text-lg font-bold text-slate-900">{t('ai_features')}</h2>
          <p className="mt-1 max-w-prose text-sm text-slate-700">{t('ai_features_note')}</p>
        </div>
        {FEATURES.map((f) => (
          <label key={f} className="flex items-start gap-3">
            <input type="checkbox" className="mt-1 h-4 w-4 accent-sky-700" checked={data.features[f]} disabled={busy} onChange={(e) => save({ features: { ...data.features, [f]: e.target.checked } })} />
            <span>
              <span className="font-semibold text-slate-900">{t(`ai_f_${f}`)}</span>
              <span className="block text-sm text-slate-600">{t(`ai_f_${f}_note`)}</span>
            </span>
          </label>
        ))}
        <form
          className="flex flex-wrap items-end gap-3 border-t border-slate-200 pt-4"
          onSubmit={(e) => {
            e.preventDefault();
            save({ daily_limit: newLimit }).then(() => setLimit(null));
          }}
        >
          <div className="w-48"><Input id="daily-limit" type="number" min={1} max={100000} required label={t('ai_limit')} value={limit ?? data.daily_limit} onChange={(e) => setLimit(e.target.value)} /></div>
          <Button type="submit" variant="outline" disabled={busy || limit === null || newLimit === data.daily_limit}>{t('ai_limit_save')}</Button>
          <p className="pb-2 text-sm text-slate-600">{t('ai_calls_today', { n: number(data.calls_today) })}</p>
        </form>
      </Card>

      <Card>
        <h2 className="text-lg font-bold text-slate-900">{t('ai_usage')}</h2>
        {data.usage.length === 0 ? (
          <p className="mt-1 text-sm text-slate-600">{t('ai_usage_none')}</p>
        ) : (
          <div className="mt-2 overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-300 text-slate-700">
                <tr>{['provider', 'feature', 'calls', 'failed', 'tokens', 'time'].map((c) => <th key={c} scope="col" className="py-2 pr-4">{t(`ai_c_${c}`)}</th>)}</tr>
              </thead>
              <tbody>
                {data.usage.map((u) => (
                  <tr key={u.provider + u.feature} className="border-b border-slate-200 tabular-nums">
                    <td className="py-2 pr-4">{data.providers.find((p) => p.id === u.provider)?.label}</td>
                    <td className="py-2 pr-4">{t(`ai_f_${u.feature}`)}</td>
                    <td className="py-2 pr-4">{number(u.calls)}</td>
                    <td className="py-2 pr-4">{number(u.failed)}</td>
                    <td className="py-2 pr-4">{number(u.input_tokens)} / {number(u.output_tokens)}</td>
                    <td className="py-2">{(u.average_ms / 1000).toFixed(1)} s</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <p className="mt-3 text-xs text-slate-600">{t('ai_usage_note')}</p>
      </Card>
    </div>
  );
};
