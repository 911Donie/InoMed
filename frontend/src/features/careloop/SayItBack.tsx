import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Check, CornerDownRight, RotateCcw, TriangleAlert } from 'lucide-react';
import { useAccessibility } from '../../contexts/AccessibilityContext';
import { api } from '../../services/api';
import { Alert, Badge, Button, Card } from '../../components/ui/Primitives';
import { apiError } from '../common';
import { HeardText, ListenButton, SpeakBox } from './voice';
import { TeachBackSession, TopicResult, Understanding } from './types';

const OUTCOME_TONE = { understood: 'green', retaught: 'amber', needs_help: 'red', reteach: 'amber', open: 'neutral' } as const;

export const OutcomeBadge: React.FC<{ status: TopicResult['status'] }> = ({ status }) => {
  const { t } = useAccessibility();
  return <Badge tone={OUTCOME_TONE[status]}>{t(`cl_out_${status}`)}</Badge>;
};

const Session: React.FC<{ start: TeachBackSession; instruction: Understanding['instruction']; onClose: () => void }> = ({ start, instruction, onClose }) => {
  const { t, pick } = useAccessibility();
  const qc = useQueryClient();
  const [s, setS] = useState(start);
  const [skipped, setSkipped] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const call = async (path: string, body: object) => {
    setBusy(true);
    setError(null);
    try {
      const res = await api.post<TeachBackSession>(`/teach-back/${s.id}/${path}`, body);
      setS(res.data);
      if (res.data.status === 'completed') {
        qc.invalidateQueries({ queryKey: ['teach-back'] });
        qc.invalidateQueries({ queryKey: ['care-loop-me'] });
      }
    } catch (err) {
      setError(apiError(err, t('cl_err_generic')));
    } finally {
      setBusy(false);
    }
  };

  const started = s.topics.some((x) => x.status !== 'open');
  const q = s.next_question;
  const retrying = q ? s.topics.find((x) => x.topic === q.topic && x.status === 'reteach') : undefined;
  const settled = s.topics.filter((x) => x.status !== 'open' && x.status !== 'reteach').length;

  return (
    <Card className="max-w-3xl p-6 sm:p-8">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-2xl font-bold text-slate-900">{s.medicine}</h2>
          <p className="text-sm text-slate-600">{s.dosage}</p>
        </div>
        <Button variant="ghost" size="sm" onClick={onClose}>
          {t('cl_back_to_list')}
        </Button>
      </div>

      {error && <div className="mt-4"><Alert tone="danger">{error}</Alert></div>}

      {!started && !skipped && (
        <div className="mt-6 space-y-6">
          <ListenButton text={instruction} label={t('cl_listen_first')} showText />
          <SpeakBox
            id="say-it-back"
            label={t('cl_say_prompt')}
            placeholder={t('cl_say_placeholder')}
            submitLabel={t('cl_say_check')}
            busy={busy}
            onSubmit={(text) => call('say', { text })}
          />
          <button type="button" onClick={() => setSkipped(true)} className="text-sm font-medium text-sky-700 underline underline-offset-2">
            {t('cl_say_skip')}
          </button>
        </div>
      )}

      {s.said && (
        <blockquote className="mt-6 text-xl leading-relaxed text-slate-900">
          <HeardText heard={s.said} />
        </blockquote>
      )}
      {s.engine && <p className="mt-2 text-xs text-slate-600">{t('ai_heard_by', { engine: s.engine })}</p>}

      {(started || skipped) && (
        <ul className="mt-5 flex flex-wrap gap-2" aria-label={t('cl_progress', { done: settled, total: s.topics.length })}>
          {s.topics.map((x) => (
            <li
              key={x.topic}
              className={`inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1 text-sm ${
                x.status === 'understood' || x.status === 'retaught'
                  ? 'bg-teal-100 text-teal-900'
                  : x.status === 'needs_help'
                    ? 'bg-rose-100 text-rose-900'
                    : x.topic === q?.topic
                      ? 'bg-sky-700 text-white'
                      : 'bg-slate-100 text-slate-700'
              }`}
            >
              {(x.status === 'understood' || x.status === 'retaught') && <Check className="h-3.5 w-3.5" />}
              {t(`cl_topic_${x.topic}`)}
            </li>
          ))}
        </ul>
      )}

      {q && (started || skipped) && (
        <div className="mt-6" aria-live="polite">
          {retrying && (
            <div className="mb-5 rounded-lg bg-amber-100 p-4 text-amber-950">
              {retrying.first_said && (
                <p className="text-sm">
                  {t('cl_you_said')} <strong>{pick(retrying.first_said)}</strong>
                </p>
              )}
              <p className="mt-1 text-lg font-semibold">{pick(retrying.teach)}</p>
              <div className="mt-3">
                <ListenButton text={retrying.teach!} />
              </div>
            </div>
          )}
          {s.correct && !retrying && (
            <p className="mb-3 flex items-center gap-1.5 text-sm font-semibold text-teal-700">
              <Check className="h-4 w-4" /> {t('cl_right')}
            </p>
          )}
          <h3 className="text-lg font-semibold text-slate-900">{pick(q.question)}</h3>
          <div className="mt-3 grid gap-2">
            {q.options.map((o) => (
              <button
                key={o.id}
                type="button"
                disabled={busy}
                onClick={() => call('answer', { topic: q.topic, option_id: o.id })}
                className="rounded-lg border border-slate-300 bg-white px-4 py-3 text-left text-base text-slate-900 transition-colors hover:border-sky-600 hover:bg-sky-50 disabled:opacity-60"
              >
                {pick(o.label)}
              </button>
            ))}
          </div>
        </div>
      )}

      {s.status === 'completed' && (
        <div className="mt-6 space-y-4" aria-live="polite">
          <p className="text-xl font-semibold text-slate-900">
            {s.needs_attention ? t('cl_done_attention') : s.first_try_percent === 100 ? t('cl_done_perfect') : t('cl_done_retaught')}
          </p>
          <ul className="divide-y divide-slate-200">
            {s.topics.map((x) => (
              <li key={x.topic} className="flex flex-wrap items-start justify-between gap-2 py-2.5 text-sm">
                <span>
                  <strong className="text-slate-900">{t(`cl_topic_${x.topic}`)}</strong>
                  {x.teach && <span className="block text-slate-700">{pick(x.teach)}</span>}
                </span>
                <OutcomeBadge status={x.status} />
              </li>
            ))}
          </ul>
          <Button onClick={onClose}>{t('cl_finish')}</Button>
        </div>
      )}
    </Card>
  );
};

