import React, { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Bell } from 'lucide-react';
import { api } from '../services/api';
import { useAccessibility } from '../contexts/AccessibilityContext';

interface NotificationItem {
  id: string;
  category: string;
  title: string;
  message_preview: string;
  action_url?: string | null;
  is_read: boolean;
  created_at: string;
}

export const NotificationBell: React.FC = () => {
  const { t, language } = useAccessibility();
  const qc = useQueryClient();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const panelRef = useRef<HTMLDivElement>(null);

  const { data: items = [] } = useQuery<NotificationItem[]>({
    queryKey: ['notifications'],
    queryFn: async () => (await api.get('/notifications')).data,
    refetchInterval: 60_000,
  });
  const unread = items.filter((n) => !n.is_read).length;

  useEffect(() => {
    if (!open) return;
    const onClick = (e: MouseEvent) => {
      if (panelRef.current && !panelRef.current.contains(e.target as Node)) setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && setOpen(false);
    document.addEventListener('mousedown', onClick);
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('mousedown', onClick);
      document.removeEventListener('keydown', onKey);
    };
  }, [open]);

  const openItem = async (n: NotificationItem) => {
    if (!n.is_read) {
      await api.post(`/notifications/${n.id}/read`);
      qc.invalidateQueries({ queryKey: ['notifications'] });
    }
    setOpen(false);
    if (n.action_url) navigate(n.action_url);
  };

  return (
    <div className="relative" ref={panelRef}>
      <button
        type="button"
        aria-label={`${t('notifications')} (${unread})`}
        aria-expanded={open}
        onClick={() => setOpen(!open)}
        className="relative inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
      >
        <Bell className="h-3.5 w-3.5" />
        {unread > 0 && (
          <span className="absolute -right-1.5 -top-1.5 min-w-[18px] rounded-full bg-rose-600 px-1 text-center text-[10px] font-semibold leading-[18px] text-white">
            {unread > 99 ? '99+' : unread}
          </span>
        )}
      </button>

      {open && (
        <div className="absolute right-0 z-30 mt-2 w-80 max-w-[calc(100vw-2rem)] rounded-xl border border-slate-200 bg-white shadow-lg">
          <div className="flex items-center justify-between border-b border-slate-100 px-4 py-2.5">
            <p className="text-sm font-semibold text-slate-900">{t('notifications')}</p>
            {unread > 0 && (
              <button
                type="button"
                className="text-xs font-semibold text-sky-700 hover:underline"
                onClick={async () => {
                  await api.post('/notifications/read-all');
                  qc.invalidateQueries({ queryKey: ['notifications'] });
                }}
              >
                {t('markAllRead')}
              </button>
            )}
          </div>
          <ul className="max-h-96 overflow-y-auto">
            {items.length === 0 && <li className="px-4 py-6 text-center text-xs text-slate-500">{t('noNotifications')}</li>}
            {items.map((n) => (
              <li key={n.id}>
                <button
                  type="button"
                  onClick={() => openItem(n)}
                  className={`block w-full border-b border-slate-50 px-4 py-2.5 text-left hover:bg-slate-50 ${n.is_read ? '' : 'bg-sky-50/60'}`}
                >
                  <div className="flex items-start gap-2">
                    {!n.is_read && <span className="mt-1.5 h-2 w-2 shrink-0 rounded-full bg-sky-600" aria-hidden />}
                    <div className="min-w-0">
                      <p className="text-xs font-semibold text-slate-900">{n.title}</p>
                      <p className="mt-0.5 text-[11px] text-slate-600">{n.message_preview}</p>
                      <p className="mt-0.5 text-[10px] text-slate-400">{new Date(n.created_at).toLocaleString(`${language}-IN`)}</p>
                    </div>
                  </div>
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
};
