import React, { useRef, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Camera, Check, TriangleAlert } from 'lucide-react';
import { Link } from 'react-router-dom';
import { useAccessibility } from '../../contexts/AccessibilityContext';
import { api } from '../../services/api';
import { Alert, Button, Card, Input } from '../../components/ui/Primitives';
import { apiError } from '../common';
import { SpeakBox } from '../careloop/voice';
import { Findings } from './Rehearsal';
import { AIStatus, Day, DayForm, DayStrip, EMPTY_DAY, RoutineView, Run, useAIStatus } from './day';

interface MyRoutine {
  routine: RoutineView | null;
  fit: Run | null;
  doctors_notified?: number;
}

/** The patient describes an ordinary day, and sees which of today's medicines do not fit it. */
export const MyDay: React.FC = () => {
  const { t } = useAccessibility();
  const qc = useQueryClient();
  const { data: ai } = useAIStatus();
  const { data } = useQuery<MyRoutine>({ queryKey: ['routine-me'], queryFn: async () => (await api.get('/routine/me')).data });
  const [draft, setDraft] = useState<{ day: Day; n: number } | null>(null);
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState<{ tone: 'success' | 'danger' | 'info'; text: string } | null>(null);
  if (!data) return <p className="text-sm text-slate-600">{t('ly_loading')}</p>;

  const act = async (work: () => Promise<void>) => {
    setBusy(true);
    setNote(null);
    try {
      await work();
    } catch (err) {
      setNote({ tone: 'danger', text: apiError(err, t('cl_err_generic')) });
    } finally {
      setBusy(false);
    }
  };
  const save = (day: Day) =>
    act(async () => {
      const res = await api.put<MyRoutine>('/routine/me', day);
      qc.setQueryData(['routine-me'], res.data);
      setDraft(null);
      setNote({ tone: 'success', text: t(res.data.doctors_notified ? 'rh_my_saved_told' : 'rh_my_saved') });
      window.scrollTo({ top: 0 }); // the result is above the form
    });
  const describe = (text: string) =>
    act(async () => {
      const res = await api.post<{ day: Partial<Day> | null; skips_meals?: ('breakfast' | 'lunch' | 'dinner')[]; engine?: string }>('/routine/me/describe', { text });
      if (!res.data.day) {
        setNote({ tone: 'info', text: t('rh_my_not_heard') });
        return;
      }
      const day: Day = { ...(data.routine?.day || EMPTY_DAY), ...res.data.day };
      res.data.skips_meals?.forEach((m) => { day[m] = null; });
      setDraft({ day, n: Date.now() });
      setNote({ tone: 'info', text: t('rh_my_heard', { engine: res.data.engine || '' }) });
    });

  const misfits = data.fit?.medicines.filter((m) => m.findings.length) || [];
  const canDescribe = ai?.features.listening && ai.my_choice;
  return (
    <div className="max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">{t('rh_my_title')}</h1>
        <p className="mt-1 max-w-prose text-base text-slate-700">{t('rh_my_intro')}</p>
      </div>
      {note && <Alert tone={note.tone}>{note.text}</Alert>}

      {data.routine && data.fit && !draft && (
        <Card className="space-y-4">
          <DayStrip day={data.routine.day} doses={data.fit.typical_day} problemSlots={misfits.flatMap((m) => m.findings.map((f) => f.params.slot))} />
          {misfits.length === 0 && data.fit.medicines.length > 0 && (
            <p className="flex items-center gap-2 text-base font-semibold text-teal-800"><Check className="h-5 w-5" /> {t('rh_my_fits')}</p>
          )}
          {misfits.map((m) => (
            <div key={m.medicine} className="space-y-2">
              <h2 className="text-lg font-bold text-slate-900">{t('rh_my_misfit', { medicine: m.medicine })}</h2>
              <Findings list={m.findings} />
            </div>
          ))}
          {misfits.length > 0 && <p className="text-sm text-slate-700">{t('rh_my_ask')}</p>}
        </Card>
      )}

      {canDescribe && (
        <Card>
          <SpeakBox id="describe-day" label={t('rh_my_describe')} placeholder={t('rh_my_describe_ph')} submitLabel={t('rh_my_describe_go')} busy={busy} onSubmit={describe} />
          <p className="mt-2 text-xs text-slate-600">{t('ai_sent_to', { engine: ai!.engine || '' })}</p>
        </Card>
      )}

      <Card>
        <DayForm key={draft?.n ?? data.routine?.updated_at ?? 'new'} start={draft?.day || data.routine?.day || EMPTY_DAY} busy={busy} submitLabel={t('rh_save_day')} onSave={save} />
      </Card>
    </div>
  );
};

