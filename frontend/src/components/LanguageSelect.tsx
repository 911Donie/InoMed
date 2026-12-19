import React from 'react';
import { Globe } from 'lucide-react';
import { LANGUAGES, Language, useAccessibility } from '../contexts/AccessibilityContext';

export const LanguageSelect: React.FC<{ className?: string }> = ({ className }) => {
  const { language, setLanguage, t } = useAccessibility();
  return (
    <label
      className={`inline-flex items-center gap-1.5 rounded-md border border-slate-200 bg-white px-2 py-1 text-xs font-medium text-slate-600 ${className || ''}`}
    >
      <Globe className="h-3.5 w-3.5 text-slate-400" aria-hidden />
      <span className="sr-only">{t('language')}</span>
      <select
        aria-label={t('language')}
        value={language}
        onChange={(e) => setLanguage(e.target.value as Language)}
        className="cursor-pointer bg-transparent py-0.5 pr-1 text-sm font-medium"
      >
        {LANGUAGES.map((l) => (
          <option key={l.code} value={l.code}>
            {l.native}
          </option>
        ))}
      </select>
    </label>
  );
};
