import React, { useEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Bot, Send, Siren, Trash2, User } from 'lucide-react';
import { useAccessibility } from '../contexts/AccessibilityContext';
import { api } from '../services/api';
import { Alert, Button, Card } from '../components/ui/Primitives';
import { apiError } from './common';

interface ChatMsg {
  role: 'user' | 'bot';
  text: string;
  emergency?: boolean;
  sources?: { title: string; citation: string }[];
  actions?: { label: string; route: string }[];
  followUps?: string[];
  fromRecord?: boolean;
  disclaimer?: string;
  engine?: string | null;
  /** Small talk needs no note about where the answer comes from */
  smallTalk?: boolean;
  /** Why the clinic's AI engine did not write this answer */
  aiWhy?: string | null;
}

const SMALL_TALK = ['greeting', 'thanks', 'bye', 'help'];
const STORAGE_KEY = 'medibridge_chat_history';

const Inline: React.FC<{ text: string }> = ({ text }) => (
  <>
    {text.split(/(\*\*[^*\n]+\*\*)/g).map((part, i) =>
      part.startsWith('**') && part.endsWith('**') && part.length > 4 ? (
        <strong key={i} className="font-semibold text-slate-900">{part.slice(2, -2)}</strong>
      ) : (
        <React.Fragment key={i}>{part}</React.Fragment>
      )
    )}
  </>
);

/** Lays out assistant replies: short "Label:" lines become headings, "•"/"-" lines a list, "⚠" lines a caution. No HTML is trusted. */
const RichText: React.FC<{ text: string }> = ({ text }) => {
  const blocks = text.replace(/\r/g, '').split(/\n{2,}/);
  return (
    <div className="space-y-2.5">
      {blocks.map((block, bi) => {
        const lines = block.split('\n').map((l) => l.replace(/^#{1,4} /, ''));
        const warn = lines[0].startsWith('⚠');
        const rendered: React.ReactNode[] = [];
        let list: string[] = [];
        const flush = () => {
          if (list.length) {
            rendered.push(
              <ul key={`l${rendered.length}`} className="space-y-1">
                {list.map((li, k) => (
                  <li key={k} className="flex gap-2">
                    <span className={warn ? 'mt-[0.55em] h-1 w-1 shrink-0 rounded-full bg-amber-500' : 'mt-[0.55em] h-1 w-1 shrink-0 rounded-full bg-sky-500'} />
                    <span><Inline text={li} /></span>
                  </li>
                ))}
              </ul>
            );
            list = [];
          }
        };
        lines.forEach((line, li) => {
          const bullet = line.match(/^\s*(?:•|-|\*)\s+(.*)$/);
          if (bullet) {
            list.push(bullet[1]);
            return;
          }
          flush();
          const heading = line.length <= 60 && /:\s*$/.test(line) && !line.startsWith('⚠');
          const title = bi <= 1 && li === 0 && lines.length === 1 && blocks.length > 2 && line.length <= 60 && !/[.?!:)]$/.test(line.replace(/\)$/, '')) && !line.startsWith('⚠');
          const labelled = !heading && line.match(/^([^:•]{3,32}):\s+(.+)$/);
          rendered.push(
            heading ? (
              <p key={`p${li}`} className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">{line.replace(/:\s*$/, '')}</p>
            ) : title ? (
              <p key={`p${li}`} className="text-[15px] font-semibold text-slate-900">{line}</p>
            ) : labelled ? (
              <p key={`p${li}`}>
                <span className="font-semibold text-slate-900">{labelled[1]}:</span> <Inline text={labelled[2]} />
              </p>
            ) : (
              <p key={`p${li}`}><Inline text={line} /></p>
            )
          );
        });
        flush();
        return warn ? (
          <div key={bi} className="space-y-1 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-amber-900">{rendered}</div>
        ) : (
          <div key={bi} className="space-y-1">{rendered}</div>
        );
      })}
    </div>
  );
};

const loadHistory = (): ChatMsg[] => {
  try {
    const raw = sessionStorage.getItem(STORAGE_KEY);
    return raw ? (JSON.parse(raw) as ChatMsg[]) : [];
  } catch {
    return [];
  }
};

