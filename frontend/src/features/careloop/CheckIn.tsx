import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Leaf } from 'lucide-react';
import { useAccessibility } from '../../contexts/AccessibilityContext';
import { api } from '../../services/api';
import { Localised, SymptomLog } from '../../types/api';
import { Alert, Button, Card, Input } from '../../components/ui/Primitives';
import { apiError } from '../common';
import { SymptomTracker } from '../SymptomTracker';
import { HeardText, SpeakBox } from './voice';
import { Heard, SideEffectLink } from './types';

interface Parsed extends Heard {
  symptoms: { key: string; label: Localised }[];
  severity: number | null;
  onset_date: string | null;
  temperature_c: number | null;
  remedies: { key: string; label: Localised }[];
  engine: string | null;
}

/** Plain-language note that a symptom lines up with a medicine. Always paired with "do not stop it yourself". */
export const SideEffectNote: React.FC<{ link: SideEffectLink }> = ({ link }) => {
  const { t, pick } = useAccessibility();
  return (
    <div className="rounded-lg bg-amber-100 p-4 text-amber-950">
      <p className="text-base font-semibold">
        {link.days_after_start === 0
          ? t('cl_se_same_day', { symptom: pick(link.symptom)!, medicine: link.medicine })
          : t('cl_se_after', { symptom: pick(link.symptom)!, medicine: link.medicine, days: link.days_after_start })}
      </p>
      <p className="mt-1 text-sm">{t('cl_se_dont_stop', { medicine: link.medicine })}</p>
    </div>
  );
};

