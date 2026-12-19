import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { clsx } from 'clsx';
import {
  Activity,
  BrainCircuit,
  ChevronDown,
  ClipboardList,
  ExternalLink,
  FileImage,
  FileText,
  FlaskConical,
  HeartPulse,
  Pill,
  RefreshCw,
  Stethoscope,
} from 'lucide-react';
import { api } from '../services/api';
import { useAccessibility } from '../contexts/AccessibilityContext';
import { Alert, Badge, Button, Card, EmptyState, PageHeader, SectionTitle } from '../components/ui/Primitives';
import { ConditionCard, ReportFinding, ReportReview as Review, ReviewDocument } from '../types/api';
import { apiError, dateLocale } from './common';

const POINT_ICON: Record<string, React.ReactNode> = {
  need: <Stethoscope />,
  symptom: <Activity />,
  observed: <ClipboardList />,
  lab: <FlaskConical />,
  vital: <HeartPulse />,
  diagnosis: <ClipboardList />,
  medicine: <Pill />,
  note: <FileImage />,
};

const STATUS_PILL: Record<ReportFinding['status'], string> = {
  low: 'bg-amber-50 text-amber-800 ring-amber-200/70',
  high: 'bg-rose-50 text-rose-800 ring-rose-200/70',
  positive: 'bg-rose-50 text-rose-800 ring-rose-200/70',
  normal: 'bg-emerald-50 text-emerald-800 ring-emerald-200/70',
};

const openDocument = async (docId: string) => {
  const link = await api.get(`/documents/${docId}/download-link`);
  const file = await api.get(link.data.download_path, { responseType: 'blob' });
  const url = URL.createObjectURL(file.data);
  window.open(url, '_blank', 'noopener');
  setTimeout(() => URL.revokeObjectURL(url), 60_000);
};