/** Patient screen: check every active medicine by saying it back. */
export const SayItBack: React.FC = () => {
  const { t } = useAccessibility();
  const qc = useQueryClient();
  const [active, setActive] = useState<{ session: TeachBackSession; instruction: Understanding['instruction'] } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const { data: items, isLoading } = useQuery<Understanding[]>({
    queryKey: ['teach-back'],
    queryFn: async () => (await api.get('/teach-back/me')).data,
  });

  const begin = async (u: Understanding) => {
    setError(null);
    try {
      const res = await api.post<TeachBackSession>('/teach-back/start', { prescription_item_id: u.prescription_item_id });
      setActive({ session: res.data, instruction: u.instruction });
    } catch (err) {
      setError(apiError(err, t('cl_err_generic')));
    }
  };

  if (active) {
    return (
      <Session
        key={active.session.id}
        start={active.session}
        instruction={active.instruction}
        onClose={() => {
          setActive(null);
          qc.invalidateQueries({ queryKey: ['teach-back'] });
        }}
      />
    );
  }

  return (
    <div className="max-w-3xl space-y-5">
      <div>
        <h1 className="text-3xl font-bold text-slate-900">{t('cl_sib_title')}</h1>
        <p className="mt-1 max-w-prose text-base text-slate-700">{t('cl_sib_intro')}</p>
      </div>
      {error && <Alert tone="danger">{error}</Alert>}
      {isLoading && <p className="text-sm text-slate-600">{t('ly_loading')}</p>}
      {items?.length === 0 && <p className="text-base text-slate-700">{t('cl_sib_empty')}</p>}
      <ul className="space-y-3">
        {items?.map((u) => (
          <li key={u.prescription_item_id}>
            <Card className="flex flex-wrap items-center justify-between gap-4">
              <div>
                <p className="text-lg font-bold text-slate-900">
                  {u.medicine} <span className="font-normal text-slate-600">{u.dosage}</span>
                </p>
                <p className="mt-0.5 flex items-center gap-1.5 text-sm text-slate-700">
                  {u.state === 'done' && u.last ? (
                    u.last.needs_attention ? (
                      <><TriangleAlert className="h-4 w-4 text-rose-600" /> {t('cl_sib_state_attention')}</>
                    ) : (
                      <><Check className="h-4 w-4 text-teal-600" /> {t('cl_sib_state_done')}</>
                    )
                  ) : u.state === 'requested' ? (
                    <><CornerDownRight className="h-4 w-4 text-sky-600" /> {t('cl_sib_state_requested')}</>
                  ) : (
                    t('cl_sib_state_due')
                  )}
                </p>
              </div>
              <Button variant={u.state === 'done' ? 'outline' : 'primary'} onClick={() => begin(u)}>
                {u.state === 'done' && <RotateCcw className="h-4 w-4" />}
                {t(u.state === 'done' ? 'cl_sib_again' : 'cl_sib_start')}
              </Button>
            </Card>
          </li>
        ))}
      </ul>
    </div>
  );
};