interface Label {
  name: string;
  ingredients: string[];
  strength: string | null;
  expiry_month: number | null;
  expiry_year: number | null;
}
interface Verdict {
  verdict: 'match' | 'other_strength' | 'strength_unknown' | 'may_hold_more' | 'extra_ingredient' | 'not_yours' | 'expired' | 'allergy';
  ingredients: string[];
  strength_known: boolean;
  expiry_known: boolean;
  prescribed: { medicine: string; dosage: string } | null;
  flags: { kind: string; against: string }[];
}

/** Redraws the photo smaller. This also drops location and other hidden details a phone stores in photos. */
const shrink = async (file: File): Promise<Blob> => {
  const img = await createImageBitmap(file);
  const scale = Math.min(1, 1600 / Math.max(img.width, img.height));
  const canvas = document.createElement('canvas');
  canvas.width = Math.round(img.width * scale);
  canvas.height = Math.round(img.height * scale);
  canvas.getContext('2d')!.drawImage(img, 0, 0, canvas.width, canvas.height);
  return new Promise((ok, no) => canvas.toBlob((b) => (b ? ok(b) : no(new Error('photo'))), 'image/jpeg', 0.85));
};

/** Compares the strip in the patient's hand with what the doctor wrote. */
export const StripCheck: React.FC = () => {
  const { t } = useAccessibility();
  const { data: ai } = useAIStatus();
  const picker = useRef<HTMLInputElement>(null);
  const [name, setName] = useState('');
  const [strength, setStrength] = useState('');
  const [expiry, setExpiry] = useState('');
  const [ingredients, setIngredients] = useState<string[]>([]);
  const [engine, setEngine] = useState<string | null>(null);
  const [got, setGot] = useState<Verdict | null>(null);
  const [busy, setBusy] = useState<'photo' | 'check' | null>(null);
  const [error, setError] = useState<string | null>(null);

  const check = async (l: Label) => setGot((await api.post<Verdict>('/strip-check', l)).data);
  const typed = (): Label => ({
    name: name.trim(), ingredients, strength: strength.trim() || null,
    expiry_month: expiry ? Number(expiry.slice(5)) : null, expiry_year: expiry ? Number(expiry.slice(0, 4)) : null,
  });
  const run = async (kind: 'photo' | 'check', work: () => Promise<void>) => {
    setBusy(kind);
    setError(null);
    setGot(null);
    try {
      await work();
    } catch (err) {
      setError(apiError(err, t(kind === 'photo' ? 'st_photo_failed' : 'cl_err_generic')));
    } finally {
      setBusy(null);
    }
  };
  const read = (file: File) =>
    run('photo', async () => {
      const form = new FormData();
      form.append('photo', await shrink(file), 'strip.jpg');
      const { data } = await api.post<{ label: Label | null; why: string | null; engine?: string }>('/strip-check/photo', form, { headers: { 'Content-Type': 'multipart/form-data' } });
      if (!data.label) {
        setError(t(data.why === 'unreadable' ? 'st_unreadable' : 'st_photo_failed'));
        return;
      }
      const l = data.label;
      setName(l.name);
      setStrength(l.strength || '');
      setExpiry(l.expiry_year && l.expiry_month ? `${l.expiry_year}-${String(l.expiry_month).padStart(2, '0')}` : '');
      setIngredients(l.ingredients);
      setEngine(data.engine || null);
      await check(l);
    });

  const photoOn = ai?.features.photo && ai.my_choice;
  const good = got?.verdict === 'match';
  const bad = got?.verdict === 'allergy' || got?.verdict === 'expired' || got?.verdict === 'not_yours';
  return (
    <div className="max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">{t('st_title')}</h1>
        <p className="mt-1 max-w-prose text-base text-slate-700">{t('st_intro')}</p>
      </div>

      {photoOn ? (
        <div>
          <input ref={picker} type="file" accept="image/jpeg,image/png" capture="environment" className="sr-only" tabIndex={-1} aria-hidden onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ''; if (f) read(f); }} />
          <Button type="button" onClick={() => picker.current?.click()} disabled={busy !== null} className="!px-6 !py-3 !text-base">
            <Camera className="h-5 w-5" /> {t(busy === 'photo' ? 'st_reading' : 'st_photo')}
          </Button>
          <p className="mt-2 max-w-prose text-xs text-slate-600">{t('st_photo_sent', { engine: ai!.engine || '' })}</p>
        </div>
      ) : (
        ai?.features.photo && <p className="text-sm text-slate-700">{t('st_photo_choice')} <Link to="/patient/consent" className="font-semibold text-sky-700 underline underline-offset-2">{t('ai_my_title')}</Link></p>
      )}

      <Card>
        <form
          className="space-y-4"
          onSubmit={(e) => {
            e.preventDefault();
            run('check', () => check(typed()));
          }}
        >
          {engine && <p className="text-sm text-slate-700">{t('st_read_by', { engine })}</p>}
          <Input id="strip-name" label={t('st_name')} required minLength={2} maxLength={160} value={name} placeholder={t('st_name_ph')} onChange={(e) => { setName(e.target.value); setIngredients([]); setEngine(null); }} />
          <div className="grid gap-4 sm:grid-cols-2">
            <Input id="strip-strength" label={t('st_strength')} maxLength={80} value={strength} placeholder="5 mg" onChange={(e) => setStrength(e.target.value)} />
            <Input id="strip-expiry" type="month" label={t('st_expiry')} value={expiry} onChange={(e) => setExpiry(e.target.value)} />
          </div>
          <Button type="submit" variant={photoOn ? 'outline' : 'primary'} disabled={busy !== null || name.trim().length < 2}>{t('st_check')}</Button>
        </form>
      </Card>

      {error && <Alert tone="danger">{error}</Alert>}
      {got && (
        <section aria-live="polite" className={`rounded-xl p-6 ${good ? 'bg-teal-100 text-teal-950' : bad ? 'bg-rose-100 text-rose-950' : 'bg-amber-100 text-amber-950'}`}>
          <h2 className="flex items-start gap-2 text-xl font-bold">
            {good ? <Check className="mt-0.5 h-6 w-6 shrink-0" /> : <TriangleAlert className="mt-0.5 h-6 w-6 shrink-0" />}
            {t(`st_v_${got.verdict}`)}
          </h2>
          <p className="mt-2 max-w-prose text-base">{t(`st_v_${got.verdict}_do`, { dosage: got.prescribed?.dosage || '' })}</p>
          <dl className="mt-4 grid gap-x-6 gap-y-1 text-sm sm:grid-cols-[auto_1fr]">
            <dt>{t('st_on_strip')}</dt>
            <dd className="font-semibold">{got.ingredients.join(' + ')} {strength}</dd>
            {got.prescribed && (
              <>
                <dt>{t('st_on_rx')}</dt>
                <dd className="font-semibold">{got.prescribed.medicine} {got.prescribed.dosage}</dd>
              </>
            )}
          </dl>
          {got.flags.filter((f) => f.kind !== 'allergy').length > 0 && <p className="mt-3 text-sm">{t('st_overlap', { against: got.flags.filter((f) => f.kind !== 'allergy').map((f) => f.against).join(', ') })}</p>}
          {(!got.strength_known || !got.expiry_known) && (
            <p className="mt-3 text-sm">{t('st_not_checked', { what: [!got.strength_known && t('st_strength').toLowerCase(), !got.expiry_known && t('st_expiry').toLowerCase()].filter(Boolean).join(', ') })}</p>
          )}
        </section>
      )}
      <p className="text-sm text-slate-600">{t('st_limits')}</p>
    </div>
  );
};

