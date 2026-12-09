import React, { createContext, useContext, useEffect, useState } from 'react';

export type Language = 'en' | 'ta';

const TRANSLATIONS: Record<string, { en: string; ta: string }> = {
  appTitle: { en: 'UnifiedCare AI', ta: 'யுனிஃபைட்கேர் AI' },
  tagline: {
    en: 'Unified Electronic Health Records & Preventive Healthcare',
    ta: 'ஒருங்கிணைந்த மின்னணு மருத்துவப் பதிவு மற்றும் தடுப்பு சுகாதார தளம்',
  },
  overview: { en: 'Overview', ta: 'மேலோட்டம்' },
  timeline: { en: 'Health Timeline', ta: 'ஆரோக்கிய காலவரிசை' },
  prescriptions: { en: 'Prescriptions', ta: 'மருந்துச்சீட்டுகள்' },
  documents: { en: 'Reports & Documents', ta: 'அறிக்கைகள் & ஆவணங்கள்' },
  appointments: { en: 'Appointments', ta: 'நியமனங்கள்' },
  preventiveCare: { en: 'Preventive Care', ta: 'தடுப்பு சுகாதாரம்' },
  aiAssistant: { en: 'AI Health Assistant', ta: 'AI சுகாதார உதவியாளர்' },
  consentPrivacy: { en: 'Consent & Access Log', ta: 'சம்மதம் & அணுகல் பதிவு' },
  messages: { en: 'Secure Messages', ta: 'பாதுகாப்பான செய்திகள்' },
  profileSecurity: { en: 'Profile & MFA', ta: 'சுயவிவரம் & MFA' },
  patients: { en: 'Assigned Patients', ta: 'ஒதுக்கப்பட்ட நோயாளிகள்' },
  clinicalWorkspace: { en: 'Clinical Workspace', ta: 'மருத்துவ பணியகம்' },
  availability: { en: 'Availability', ta: 'நேர அட்டவணை' },
  userManagement: { en: 'User Accounts', ta: 'பயனர் கணக்குகள்' },
  verifications: { en: 'Doctor Verifications', ta: 'மருத்துவர் சரிபார்ப்பு' },
  hospitals: { en: 'Hospitals', ta: 'மருத்துவமனைகள்' },
  securityAudit: { en: 'Security Events', ta: 'பாதுகாப்பு நிகழ்வுகள்' },
  departments: { en: 'Departments', ta: 'துறைகள்' },
  admissions: { en: 'Admissions & Discharge', ta: 'சேர்க்கை & விடுப்பு' },
  lowBandwidth: { en: 'Low Bandwidth', ta: 'குறைந்த இணைய வேகம்' },
  largeText: { en: 'Large Text', ta: 'பெரிய எழுத்து' },
  highContrast: { en: 'High Contrast', ta: 'உயர் மாறுபாடு' },
  signOut: { en: 'Sign Out', ta: 'வெளியேறு' },
  demoBadge: { en: 'SYNTHETIC DEMO RECORD', ta: 'மாதிரி சோதனைப் பதிவு' },
  aiDisclaimer: {
    en: 'AI insights are educational & decision-support only — not a medical diagnosis.',
    ta: 'AI தகவல்கள் கல்வி உதவிக்காக மட்டுமே — மருத்துவ நோயறிதல் அல்ல.',
  },
  emergencyBanner: {
    en: 'Emergency? Call 108 / 112 immediately — do not wait for online replies.',
    ta: 'அவசரமா? உடனடியாக 108 / 112 ஐ அழைக்கவும்.',
  },
};

interface AccessibilityContextValue {
  language: Language;
  setLanguage: (lang: Language) => void;
  lowBandwidth: boolean;
  setLowBandwidth: (v: boolean) => void;
  largeText: boolean;
  setLargeText: (v: boolean) => void;
  highContrast: boolean;
  setHighContrast: (v: boolean) => void;
  t: (key: string) => string;
}

const AccessibilityContext = createContext<AccessibilityContextValue | undefined>(undefined);

export const AccessibilityProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [language, setLanguage] = useState<Language>(() => (localStorage.getItem('uc_lang') as Language) || 'en');
  const [lowBandwidth, setLowBandwidth] = useState<boolean>(() => localStorage.getItem('uc_low_bw') === 'true');
  const [largeText, setLargeText] = useState<boolean>(() => localStorage.getItem('uc_large_text') === 'true');
  const [highContrast, setHighContrast] = useState<boolean>(() => localStorage.getItem('uc_high_contrast') === 'true');

  useEffect(() => {
    localStorage.setItem('uc_lang', language);
  }, [language]);

  useEffect(() => {
    localStorage.setItem('uc_low_bw', String(lowBandwidth));
    document.documentElement.classList.toggle('low-bandwidth', lowBandwidth);
  }, [lowBandwidth]);

  useEffect(() => {
    localStorage.setItem('uc_large_text', String(largeText));
    document.documentElement.classList.toggle('large-text', largeText);
  }, [largeText]);

  useEffect(() => {
    localStorage.setItem('uc_high_contrast', String(highContrast));
    document.documentElement.classList.toggle('high-contrast', highContrast);
  }, [highContrast]);

  const t = (key: string) => TRANSLATIONS[key]?.[language] || key;

  return (
    <AccessibilityContext.Provider
      value={{
        language,
        setLanguage,
        lowBandwidth,
        setLowBandwidth,
        largeText,
        setLargeText,
        highContrast,
        setHighContrast,
        t,
      }}
    >
      {children}
    </AccessibilityContext.Provider>
  );
};

export const useAccessibility = () => {
  const ctx = useContext(AccessibilityContext);
  if (!ctx) throw new Error('useAccessibility must be used inside AccessibilityProvider');
  return ctx;
};

