import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { EyeOff, TrendingUp } from 'lucide-react';
import { useAccessibility } from '../../contexts/AccessibilityContext';
import { api } from '../../services/api';
import { Alert, Badge, Button, Card } from '../../components/ui/Primitives';
import { apiError } from '../common';
import { Advisory, RadarCell } from './types';

/** A tile map: each district is one equal tile, placed roughly where it lies in Tamil Nadu (column, row). */
const TILES: Record<string, [number, number]> = {
  Dharmapuri: [3, 1], Vellore: [4, 1], Tiruvallur: [5, 1], Chennai: [6, 1],
  Nilgiris: [1, 2], Erode: [2, 2], Salem: [3, 2], Cuddalore: [5, 2],
  Coimbatore: [1, 3], Dindigul: [2, 3], Tiruchirappalli: [3, 3], Thanjavur: [4, 3],
  Madurai: [2, 4], Ramanathapuram: [3, 4],
  Tirunelveli: [2, 5], Kanniyakumari: [2, 6],
};
const SYNDROMES = ['fever', 'stomach', 'respiratory'] as const;

const Weeks: React.FC<{ cell: RadarCell }> = ({ cell }) => {
  const { t } = useAccessibility();
  const max = Math.max(1, ...cell.weeks.map((w) => w || 0), cell.threshold || 0);
  return (
    <div>
      <div className="relative flex h-40 items-end gap-3 border-b border-slate-300" role="img" aria-label={t('cl_rd_chart', { weeks: cell.weeks.map((w) => w ?? '<5').join(', ') })}>
        {cell.threshold != null && (
          <div className="absolute inset-x-0 border-t border-dashed border-slate-500" style={{ bottom: `${(cell.threshold / max) * 85}%` }}>
            <span className="absolute -top-5 left-0 text-xs text-slate-600">{t('cl_rd_threshold', { n: Math.floor(cell.threshold) })}</span>
          </div>
        )}
        {cell.weeks.map((w, i) => (
          <div key={i} className="flex h-full flex-1 flex-col items-center justify-end" title={`${label(t, i)}: ${w ?? '<5'}`}>
            <span className="mb-1 text-sm tabular-nums text-slate-700">{w ?? '<5'}</span>
            <div className={`w-full max-w-10 rounded-t ${i === 4 && cell.status === 'rising' ? 'bg-rose-600' : 'bg-sky-500'}`} style={{ height: `${((w || 0) / max) * 85}%` }} />
          </div>
        ))}
      </div>
      <div className="mt-1 flex gap-3">
        {cell.weeks.map((_, i) => (
          <span key={i} className="flex-1 text-center text-xs text-slate-600">{label(t, i)}</span>
        ))}
      </div>
    </div>
  );
};
const label = (t: (k: string, v?: any) => string, i: number) => (i === 4 ? t('cl_rd_now') : t('cl_rd_weeks_ago', { n: 4 - i }));