export const ChatAssistant: React.FC<{ patientId?: string }> = ({ patientId }) => {
  const { t, language, chatSuggestions } = useAccessibility();
  const navigate = useNavigate();
  const [messages, setMessages] = useState<ChatMsg[]>(loadHistory);
  const [input, setInput] = useState('');
  const [busy, setBusy] = useState(false);
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    try {
      // Session-only: chat history is cleared when the tab closes (health data stays off persistent storage)
      sessionStorage.setItem(STORAGE_KEY, JSON.stringify(messages.slice(-40)));
    } catch {
      /* ignore */
    }
    endRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' });
  }, [messages]);

  const ask = async (question: string) => {
    const q = question.trim();
    if (!q || busy) return;
    // Recent turns give the assistant context for follow-ups like "what are its side effects?"
    const history = messages.slice(-8).map((m) => ({ role: m.role, text: m.text.slice(0, 3900) }));
    setMessages((m) => [...m, { role: 'user', text: q }]);
    setInput('');
    setBusy(true);
    try {
      const res = await api.post('/ai/assistant', {
        question: q,
        language,
        patient_id: patientId,
        history,
        tz_offset_minutes: new Date().getTimezoneOffset(),
      });
      setMessages((m) => [
        ...m,
        {
          role: 'bot',
          text: res.data.reply,
          emergency: res.data.emergency_escalated,
          sources: res.data.sources,
          actions: res.data.suggested_actions,
          followUps: res.data.follow_up_suggestions,
          fromRecord: ['conversation', 'record_lookup'].includes(res.data.provider) && !SMALL_TALK.includes(res.data.intent),
          disclaimer: res.data.disclaimer,
          engine: res.data.engine,
          smallTalk: SMALL_TALK.includes(res.data.intent),
          aiWhy: res.data.ai_why,
        },
      ]);
    } catch (err) {
      setMessages((m) => [...m, { role: 'bot', text: apiError(err, t('ft_assistantUnavailable')) }]);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card className="flex h-[calc(100vh-14rem)] min-h-[480px] flex-col !p-0">
      <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3">
        <div className="flex items-center gap-2">
          <div className="rounded-lg bg-sky-700 p-1.5 text-white">
            <Bot className="h-4 w-4" />
          </div>
          <div>
            <h2 className="text-sm font-semibold text-slate-900">{t('aiAssistant')}</h2>
            <p className="text-[11px] text-slate-500">{t('aiDisclaimer')}</p>
          </div>
        </div>
        {messages.length > 0 && (
          <Button size="sm" variant="ghost" onClick={() => setMessages([])}>
            <Trash2 className="h-3.5 w-3.5" /> {t('clearChat')}
          </Button>
        )}
      </div>

      <div className="flex-1 space-y-3 overflow-y-auto bg-slate-50/60 px-4 py-4" aria-live="polite">
        <div className="flex gap-2">
          <div className="mt-0.5 h-fit shrink-0 self-start rounded-full bg-sky-100 p-1.5 text-sky-700">
            <Bot className="h-3.5 w-3.5" />
          </div>
          <div className="max-w-[85%] rounded-lg rounded-tl-sm bg-white px-3.5 py-2.5 text-sm text-slate-800 shadow-sm ring-1 ring-slate-200">
            {t('chatWelcome')}
          </div>
        </div>

        {messages.map((m, i) =>
          m.role === 'user' ? (
            <div key={i} className="flex justify-end gap-2">
              <div className="max-w-[85%] whitespace-pre-line rounded-lg rounded-tr-sm bg-sky-700 px-3.5 py-2.5 text-sm text-white">{m.text}</div>
              <div className="mt-0.5 h-fit shrink-0 self-start rounded-full bg-slate-200 p-1.5 text-slate-600">
                <User className="h-3.5 w-3.5" />
              </div>
            </div>
          ) : (
            <div key={i} className="flex gap-2">
              <div className={`mt-0.5 h-fit shrink-0 self-start rounded-full p-1.5 ${m.emergency ? 'bg-rose-100 text-rose-700' : 'bg-sky-100 text-sky-700'}`}>
                {m.emergency ? <Siren className="h-3.5 w-3.5" /> : <Bot className="h-3.5 w-3.5" />}
              </div>
              <div className="max-w-[85%] space-y-2">
                {m.emergency ? (
                  <Alert tone="danger" title="108 / 112">
                    {m.text}
                  </Alert>
                ) : (
                  <div className="rounded-lg rounded-tl-sm bg-white px-3.5 py-2.5 text-sm leading-relaxed text-slate-800 shadow-sm ring-1 ring-slate-200">
                    {m.fromRecord && (
                      <span className="mb-1 block text-[10px] font-semibold uppercase tracking-wide text-teal-700">{t('ch_from_record')}</span>
                    )}
                    <RichText text={m.text} />
                  </div>
                )}
                {m.actions && m.actions.length > 0 && (
                  <div className="flex flex-wrap gap-1.5">
                    {m.actions.map((a, j) => (
                      <button
                        key={j}
                        type="button"
                        onClick={() => navigate(a.route)}
                        className="rounded-full border border-sky-300 bg-white px-2.5 py-1 text-xs font-medium text-sky-800 hover:bg-sky-50"
                      >
                        {a.label} →
                      </button>
                    ))}
                  </div>
                )}
                {m.engine && (
                  <p className="text-xs text-slate-600">
                    {t(m.smallTalk ? 'ai_chat_plain' : m.sources?.length ? 'ai_chat_by' : 'ai_chat_general', { engine: m.engine })}
                  </p>
                )}
                {m.aiWhy === 'not_allowed' && (
                  <p className="text-xs text-slate-600">
                    {t('ai_chat_ask')}{' '}
                    <Link to="/patient/consent" className="font-medium text-sky-700 underline underline-offset-2">{t('ai_chat_ask_link')}</Link>
                  </p>
                )}
                {m.aiWhy && !['off', 'feature_off', 'not_allowed'].includes(m.aiWhy) && <p className="text-xs text-slate-600">{t('ai_chat_fallback')}</p>}
                {i === messages.length - 1 && !busy && m.followUps && m.followUps.length > 0 && (
                  <div className="pt-1">
                    <p className="mb-1 text-[11px] text-slate-500">{t('ch_try')}</p>
                    <div className="flex flex-wrap gap-1.5">
                      {m.followUps.map((f) => (
                        <button
                          key={f}
                          type="button"
                          onClick={() => ask(f)}
                          className="rounded-full border border-slate-200 bg-white px-2.5 py-1 text-xs text-slate-700 hover:border-sky-400 hover:bg-sky-50"
                        >
                          {f}
                        </button>
                      ))}
                    </div>
                  </div>
                )}
                {m.sources && m.sources.length > 0 && !m.fromRecord && (
                  <p className="text-[11px] text-slate-500">
                    {t('sources')}: {m.sources.map((s) => `${s.title} (${s.citation})`).join(' • ')}
                  </p>
                )}
              </div>
            </div>
          )
        )}
        {busy && (
          <div className="flex items-center gap-2" aria-label={t('ch_typing')}>
            <div className="shrink-0 rounded-full bg-sky-100 p-1.5 text-sky-700">
              <Bot className="h-3.5 w-3.5" />
            </div>
            <div className="flex gap-1 rounded-lg bg-white px-3 py-3 shadow-sm ring-1 ring-slate-200">
              {[0, 150, 300].map((d) => (
                <span key={d} className="h-1.5 w-1.5 animate-bounce rounded-full bg-slate-400" style={{ animationDelay: `${d}ms` }} />
              ))}
            </div>
          </div>
        )}
        <div ref={endRef} />
      </div>

      <div className="border-t border-slate-200 px-4 py-3">
        {messages.length === 0 && (
          <div className="mb-2 flex flex-wrap gap-1.5">
            {chatSuggestions.map((s) => (
              <button
                key={s}
                type="button"
                onClick={() => ask(s)}
                className="rounded-full border border-slate-200 bg-white px-2.5 py-1 text-xs text-slate-700 hover:border-sky-400 hover:bg-sky-50"
              >
                {s}
              </button>
            ))}
          </div>
        )}
        <form
          className="flex gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            ask(input);
          }}
        >
          <input
            aria-label={t('typeMessage')}
            placeholder={t('typeMessage')}
            value={input}
            maxLength={1500}
            onChange={(e) => setInput(e.target.value)}
            className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-sky-600 focus:outline-none"
          />
          <Button type="submit" disabled={busy || input.trim().length < 2}>
            <Send className="h-4 w-4" /> <span className="hidden sm:inline">{t('send')}</span>
          </Button>
        </form>
      </div>
    </Card>
  );
};