/** Say how you feel in your own words; confirm what was understood; then it goes to triage and to the doctor. */
export const CheckIn: React.FC = () => {
  const { t, pick } = useAccessibility();
  const qc = useQueryClient();
  const [parsed, setParsed] = useState<Parsed | null>(null);
  const [chosen, setChosen] = useState<string[]>([]);
  const [severity, setSeverity] = useState(5);
  const [temp, setTemp] = useState('');
  const [onset, setOnset] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState<SymptomLog[] | null>(null);
  const [form, setForm] = useState(false);
  const { data: links = [] } = useQuery<SideEffectLink[]>({
    queryKey: ['side-effects-me'],
    queryFn: async () => (await api.get('/side-effects/me')).data,
  });

  const understand = async (text: string) => {
    setBusy(true);
    setError(null);
    setSaved(null);
    try {
      const { data } = await api.post<Parsed>('/check-in/parse', { text });
      setParsed(data);
      setChosen(data.symptoms.map((s) => s.key));
      setSeverity(data.severity ?? 5);
      setTemp(data.temperature_c?.toString() ?? '');
      setOnset(data.onset_date ?? '');
    } catch (err) {
      setError(apiError(err, t('cl_err_generic')));
    } finally {
      setBusy(false);
    }
  };

  const save = async () => {
    if (!parsed) return;
    setBusy(true);
    setError(null);
    try {
      const out: SymptomLog[] = [];
      for (const s of parsed.symptoms.filter((x) => chosen.includes(x.key))) {
        const res = await api.post<SymptomLog>('/symptoms', {
          symptom: pick(s.label),
          severity,
          temperature_c: s.key === 'fever' && temp ? Number(temp) : null,
          onset_date: onset || null,
          notes: parsed.text,
        });
        out.push(res.data);
      }
      for (const r of parsed.remedies) {
        // Already on the list is fine: the server answers 409 and nothing is lost
        await api.post('/remedies', { name: pick(r.label) }).catch((err) => {
          if (err.response?.status !== 409) throw err;
        });
      }
      setSaved(out);
      setParsed(null);
      ['symptoms-me', 'side-effects-me', 'care-loop-me', 'remedies'].forEach((k) => qc.invalidateQueries({ queryKey: [k] }));
    } catch (err) {
      setError(apiError(err, t('ft_symptomSaveFailed')));
    } finally {
      setBusy(false);
    }
  };

  const fresh = saved ? links.filter((l) => saved.some((s) => s.id === l.symptom_log_id || s.symptom === l.reported_as)) : [];
  const emergency = saved?.some((s) => s.triage_level === 'emergency');

  return (
    <div className="space-y-8">
      <div className="max-w-3xl space-y-5">
        <div>
          <h1 className="text-3xl font-bold text-slate-900">{t('cl_ci_title')}</h1>
          <p className="mt-1 max-w-prose text-base text-slate-700">{t('cl_ci_intro')}</p>
        </div>
        {error && <Alert tone="danger">{error}</Alert>}

        {!parsed && (
          <Card className="p-6">
            <SpeakBox
              key={saved ? 'again' : 'first'}
              id="check-in"
              label={t('cl_ci_prompt')}
              placeholder={t('cl_ci_placeholder')}
              submitLabel={t('cl_ci_check')}
              busy={busy}
              examples={[t('cl_ci_ex1'), t('cl_ci_ex2')]}
              onSubmit={understand}
            />
          </Card>
        )}

        {parsed && (
          <Card className="space-y-5 p-6">
            <blockquote className="text-xl leading-relaxed text-slate-900">
              <HeardText heard={parsed} />
            </blockquote>
            {parsed.engine && <p className="text-xs text-slate-600">{t('ai_heard_by', { engine: parsed.engine })}</p>}
            {parsed.symptoms.length === 0 ? (
              <p className="text-base text-slate-700">{t('cl_ci_none')}</p>
            ) : (
              <>
                <fieldset>
                  <legend className="text-sm font-semibold text-slate-800">{t('cl_ci_understood')}</legend>
                  <div className="mt-2 flex flex-wrap gap-2">
                    {parsed.symptoms.map((s) => (
                      <label key={s.key} className="flex items-center gap-2 rounded-lg border border-slate-300 px-3 py-2 text-base">
                        <input
                          type="checkbox"
                          checked={chosen.includes(s.key)}
                          onChange={(e) => setChosen((c) => (e.target.checked ? [...c, s.key] : c.filter((k) => k !== s.key)))}
                        />
                        {pick(s.label)}
                      </label>
                    ))}
                  </div>
                </fieldset>
                <div>
                  <label htmlFor="ci-severity" className="text-sm font-semibold text-slate-800">
                    {t('severity')}: {severity}/10
                  </label>
                  <input id="ci-severity" type="range" min={0} max={10} value={severity} onChange={(e) => setSeverity(Number(e.target.value))} className="mt-1 w-full accent-sky-700" />
                </div>
                <div className="grid gap-4 sm:grid-cols-2">
                  <Input id="ci-onset" type="date" label={t('onsetDate')} value={onset} max={new Date().toISOString().slice(0, 10)} onChange={(e) => setOnset(e.target.value)} />
                  {chosen.includes('fever') && (
                    <Input id="ci-temp" type="number" step="0.1" min={30} max={45} label={t('temperature')} value={temp} onChange={(e) => setTemp(e.target.value)} />
                  )}
                </div>
              </>
            )}
            {parsed.remedies.length > 0 && (
              <p className="flex items-center gap-2 text-sm text-slate-800">
                <Leaf className="h-4 w-4 text-teal-700" />
                {t('cl_ci_remedy', { remedy: parsed.remedies.map((r) => pick(r.label)).join(', ') })}
              </p>
            )}
            <div className="flex flex-wrap gap-3">
              <Button onClick={save} disabled={busy || (chosen.length === 0 && parsed.remedies.length === 0)}>{t('cl_ci_save')}</Button>
              <Button variant="ghost" onClick={() => setParsed(null)}>{t('cl_ci_again')}</Button>
            </div>
          </Card>
        )}

        {saved && saved.length > 0 && (
          <div className="space-y-3" aria-live="polite">
            <Alert
              tone={emergency ? 'danger' : saved.every((s) => s.triage_level === 'routine') ? 'success' : 'warning'}
              title={saved.some((s) => s.doctors_notified) ? t('cl_ci_doctor_told') : t('cl_ci_saved')}
            >
              {pick(saved.reduce((a, b) => (rank(b.triage_level) > rank(a.triage_level) ? b : a)).advice)}
            </Alert>
            {!emergency && fresh.map((l) => <SideEffectNote key={l.symptom_log_id + l.prescription_item_id} link={l} />)}
          </div>
        )}
      </div>

      <div>
        <button type="button" onClick={() => setForm(!form)} aria-expanded={form} className="mb-4 text-sm font-medium text-sky-700 underline underline-offset-2">
          {t(form ? 'cl_ci_hide_form' : 'cl_ci_show_form')}
        </button>
        <SymptomTracker showForm={form} />
      </div>
    </div>
  );
};

const rank = (l: string) => ['routine', 'attention', 'urgent', 'emergency'].indexOf(l);