/** Outbreak radar for doctors, hospitals and administrators. Counts only; small numbers are never shown. */
export const Radar: React.FC<{ canPublish?: boolean }> = ({ canPublish }) => {
  const { t, pick } = useAccessibility();
  const qc = useQueryClient();
  const [syndrome, setSyndrome] = useState<(typeof SYNDROMES)[number]>('fever');
  const [district, setDistrict] = useState<string | null>(null);
  const [msg, setMsg] = useState<{ tone: 'success' | 'danger'; text: string } | null>(null);
  const { data } = useQuery<{ cells: RadarCell[]; min_cell: number; includes_demo_data: boolean; advisories: Advisory[] }>({
    queryKey: ['radar'],
    queryFn: async () => (await api.get('/community/radar')).data,
  });
  if (!data) return <p className="text-sm text-slate-600">{t('ly_loading')}</p>;

  const cells = data.cells.filter((c) => c.syndrome === syndrome);
  const rising = data.cells.filter((c) => c.status === 'rising');
  const current = cells.find((c) => c.district === district) || cells[0];
  const active = current && data.advisories.find((a) => a.district === current.district && a.syndrome === current.syndrome);

  const publish = async () => {
    setMsg(null);
    try {
      const res = await api.post('/community/advisories', { district: current.district, syndrome: current.syndrome });
      setMsg({ tone: 'success', text: t('cl_rd_published', { n: res.data.notified, district: t(`cl_d_${current.district}`) }) });
      qc.invalidateQueries({ queryKey: ['radar'] });
    } catch (err) {
      setMsg({ tone: 'danger', text: apiError(err, t('cl_err_generic')) });
    }
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-3xl font-bold text-slate-900">{rising.length ? t('cl_rd_title', { n: rising.length }) : t('cl_rd_title_none')}</h1>
        <p className="mt-1 max-w-prose text-base text-slate-700">{t('cl_rd_intro', { min: data.min_cell })}</p>
        {data.includes_demo_data && <p className="mt-2"><Badge tone="amber">{t('cl_rd_demo')}</Badge></p>}
      </div>
      <div className="inline-flex flex-wrap gap-2" role="group" aria-label={t('cl_rd_filter')}>
        {SYNDROMES.map((s) => (
          <button key={s} type="button" aria-pressed={s === syndrome} onClick={() => { setSyndrome(s); setDistrict(null); setMsg(null); }} className={`rounded-lg border px-4 py-2 text-sm font-medium ${s === syndrome ? 'border-sky-700 bg-sky-700 text-white' : 'border-slate-300 bg-white text-slate-800 hover:bg-sky-50'}`}>
            {t(`cl_syn_${s}`)} {rising.some((r) => r.syndrome === s) && <span aria-label={t('cl_rd_rising')}>▲</span>}
          </button>
        ))}
      </div>
      <div className="grid items-start gap-5 xl:grid-cols-5">
        <Card className="overflow-x-auto xl:col-span-3">
          <div className="grid min-w-[31rem] grid-cols-6 grid-rows-6 gap-1.5">
            {cells.map((c) => {
              const at = TILES[c.district];
              if (!at) return null;
              const on = c.district === current?.district;
              return (
                <button
                  key={c.district}
                  type="button"
                  aria-pressed={on}
                  onClick={() => { setDistrict(c.district); setMsg(null); }}
                  style={{ gridColumn: at[0], gridRow: at[1] }}
                  className={`flex h-[4.5rem] flex-col justify-between rounded-lg px-1.5 py-2 text-left ${
                    c.status === 'rising' ? 'bg-rose-600 text-white' : c.status === 'hidden' ? 'border border-dashed border-slate-400 bg-white text-slate-600' : 'bg-sky-100 text-slate-900'
                  } ${on ? 'outline outline-[3px] outline-offset-1 outline-slate-900' : ''}`}
                >
                  <span className="break-words text-[0.75rem] font-medium leading-tight">{t(`cl_d_${c.district}`)}</span>
                  <span className="flex items-center gap-1 text-lg font-bold tabular-nums">
                    {c.status === 'rising' && <TrendingUp className="h-4 w-4" />}
                    {c.status === 'hidden' ? <EyeOff className="h-4 w-4" aria-label={t('cl_rd_hidden')} /> : c.current}
                  </span>
                </button>
              );
            })}
          </div>
          <ul className="mt-4 flex flex-wrap gap-x-5 gap-y-1 text-sm text-slate-700">
            <li className="flex items-center gap-2"><span className="h-3.5 w-3.5 rounded bg-rose-600" /> {t('cl_rd_rising')}</li>
            <li className="flex items-center gap-2"><span className="h-3.5 w-3.5 rounded bg-sky-100 ring-1 ring-sky-300" /> {t('cl_rd_usual')}</li>
            <li className="flex items-center gap-2"><span className="h-3.5 w-3.5 rounded border border-dashed border-slate-400" /> {t('cl_rd_hidden')}</li>
          </ul>
        </Card>
        {current && (
          <Card className="space-y-4 xl:col-span-2">
            <div>
              <h2 className="text-xl font-bold text-slate-900">{t(`cl_d_${current.district}`)}</h2>
              <p className="text-base text-slate-700">
                {current.status === 'hidden' ? t('cl_rd_hidden_long', { min: data.min_cell }) : t('cl_rd_compare', { now: current.current!, usual: current.weekly_usual! })}
              </p>
            </div>
            {current.status !== 'hidden' && <Weeks cell={current} />}
            {msg && <Alert tone={msg.tone}>{msg.text}</Alert>}
            {active && !msg && <Alert tone="success">{t('cl_rd_active', { guide: pick(active.guide_name) || '' })}</Alert>}
            {current.status === 'rising' && !active && canPublish && (
              current.guide?.status === 'approved' ? (
                <div>
                  <p className="mb-2 text-sm text-slate-700">{t('cl_rd_publish_hint', { guide: pick(current.guide.name) || '', district: t(`cl_d_${current.district}`) })}</p>
                  <Button onClick={publish}>{t('cl_rd_publish')}</Button>
                </div>
              ) : (
                <p className="text-sm text-slate-700">
                  {t('cl_rd_needs_guide', { guide: pick(current.guide?.name) || '' })}{' '}
                  <Link to="/doctor/prevention" className="font-medium text-sky-700 underline underline-offset-2">{t('preventionReview')}</Link>
                </p>
              )
            )}
          </Card>
        )}
      </div>
    </div>
  );
};