/** The patient's own yes or no, on the consent page. */
export const MyAIChoice: React.FC = () => {
  const { t } = useAccessibility();
  const qc = useQueryClient();
  const { data } = useAIStatus();
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  if (!data) return null;
  const choose = async (allowed: boolean) => {
    setBusy(true);
    setFailed(false);
    try {
      qc.setQueryData<AIStatus>(['ai-status'], (await api.put<AIStatus>('/ai/my-choice', { allowed })).data);
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  };
  return (
    <Card className="lg:col-span-2">
      <h2 className="text-base font-bold text-slate-900">{t('ai_my_title')}</h2>
      <p className="mt-1 max-w-prose text-sm text-slate-700">{data.engine ? t('ai_my_on', { engine: data.engine }) : t('ai_my_off')}</p>
      <p className="mt-2 max-w-prose text-sm text-slate-700">{t('ai_my_what')}</p>
      <label className="mt-4 flex items-center gap-3 text-base font-semibold text-slate-900">
        <input type="checkbox" className="h-5 w-5 accent-sky-700" checked={!!data.my_choice} disabled={busy} onChange={(e) => choose(e.target.checked)} />
        {t('ai_my_allow')}
      </label>
      {failed && <p role="alert" className="mt-2 text-sm text-rose-700">{t('cl_err_generic')}</p>}
    </Card>
  );
};
