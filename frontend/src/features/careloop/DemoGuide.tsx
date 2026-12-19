import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ChevronDown, Compass } from 'lucide-react';
import { useAccessibility } from '../../contexts/AccessibilityContext';
import { useAuth } from '../../contexts/AuthContext';
import { Button } from '../../components/ui/Primitives';

export const DEMO_PASSWORD = 'DemoPass#2026';
export const DEMO_PATIENT = 'patient.demo@unifiedcare.example';
export const DEMO_DOCTOR = 'doctor.verified@unifiedcare.example';
const DEMO_ADMIN = 'admin.demo@unifiedcare.example';

/** Signs in to a demo account and opens a page. Used by the landing page and the guide. */
export const useDemoLogin = () => {
  const { login } = useAuth();
  return async (email: string, to: string) => {
    await login(email, DEMO_PASSWORD);
    // A fresh load: it drops the last person's cached data, and the role guard cannot redirect first
    window.location.assign(to);
  };
};

const STEPS = [
  { n: 1, who: DEMO_PATIENT, to: '/patient/say-it-back' },
  { n: 2, who: DEMO_PATIENT, to: '/patient/remedies' },
  { n: 3, who: DEMO_PATIENT, to: '/patient/symptoms' },
  { n: 4, who: DEMO_DOCTOR, to: '/doctor' },
  { n: 5, who: DEMO_DOCTOR, to: '/doctor/prescriptions' },
  { n: 6, who: DEMO_DOCTOR, to: '/doctor/radar' },
  { n: 7, who: DEMO_DOCTOR, to: '/doctor/prescriptions' },
  { n: 8, who: DEMO_ADMIN, to: '/admin/ai' },
];

/** A short guided route through the story, shown only to demo accounts. */
export const DemoGuide: React.FC = () => {
  const { t } = useAccessibility();
  const { user } = useAuth();
  const go = useDemoLogin();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const [failed, setFailed] = useState(false);
  if (!user?.is_demo) return null;

  const visit = async (s: (typeof STEPS)[number]) => {
    setFailed(false);
    try {
      if (user.email === s.who) navigate(s.to);
      else await go(s.who, s.to);
      setOpen(false);
    } catch {
      setFailed(true);
    }
  };

  return (
    <div className="fixed bottom-4 right-4 z-40 max-w-[calc(100vw-2rem)]">
      {open && (
        <div id="demo-guide" className="mb-2 max-h-[calc(100vh-6rem)] w-80 max-w-full overflow-y-auto rounded-xl border border-slate-300 bg-white p-4 shadow-xl">
          <p className="text-base font-bold text-slate-900">{t('cl_dg_title')}</p>
          <ol className="mt-2 space-y-1">
            {STEPS.map((s) => (
              <li key={s.n}>
                <button type="button" onClick={() => visit(s)} className="flex w-full gap-3 rounded-lg p-2 text-left text-sm hover:bg-sky-50">
                  <span className="w-4 shrink-0 font-bold tabular-nums text-sky-700">{s.n}</span>
                  <span>
                    <span className="font-semibold text-slate-900">{t(`cl_dg_${s.n}`)}</span>
                    <span className="block text-slate-600">{t(`cl_dg_${s.n}_try`)}</span>
                  </span>
                </button>
              </li>
            ))}
          </ol>
          {failed && <p className="mt-2 text-sm text-rose-700">{t('cl_err_generic')}</p>}
        </div>
      )}
      <div className="flex justify-end">
        <Button aria-expanded={open} aria-controls="demo-guide" onClick={() => setOpen(!open)} className="shadow-lg">
          {open ? <ChevronDown className="h-4 w-4" /> : <Compass className="h-4 w-4" />} <span className="sr-only sm:not-sr-only">{t('cl_dg_button')}</span>
        </Button>
      </div>
    </div>
  );
};
