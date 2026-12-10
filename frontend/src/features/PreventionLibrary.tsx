import React, { useMemo, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { AlertTriangle, BadgeCheck, ChevronDown, ChevronUp, Search, ShieldPlus } from 'lucide-react';
import { useAccessibility } from '../contexts/AccessibilityContext';
import { api } from '../services/api';
import { PreventionGuide } from '../types/api';
import { Alert, Badge, Button, Card, Input, Select } from '../components/ui/Primitives';
import { apiError, drName } from './common';

const CATEGORIES = ['infectious', 'seasonal', 'chronic', 'lifestyle'] as const;

const GuideCard: React.FC<{ guide: PreventionGuide; doctorMode: boolean; onChanged: (msg: string) => void }> = ({ guide, doctorMode, onChanged }) => {
  const { t, pick } = useAccessibility();
  const [open, setOpen] = useState(false);
  const steps = pick(guide.prevention_steps) || [];
  const warn = pick(guide.warning_signs) || [];

  const review = async (decision: 'approved' | 'archived' | 'pending_review') => {
    let review_notes: string | null = null;
    if (decision !== 'approved') {
      review_notes = window.prompt('Reason / notes for this decision (optional):') || null;
    }
    try {
      await api.post(`/prevention-guides/${guide.id}/review`, { decision, review_notes });
      onChanged(decision === 'approved' ? 'Guide approved — patients can now see it.' : `Guide moved to ${decision.replace('_', ' ')}.`);
    } catch (err) {
      onChanged(apiError(err, 'Review failed.'));
    }
  };

  return (
    <Card className={guide.status === 'approved' ? '' : 'border-dashed border-amber-300 bg-amber-50/30'}>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="text-base font-bold text-slate-900">{pick(guide.disease_name)}</h3>
            <Badge tone="blue">{t(`cat_${guide.category}`)}</Badge>
            {guide.status === 'approved' ? (
              <span className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-700">
                <BadgeCheck className="h-4 w-4" /> {t('doctorApproved')}
              </span>
            ) : (
              <Badge tone={guide.status === 'archived' ? 'neutral' : 'amber'}>{guide.status.replace('_', ' ')}</Badge>
            )}
          </div>
          <p className="mt-1 text-sm text-slate-700">{pick(guide.summary)}</p>
        </div>
        <button
          type="button"
          aria-expanded={open}
          onClick={() => setOpen(!open)}
          className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
        >
          {t('howToPrevent')} {open ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
        </button>
      </div>

      {open && (
        <div className="mt-3 grid gap-4 md:grid-cols-5">
          <div className="md:col-span-3">
            <p className="mb-1.5 text-xs font-bold uppercase tracking-wide text-teal-700">{t('howToPrevent')}</p>
            <ol className="list-decimal space-y-1.5 pl-5 text-sm text-slate-800">
              {steps.map((s, i) => (
                <li key={i}>{s}</li>
              ))}
            </ol>
          </div>
          {warn.length > 0 && (
            <div className="rounded-lg border border-rose-200 bg-rose-50 p-3 md:col-span-2">
              <p className="mb-1.5 inline-flex items-center gap-1 text-xs font-bold uppercase tracking-wide text-rose-700">
                <AlertTriangle className="h-3.5 w-3.5" /> {t('warningSigns')}
              </p>
              <ul className="list-disc space-y-1 pl-4 text-sm text-rose-900">
                {warn.map((w, i) => (
                  <li key={i}>{w}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}

      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-2 text-[11px] text-slate-500">
        <span>
          {guide.source_citation}
          {guide.approved_by_name && ` • ${t('approvedBy')} ${drName(guide.approved_by_name)}`}
          {guide.approved_at && ` • ${new Date(guide.approved_at).toLocaleDateString()}`}
        </span>
        {doctorMode && (
          <div className="flex gap-1.5">
            {guide.status !== 'approved' && (
              <Button size="sm" variant="secondary" onClick={() => review('approved')}>
                Approve & publish
              </Button>
            )}
            {guide.status === 'approved' && (
              <Button size="sm" variant="outline" onClick={() => review('pending_review')}>
                Unpublish
              </Button>
            )}
            {guide.status !== 'archived' && (
              <Button size="sm" variant="ghost" onClick={() => review('archived')}>
                Archive
              </Button>
            )}
          </div>
        )}
      </div>
      {doctorMode && guide.review_notes && <p className="mt-1 text-[11px] text-amber-800">Review notes: {guide.review_notes}</p>}
    </Card>
  );
};

const NewGuideForm: React.FC<{ onDone: (msg: string) => void }> = ({ onDone }) => {
  const [name, setName] = useState('');
  const [nameTa, setNameTa] = useState('');
  const [nameHi, setNameHi] = useState('');
  const [category, setCategory] = useState<string>('infectious');
  const [summary, setSummary] = useState('');
  const [steps, setSteps] = useState('');
  const [warn, setWarn] = useState('');
  const [keywords, setKeywords] = useState('');
  const [source, setSource] = useState('');
  const [err, setErr] = useState<string | null>(null);

  const lines = (s: string) => s.split('\n').map((x) => x.trim()).filter(Boolean);
  const slug = name.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');

  return (
    <Card className="border-sky-200">
      <h3 className="mb-1 text-sm font-bold text-slate-900">Author a new prevention guide</h3>
      <p className="mb-3 text-xs text-slate-500">New guides start as “pending review” and are hidden from patients until a verified doctor approves them.</p>
      <form
        className="grid gap-3 md:grid-cols-2"
        onSubmit={async (e) => {
          e.preventDefault();
          setErr(null);
          try {
            await api.post('/prevention-guides', {
              slug,
              category,
              disease_name: { en: name, ...(nameTa && { ta: nameTa }), ...(nameHi && { hi: nameHi }) },
              summary: { en: summary },
              prevention_steps: { en: lines(steps) },
              warning_signs: lines(warn).length ? { en: lines(warn) } : null,
              keywords: keywords.split(',').map((k) => k.trim()).filter(Boolean),
              source_citation: source,
            });
            onDone('Guide submitted for review.');
          } catch (error) {
            setErr(apiError(error, 'Could not create the guide.'));
          }
        }}
      >
        <Input label="Disease name (English)" required value={name} onChange={(e) => setName(e.target.value)} />
        <Select label="Category" value={category} onChange={(e) => setCategory(e.target.value)}>
          {CATEGORIES.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </Select>
        <Input label="Name in Tamil (optional)" value={nameTa} onChange={(e) => setNameTa(e.target.value)} />
        <Input label="Name in Hindi (optional)" value={nameHi} onChange={(e) => setNameHi(e.target.value)} />
        <div className="md:col-span-2">
          <Input label="One-line summary" required minLength={2} value={summary} onChange={(e) => setSummary(e.target.value)} />
        </div>
        <label className="space-y-1 text-xs font-semibold uppercase tracking-wide text-slate-600">
          Prevention steps (one per line)
          <textarea required rows={5} value={steps} onChange={(e) => setSteps(e.target.value)} className="w-full rounded-lg border border-slate-300 p-2 text-sm font-normal normal-case tracking-normal text-slate-900" />
        </label>
        <label className="space-y-1 text-xs font-semibold uppercase tracking-wide text-slate-600">
          Warning signs (one per line)
          <textarea rows={5} value={warn} onChange={(e) => setWarn(e.target.value)} className="w-full rounded-lg border border-slate-300 p-2 text-sm font-normal normal-case tracking-normal text-slate-900" />
        </label>
        <Input label="Search keywords (comma separated)" value={keywords} onChange={(e) => setKeywords(e.target.value)} placeholder="pink eye, eye flu" />
        <Input label="Source / guideline" required minLength={3} value={source} onChange={(e) => setSource(e.target.value)} placeholder="WHO / ICMR / NCDC" />
        {err && (
          <div className="md:col-span-2">
            <Alert tone="danger">{err}</Alert>
          </div>
        )}
        <div className="md:col-span-2">
          <Button type="submit" disabled={slug.length < 3}>
            <ShieldPlus className="h-4 w-4" /> Submit for review
          </Button>
        </div>
      </form>
    </Card>
  );
};

export const PreventionLibrary: React.FC<{ doctorMode?: boolean }> = ({ doctorMode = false }) => {
  const { t, pick } = useAccessibility();
  const qc = useQueryClient();
  const [q, setQ] = useState('');
  const [category, setCategory] = useState('');
  const [statusFilter, setStatusFilter] = useState(doctorMode ? 'pending_review' : 'approved');
  const [msg, setMsg] = useState<string | null>(null);
  const [showForm, setShowForm] = useState(false);

  const { data: guides = [], isLoading } = useQuery<PreventionGuide[]>({
    queryKey: ['prevention-guides', doctorMode],
    queryFn: async () => (await api.get('/prevention-guides', { params: doctorMode ? { include_unapproved: true } : {} })).data,
  });

  const filtered = useMemo(() => {
    const term = q.trim().toLowerCase();
    return guides.filter((g) => {
      if (category && g.category !== category) return false;
      if (doctorMode && statusFilter && g.status !== statusFilter) return false;
      if (!term) return true;
      const hay = [...Object.values(g.disease_name), ...Object.values(g.summary), ...g.keywords, g.slug].join(' ').toLowerCase();
      return hay.includes(term);
    });
  }, [guides, q, category, statusFilter, doctorMode]);

  const counts = useMemo(
    () => ({
      pending_review: guides.filter((g) => g.status === 'pending_review').length,
      approved: guides.filter((g) => g.status === 'approved').length,
      archived: guides.filter((g) => g.status === 'archived').length,
    }),
    [guides]
  );

  const changed = (m: string) => {
    setMsg(m);
    qc.invalidateQueries({ queryKey: ['prevention-guides'] });
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">{doctorMode ? t('preventionReview') : t('preventionLibrary')}</h1>
          <p className="text-sm text-slate-600">{t('preventionIntro')}</p>
        </div>
        {doctorMode && (
          <Button variant="outline" size="sm" onClick={() => setShowForm(!showForm)}>
            <ShieldPlus className="h-4 w-4" /> {showForm ? 'Close form' : 'New guide'}
          </Button>
        )}
      </div>

      {msg && (
        <Alert tone="info">
          <div className="flex items-center justify-between gap-2">
            <span>{msg}</span>
            <button className="text-xs font-semibold underline" onClick={() => setMsg(null)}>
              Dismiss
            </button>
          </div>
        </Alert>
      )}
      {doctorMode && showForm && (
        <NewGuideForm
          onDone={(m) => {
            setShowForm(false);
            setStatusFilter('pending_review');
            changed(m);
          }}
        />
      )}

      <Card className="!p-3">
        <div className="flex flex-wrap items-center gap-2">
          <div className="relative min-w-[220px] flex-1">
            <Search className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-slate-400" />
            <input
              aria-label={t('searchDiseases')}
              placeholder={t('searchDiseases')}
              value={q}
              onChange={(e) => setQ(e.target.value)}
              className="w-full rounded-lg border border-slate-300 py-2 pl-8 pr-3 text-sm focus:border-sky-600 focus:outline-none"
            />
          </div>
          <div className="flex flex-wrap gap-1.5" role="group" aria-label="Category">
            {['', ...CATEGORIES].map((c) => (
              <button
                key={c || 'all'}
                type="button"
                aria-pressed={category === c}
                onClick={() => setCategory(c)}
                className={`rounded-full border px-3 py-1 text-xs font-medium ${
                  category === c ? 'border-sky-600 bg-sky-50 text-sky-800' : 'border-slate-200 text-slate-600 hover:bg-slate-50'
                }`}
              >
                {c ? t(`cat_${c}`) : t('all')}
              </button>
            ))}
          </div>
          {doctorMode && (
            <div className="flex gap-1.5" role="group" aria-label="Status">
              {(['pending_review', 'approved', 'archived'] as const).map((s) => (
                <button
                  key={s}
                  type="button"
                  aria-pressed={statusFilter === s}
                  onClick={() => setStatusFilter(s)}
                  className={`rounded-lg border px-2.5 py-1 text-xs font-semibold ${
                    statusFilter === s ? 'border-slate-900 bg-slate-900 text-white' : 'border-slate-200 text-slate-700'
                  }`}
                >
                  {s.replace('_', ' ')} ({counts[s]})
                </button>
              ))}
            </div>
          )}
        </div>
      </Card>

      {isLoading && <p className="text-sm text-slate-500">Loading…</p>}
      {!isLoading && filtered.length === 0 && (
        <p className="text-sm text-slate-500">{doctorMode && statusFilter === 'pending_review' ? 'Nothing waiting for review.' : 'No matching guides.'}</p>
      )}
      <div className="grid gap-4">
        {filtered.map((g) => (
          <GuideCard key={g.id} guide={g} doctorMode={doctorMode} onChanged={changed} />
        ))}
      </div>
      {!doctorMode && filtered.length > 0 && (
        <p className="text-[11px] text-slate-500">
          {t('aiDisclaimer')} — {pick({ en: 'Talk to your doctor before changing medicines.', ta: 'மருந்துகளை மாற்றும் முன் மருத்துவரிடம் பேசுங்கள்.', hi: 'दवा बदलने से पहले डॉक्टर से बात करें।' })}
        </p>
      )}
    </div>
  );
};
