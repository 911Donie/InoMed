import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Mic, Square, Volume2 } from 'lucide-react';
import { useAccessibility } from '../../contexts/AccessibilityContext';
import { Localised } from '../../types/api';
import { Button } from '../../components/ui/Primitives';
import { dateLocale } from '../common';
import { Heard } from './types';

const SPAN_TONE: Record<string, string> = {
  timing: 'amber',
  count: 'amber',
  severity: 'amber',
  food: 'teal',
  onset: 'teal',
  duration: 'sky',
  symptom: 'sky',
  temperature: 'rose',
  danger: 'rose',
};

/** The patient's own sentence with the words the app understood marked like a highlighter. */
export const HeardText: React.FC<{ heard: Heard; className?: string }> = ({ heard, className }) => {
  const parts: React.ReactNode[] = [];
  let at = 0;
  heard.spans.forEach((s, i) => {
    if (s.start < at) return;
    parts.push(heard.text.slice(at, s.start));
    parts.push(
      <mark key={i} className={`heard heard-${SPAN_TONE[s.topic] || 'sky'}`}>
        {heard.text.slice(s.start, s.end)}
      </mark>
    );
    at = s.end;
  });
  parts.push(heard.text.slice(at));
  return <span className={className}>{parts}</span>;
};

/** Speech to text through the browser. The app only ever receives text. */
export const useDictation = (onText: (text: string) => void) => {
  const { language } = useAccessibility();
  const Recognition = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
  const [listening, setListening] = useState(false);
  const [failed, setFailed] = useState(false);
  const ref = useRef<any>(null);
  const sink = useRef(onText);
  sink.current = onText;

  const stop = useCallback(() => ref.current?.stop(), []);
  useEffect(() => () => ref.current?.abort(), []);

  const start = () => {
    if (!Recognition) return;
    setFailed(false);
    const rec = new Recognition();
    rec.lang = dateLocale(language);
    rec.interimResults = true;
    rec.continuous = false;
    rec.onresult = (e: any) => sink.current(Array.from(e.results as ArrayLike<any>).map((r: any) => r[0].transcript).join(' '));
    rec.onerror = (e: any) => setFailed(e.error !== 'aborted' && e.error !== 'no-speech');
    rec.onend = () => setListening(false);
    ref.current = rec;
    setListening(true);
    rec.start();
  };

  return { supported: !!Recognition, listening, failed, start, stop };
};

/** One box for speaking or typing. */
export const SpeakBox: React.FC<{
  id: string;
  label: string;
  placeholder: string;
  submitLabel: string;
  busy?: boolean;
  examples?: string[];
  onSubmit: (text: string) => void;
}> = ({ id, label, placeholder, submitLabel, busy, examples, onSubmit }) => {
  const { t } = useAccessibility();
  const [text, setText] = useState('');
  const mic = useDictation(setText);
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        if (text.trim().length > 1) onSubmit(text.trim());
      }}
    >
      <label htmlFor={id} className="block text-sm font-semibold text-slate-800">
        {label}
      </label>
      <div className="mt-2 flex items-start gap-3">
        {mic.supported && (
          <button
            type="button"
            onClick={mic.listening ? mic.stop : mic.start}
            aria-label={t(mic.listening ? 'cl_mic_stop' : 'cl_mic_start')}
            className={`flex h-14 w-14 shrink-0 items-center justify-center rounded-full text-white transition-colors ${
              mic.listening ? 'mic-live bg-rose-600' : 'bg-sky-700 hover:bg-sky-800'
            }`}
          >
            {mic.listening ? <Square className="h-5 w-5 fill-current" /> : <Mic className="h-6 w-6" />}
          </button>
        )}
        <textarea
          id={id}
          rows={2}
          maxLength={600}
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder={placeholder}
          className="min-h-14 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-base text-slate-900 placeholder:text-slate-500 focus:border-sky-600 focus:outline-none"
        />
      </div>
      {examples && (
        <div className="mt-2 flex flex-wrap gap-2">
          {examples.map((ex) => (
            <button
              type="button"
              key={ex}
              onClick={() => setText(ex)}
              className="rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-left text-sm text-slate-700 hover:border-sky-500 hover:bg-sky-50"
            >
              {ex}
            </button>
          ))}
        </div>
      )}
      <div className="mt-3 flex flex-wrap items-center gap-3">
        <Button type="submit" disabled={busy || text.trim().length < 2}>
          {submitLabel}
        </Button>
        <p role="status" className="text-xs text-slate-600">
          {mic.listening ? t('cl_mic_listening') : mic.failed ? t('cl_mic_failed') : mic.supported ? t('cl_mic_privacy') : t('cl_mic_unsupported')}
        </p>
      </div>
    </form>
  );
};

/** Reads a sentence aloud, and always shows it too in case the device has no voice for the language. */
export const ListenButton: React.FC<{ text: Localised; label?: string; showText?: boolean; speakAs?: string }> = ({ text, label, showText, speakAs }) => {
  const { t, language: uiLanguage, pick } = useAccessibility();
  const language = speakAs || uiLanguage;
  const [open, setOpen] = useState(false);
  const sentence = pick(text) || '';
  const speak = () => {
    setOpen(true);
    if (!('speechSynthesis' in window)) return;
    const u = new SpeechSynthesisUtterance(sentence);
    u.lang = dateLocale(language);
    u.rate = 0.9;
    const voice = speechSynthesis.getVoices().find((v) => v.lang.replace('_', '-').startsWith(language));
    if (voice) u.voice = voice;
    speechSynthesis.cancel();
    speechSynthesis.speak(u);
  };
  return (
    <div>
      <Button type="button" variant="outline" onClick={speak}>
        <Volume2 className="h-4 w-4" />
        {label || t('cl_listen')}
      </Button>
      {showText && open && <p className="mt-3 max-w-prose text-base text-slate-900">{sentence}</p>}
    </div>
  );
};
