import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, Check, ExternalLink, X } from 'lucide-react';
import { useAccessibility } from '../contexts/AccessibilityContext';
import { api } from '../services/api';
import { LanguageSelect } from '../components/LanguageSelect';
import { Logo } from '../components/Logo';
import { HeardText, SpeakBox } from '../features/careloop/voice';
import { DEMO_DOCTOR, DEMO_PATIENT, useDemoLogin } from '../features/careloop/DemoGuide';
import { Heard, TopicResult } from '../features/careloop/types';
import { Localised } from '../types/api';

const SOURCES = {
  recall: 'https://pmc.ncbi.nlm.nih.gov/articles/PMC539473',
  disclose: 'https://www.frontiersin.org/articles/10.3389/fmed.2025.1657005/full',
  teachback: 'https://www.ncbi.nlm.nih.gov/pmc/articles/PMC8508113/',
};

type DemoResult = { heard: Heard; topics: { topic: TopicResult['topic']; status: TopicResult['status']; said: Localised | null; teach: Localised | null }[] };

/** The hero is the product: a real sample prescription that checks whatever the visitor says. */
const TryIt: React.FC = () => {
  const { t, pick } = useAccessibility();
  const [result, setResult] = useState<DemoResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  const check = async (text: string) => {
    setBusy(true);
    setFailed(false);
    try {
      setResult((await api.post('/public/say-it-back', { text })).data);
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  };
  const shown = result?.topics.filter((x) => x.status !== 'open') ?? [];
  const open = result?.topics.filter((x) => x.status === 'open') ?? [];
  return (
    <div className="rounded-2xl bg-white p-6 text-slate-900 shadow-2xl sm:p-7">
      <div className="border-b border-dashed border-slate-300 pb-4">
        <p className="text-lg font-bold">Amlodipine 5 mg</p>
        <p className="text-base text-slate-700">{t('cl_l_rx')}</p>
      </div>
      <div className="pt-4">
        <SpeakBox
          id="try-it"
          label={t('cl_l_try')}
          placeholder={t('cl_say_placeholder')}
          submitLabel={t('cl_say_check')}
          busy={busy}
          examples={[t('cl_l_ex1'), t('cl_l_ex2')]}
          onSubmit={check}
        />
      </div>
      {failed && <p className="mt-3 text-sm text-rose-700">{t('cl_err_generic')}</p>}
      {result && (
        <div className="mt-5 border-t border-slate-200 pt-4" aria-live="polite">
          <p className="text-xl leading-relaxed"><HeardText heard={result.heard} /></p>
          <ul className="mt-3 space-y-2">
            {shown.map((x) => (
              <li key={x.topic} className="flex gap-2 text-base">
                {x.status === 'understood' ? <Check className="mt-1 h-4 w-4 shrink-0 text-teal-600" /> : <X className="mt-1 h-4 w-4 shrink-0 text-rose-600" />}
                <span>
                  <strong>{pick(x.said)}</strong>
                  {x.teach && <span className="block text-slate-700">{pick(x.teach)}</span>}
                </span>
              </li>
            ))}
          </ul>
          {open.length > 0 && (
            <p className="mt-3 text-sm text-slate-600">
              {t('cl_l_would_ask', { topics: open.map((x) => t(`cl_topic_${x.topic}`)).join(', ') })}
            </p>
          )}
        </div>
      )}
    </div>
  );
};

const Cite: React.FC<{ href: string; children: React.ReactNode }> = ({ href, children }) => (
  <a href={href} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 text-sm text-slate-600 underline underline-offset-2">
    {children} <ExternalLink className="h-3 w-3" />
  </a>
);

export const Landing: React.FC = () => {
  const { t } = useAccessibility();
  const demo = useDemoLogin();
  const [failed, setFailed] = useState(false);
  const enter = (email: string, to: string) => demo(email, to).catch(() => setFailed(true));

  return (
    <div className="min-h-screen bg-white">
      <div className="bg-sky-900 text-white">
        <header className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-5 py-4">
          <span className="flex items-center gap-2.5 text-xl font-bold"><Logo className="h-8 w-8" /> {t('appTitle')}</span>
          <div className="flex items-center gap-3">
            <LanguageSelect />
            <Link to="/login" className="rounded-lg px-3 py-2 text-sm font-semibold hover:bg-sky-800">{t('au_tab_signin')}</Link>
          </div>
        </header>
        <div className="mx-auto grid max-w-6xl items-start gap-10 px-5 pb-16 pt-8 lg:grid-cols-2 lg:pb-24 lg:pt-14">
          <div className="lg:pt-6">
            <h1 className="text-4xl font-bold leading-[1.15] sm:text-5xl">{t('cl_l_title')}</h1>
            <p className="mt-5 max-w-prose text-lg text-sky-100">{t('cl_l_sub')}</p>
            <div className="mt-8 flex flex-wrap gap-3">
              <button type="button" onClick={() => enter(DEMO_PATIENT, '/patient')} className="inline-flex items-center gap-2 rounded-lg bg-amber-300 px-5 py-3 text-base font-semibold text-slate-900 hover:bg-amber-200">
                {t('cl_l_as_patient')} <ArrowRight className="h-4 w-4" />
              </button>
              <button type="button" onClick={() => enter(DEMO_DOCTOR, '/doctor')} className="rounded-lg border border-sky-300 px-5 py-3 text-base font-semibold hover:bg-sky-800">
                {t('cl_l_as_doctor')}
              </button>
            </div>
            <p className="mt-3 text-sm text-sky-200">{failed ? t('cl_l_demo_failed') : t('cl_l_demo_note')}</p>
          </div>
          <TryIt />
        </div>
      </div>

      <main className="mx-auto max-w-6xl px-5">
        <section className="grid gap-10 py-16 md:grid-cols-2">
          <div>
            <p className="text-5xl font-bold text-slate-900">40–80%</p>
            <p className="mt-2 max-w-prose text-lg text-slate-800">{t('cl_l_fact_recall')}</p>
            <Cite href={SOURCES.recall}>Kessels, J R Soc Med 2003</Cite>
          </div>
          <div>
            <p className="text-5xl font-bold text-slate-900">23–37%</p>
            <p className="mt-2 max-w-prose text-lg text-slate-800">{t('cl_l_fact_disclose')}</p>
            <Cite href={SOURCES.disclose}>Frontiers in Medicine 2025</Cite>
          </div>
        </section>

        <section className="border-t border-slate-200 py-16">
          <h2 className="max-w-2xl text-3xl font-bold text-slate-900">{t('cl_l_loop_title')}</h2>
          <ol className="mt-8 divide-y divide-slate-200">
            {(['understand', 'safe', 'notice', 'act', 'community'] as const).map((s) => (
              <li key={s} className="grid gap-2 py-6 md:grid-cols-3 md:gap-8">
                <h3 className="text-xl font-bold text-sky-700">{t(`cl_l_${s}`)}</h3>
                <p className="max-w-prose text-lg text-slate-800 md:col-span-2">{t(`cl_l_${s}_body`)}</p>
              </li>
            ))}
          </ol>
        </section>

        <section className="border-t border-slate-200 py-16">
          <h2 className="text-3xl font-bold text-slate-900">{t('cl_l_limits_title')}</h2>
          <ul className="mt-5 max-w-prose list-disc space-y-2 pl-5 text-lg text-slate-800">
            {[1, 2, 3, 4].map((n) => <li key={n}>{t(`cl_l_limit_${n}`)}</li>)}
          </ul>
          <p className="mt-4"><Cite href={SOURCES.teachback}>{t('cl_l_evidence')}</Cite></p>
        </section>
      </main>
    </div>
  );
};