const ReportCard: React.FC<{ doc: ReviewDocument }> = ({ doc }) => {
  const { t, language } = useAccessibility();
  const locale = dateLocale(language);
  const [showText, setShowText] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const shown = doc.findings;
  const status =
    doc.read_status === 'image'
      ? t('rr_read_image')
      : doc.read_status !== 'read'
        ? t('rr_read_no_text')
        : !shown.length
          ? t('rr_read_none')
          : doc.abnormal_count
            ? t('rr_abnormal', { n: doc.abnormal_count })
            : t('rr_all_normal');

  return (
    <li className="overflow-hidden rounded-xl border border-slate-200/80">
      <div className="flex flex-wrap items-start justify-between gap-3 bg-slate-50/60 px-4 py-3">
        <div className="flex min-w-0 items-start gap-3">
          <div className="rounded-lg bg-white p-2 text-slate-500 ring-1 ring-inset ring-slate-200">
            {doc.mime_type === 'application/pdf' ? <FileText className="h-4 w-4" /> : <FileImage className="h-4 w-4" />}
          </div>
          <div className="min-w-0">
            <p className="truncate font-semibold text-slate-900">{doc.title}</p>
            <p className="text-xs text-slate-500">
              {new Date(doc.report_date || doc.uploaded_at).toLocaleDateString(locale, { day: 'numeric', month: 'short', year: 'numeric' })} ·{' '}
              {doc.category.replace(/_/g, ' ')} · {doc.document_origin === 'patient_submitted' ? t('rr_uploaded_by_patient') : t('rr_uploaded_by_clinic')}
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <Badge tone={doc.abnormal_count ? 'red' : doc.read_status === 'read' && shown.length ? 'green' : 'neutral'}>{status}</Badge>
          <Button
            size="sm"
            variant="outline"
            onClick={async () => {
              setErr(null);
              try {
                await openDocument(doc.id);
              } catch (e) {
                setErr(apiError(e, t('pt_download_failed')));
              }
            }}
          >
            <ExternalLink className="h-3.5 w-3.5" /> {t('rr_open')}
          </Button>
        </div>
      </div>
      {err && (
        <div className="px-4 pt-3">
          <Alert tone="danger">{err}</Alert>
        </div>
      )}
      {shown.length > 0 && (
        <div className="overflow-x-auto px-4 py-3">
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left text-[11px] uppercase tracking-wide text-slate-500">
                <th className="pb-2 font-medium">{t('rr_test')}</th>
                <th className="pb-2 font-medium">{t('rr_value')}</th>
                <th className="pb-2 font-medium">{t('rr_ref')}</th>
                <th className="pb-2" />
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {shown.map((f) => (
                <tr key={f.key} className={clsx(f.status !== 'normal' && 'bg-rose-50/20')}>
                  <td className="py-1.5 pr-3 font-medium text-slate-800">{f.test}</td>
                  <td className={clsx('py-1.5 pr-3 tabular-nums', f.status === 'normal' ? 'text-slate-700' : 'font-semibold text-slate-900')}>
                    {typeof f.value === 'number' ? f.value.toLocaleString(locale) : f.value} <span className="text-xs font-normal text-slate-500">{f.unit}</span>
                  </td>
                  <td className="py-1.5 pr-3 text-xs text-slate-500" title={f.reference_source}>
                    {f.reference}
                  </td>
                  <td className="py-1.5 text-right">
                    <span className={clsx('inline-flex rounded-full px-2 py-0.5 text-[11px] font-medium ring-1 ring-inset', STATUS_PILL[f.status])}>{t(`rr_status_${f.status}`)}</span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {doc.excerpt && (
        <div className="border-t border-slate-100 px-4 py-2">
          <button type="button" onClick={() => setShowText(!showText)} className="flex items-center gap-1 text-xs font-medium text-slate-500 hover:text-slate-700">
            <ChevronDown className={clsx('h-3.5 w-3.5 transition-transform', showText && 'rotate-180')} /> {t('rr_text_preview')}
          </button>
          {showText && <pre className="mt-2 max-h-48 overflow-auto whitespace-pre-wrap rounded-lg bg-slate-50 p-3 font-sans text-xs text-slate-600">{doc.excerpt}</pre>}
        </div>
      )}
    </li>
  );
};

const ConditionPanel: React.FC<{ c: ConditionCard; open: boolean; onToggle: () => void }> = ({ c, open, onToggle }) => {
  const { t } = useAccessibility();
  const list = (title: string, items: string[], tone?: 'red') =>
    items.length > 0 && (
      <div>
        <p className={clsx('mb-1 text-[11px] font-semibold uppercase tracking-wide', tone === 'red' ? 'text-rose-700' : 'text-slate-500')}>{title}</p>
        <ul className="space-y-0.5 text-xs text-slate-700">
          {items.slice(0, 5).map((x) => (
            <li key={x} className="flex gap-1.5">
              <span className={clsx('mt-1.5 h-1 w-1 shrink-0 rounded-full', tone === 'red' ? 'bg-rose-400' : 'bg-slate-400')} />
              {x}
            </li>
          ))}
        </ul>
      </div>
    );
  return (
    <li className="rounded-xl border border-slate-200/80 bg-white">
      <button type="button" onClick={onToggle} className="flex w-full items-start justify-between gap-2 p-4 text-left">
        <div className="min-w-0">
          <p className="font-semibold text-slate-900">{c.name}</p>
          <div className="mt-1.5 flex flex-wrap gap-1">
            {c.evidence.map((e) => (
              <Badge key={e} tone={/positive|high|low|BP/i.test(e) ? 'red' : /Diagnosis/.test(e) ? 'blue' : 'neutral'}>
                {e}
              </Badge>
            ))}
          </div>
        </div>
        <ChevronDown className={clsx('mt-1 h-4 w-4 shrink-0 text-slate-400 transition-transform', open && 'rotate-180')} />
      </button>
      {open && (
        <div className="space-y-3 border-t border-slate-100 px-4 pb-4 pt-3">
          {c.overview && <p className="text-sm leading-relaxed text-slate-700">{c.overview}</p>}
          {list(t('rr_symptoms'), c.symptoms.length ? c.symptoms : c.causes)}
          {list(t('rr_tests'), c.tests)}
          {list(t('rr_management'), c.treatment)}
          {list(t('rr_red_flags'), c.red_flags, 'red')}
        </div>
      )}
    </li>
  );
};

export const ReportReview: React.FC<{ patientId: string; children?: React.ReactNode }> = ({ patientId, children }) => {
  const { t } = useAccessibility();
  const [openId, setOpenId] = useState<string | null>(null);
  const [showMore, setShowMore] = useState(false);
  const { data, isLoading, isFetching, error, refetch } = useQuery<Review>({
    queryKey: ['report-review', patientId],
    queryFn: async () => (await api.get(`/ai/patients/${patientId}/report-review`)).data,
  });
  const firstOpen = openId ?? data?.conditions[0]?.id ?? null;

  return (
    <div className="space-y-6">
      <PageHeader
        icon={<BrainCircuit />}
        title={t('rr_title')}
        subtitle={t('rr_subtitle')}
        actions={
          <Button variant="outline" size="sm" onClick={() => refetch()} disabled={isFetching}>
            <RefreshCw className={clsx('h-3.5 w-3.5', isFetching && 'animate-spin')} /> {t('rr_refresh')}
          </Button>
        }
      />
      {error && <Alert tone="danger">{apiError(error, t('dr_select_patient'))}</Alert>}
      {isLoading && <p className="text-sm text-slate-500">{t('sc_loading')}</p>}

      {data && (
        <>
          <Card className="border-sky-100 bg-gradient-to-br from-white via-white to-sky-50/60">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-2 text-sm">
                <span className="font-display text-base font-semibold text-slate-900">{data.patient.full_name}</span>
                {data.patient.age != null && <Badge>{data.patient.age} y</Badge>}
                {data.patient.biological_sex !== 'unknown' && <Badge>{t(`cr_sex_${data.patient.biological_sex}`)}</Badge>}
                <span className="text-xs text-slate-500">MRN {data.patient.medical_record_number}</span>
              </div>
              <Badge tone={data.provider === 'llm' ? 'blue' : 'neutral'}>
                <BrainCircuit className="h-3 w-3" /> {t(data.provider === 'llm' ? 'rr_by_ai' : 'rr_by_rules')}
              </Badge>
            </div>
            <h2 className="mt-4 text-[13px] font-semibold uppercase tracking-wide text-sky-800">{t('rr_facing')}</h2>
            <p className="mt-1.5 text-[15px] leading-relaxed text-slate-800">{data.issue_summary}</p>
            {data.issue_points.length > 0 && (
              <ul className="mt-4 grid gap-2 sm:grid-cols-2">
                {data.issue_points.map((p, i) => (
                  <li key={i} className={clsx('flex gap-2.5 rounded-lg bg-white/80 p-2.5 text-xs text-slate-700 ring-1 ring-inset', p.kind === 'lab' ? 'ring-rose-100' : 'ring-slate-200/70')}>
                    <span className={clsx('mt-0.5 shrink-0 [&>svg]:h-3.5 [&>svg]:w-3.5', p.kind === 'lab' ? 'text-rose-600' : 'text-sky-700')}>{POINT_ICON[p.kind] || <Activity />}</span>
                    <span>{p.text}</span>
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <div className="grid gap-6 xl:grid-cols-5">
            <div className="space-y-6 xl:col-span-3">
              <Card>
                <SectionTitle right={<Badge>{data.documents.length}</Badge>}>{t('rr_reports')}</SectionTitle>
                {data.documents.length === 0 ? (
                  <EmptyState icon={<FileText />} title={t('rr_no_reports')} />
                ) : (
                  <ul className="space-y-3">
                    {data.documents.map((d) => (
                      <ReportCard key={d.id} doc={d} />
                    ))}
                  </ul>
                )}
              </Card>
              {data.lab_results.length > 0 && (
                <Card>
                  <SectionTitle>{t('rr_record_labs')}</SectionTitle>
                  <ul className="divide-y divide-slate-100 text-sm">
                    {data.lab_results.map((l, i) => (
                      <li key={i} className="flex items-center justify-between gap-2 py-2">
                        <span className="text-slate-800">{l.test}</span>
                        <span className="flex items-center gap-2">
                          <span className="tabular-nums text-slate-700">{l.value}</span>
                          {l.reference && <span className="text-xs text-slate-400">({l.reference})</span>}
                          <Badge tone={l.status === 'abnormal' ? 'red' : 'green'}>{l.status === 'abnormal' ? '!' : '✓'}</Badge>
                        </span>
                      </li>
                    ))}
                  </ul>
                </Card>
              )}
            </div>

            <div className="xl:col-span-2">
              <Card>
                <SectionTitle hint={t('rr_conditions_hint')} right={<Stethoscope className="h-4 w-4 text-slate-400" />}>
                  {t('rr_conditions')}
                </SectionTitle>
                {data.conditions.length === 0 ? (
                  <EmptyState icon={<Stethoscope />} title="—" />
                ) : (
                  <ul className="space-y-2.5">
                    {data.conditions.map((c) => (
                      <ConditionPanel key={c.id} c={c} open={firstOpen === c.id} onToggle={() => setOpenId(firstOpen === c.id ? '' : c.id)} />
                    ))}
                  </ul>
                )}
              </Card>
            </div>
          </div>

          <Alert tone="warning">{data.disclaimer}</Alert>
        </>
      )}

      {children && (
        <Card className="p-0">
          <button type="button" onClick={() => setShowMore(!showMore)} className="flex w-full items-center justify-between px-5 py-4 text-left">
            <span className="text-[15px] font-semibold text-slate-900">{t('rr_more')}</span>
            <ChevronDown className={clsx('h-4 w-4 text-slate-400 transition-transform', showMore && 'rotate-180')} />
          </button>
          {showMore && <div className="border-t border-slate-100 p-5">{children}</div>}
        </Card>
      )}
    </div>
  );
};
