import React, { useState } from 'react';
import { NavLink, useNavigate } from 'react-router-dom';
import {
  Eye,
  LogOut,
  Menu,
  PhoneCall,
  ShieldCheck,
  Type,
  WifiOff,
  X,
} from 'lucide-react';
import { useAccessibility } from '../contexts/AccessibilityContext';
import { useAuth } from '../contexts/AuthContext';
import { Badge, BrandMark, Button } from '../components/ui/Primitives';
import { LanguageSelect } from '../components/LanguageSelect';
import { NotificationBell } from '../components/NotificationBell';
import { DemoGuide } from '../features/careloop/DemoGuide';

export interface NavItem {
  to: string;
  label: string;
  icon: React.ReactNode;
  end?: boolean;
  /** Heading shown above the first item of a group */
  group?: string;
  /** Count shown as a pill (e.g. pending requests); hidden when 0 */
  badge?: number;
}

export const PortalLayout: React.FC<{
  portalTitle: string;
  navItems: NavItem[];
  unreadNotifications?: number;
  children: React.ReactNode;
}> = ({ portalTitle, navItems, children }) => {
  const { user, logout } = useAuth();
  const {
    lowBandwidth,
    setLowBandwidth,
    largeText,
    setLargeText,
    highContrast,
    setHighContrast,
    t,
  } = useAccessibility();
  const [mobileOpen, setMobileOpen] = useState(false);
  const roleLabel = (role: string) => {
    const key = `ly_role_${role}`;
    const text = t(key);
    return text === key ? role : text;
  };
  const navigate = useNavigate();

  const handleLogout = async () => {
    await logout();
    navigate('/');
  };

  const toggleClass = (on: boolean) =>
    `inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-medium transition-colors ${
      on ? 'bg-sky-50 text-sky-800 ring-1 ring-inset ring-sky-200' : 'text-slate-500 hover:bg-slate-100 hover:text-slate-700'
    }`;
  const initials = (user?.full_name || '?')
    .replace(/^dr\.?\s+/i, '')
    .split(/\s+/)
    .filter((w) => w && !/^demo$/i.test(w))
    .slice(0, 2)
    .map((w) => w[0]!.toUpperCase())
    .join('');

  return (
    <div className="flex min-h-screen flex-col lg:flex-row">
      {/* Mobile Header */}
      <header className="flex items-center justify-between border-b border-slate-200/70 bg-white/90 px-4 py-3 backdrop-blur lg:hidden">
        <div className="flex items-center gap-2.5">
          <BrandMark size="sm" />
          <span className="font-display font-semibold text-slate-900">{t('appTitle')}</span>
        </div>
        <button
          aria-label={t('ly_toggle_nav')}
          onClick={() => setMobileOpen(!mobileOpen)}
          className="rounded-lg p-2 text-slate-700 hover:bg-slate-100"
        >
          {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </button>
      </header>

      {/* Sidebar */}
      <aside
        className={`${
          mobileOpen ? 'block' : 'hidden'
        } w-full shrink-0 border-r border-slate-200/70 bg-white/85 backdrop-blur lg:sticky lg:top-0 lg:block lg:h-screen lg:w-64 lg:overflow-y-auto`}
      >
        <div className="flex min-h-full flex-col justify-between">
          <div>
            <div className="hidden items-center gap-3 px-5 pb-3 pt-5 lg:flex">
              <BrandMark />
              <div className="min-w-0">
                <p className="font-display text-[15px] font-semibold leading-tight text-slate-900">{t('appTitle')}</p>
                <p className="truncate text-xs text-slate-500">{portalTitle}</p>
              </div>
            </div>

            {user?.is_demo && (
              <div className="px-5 pt-2">
                <Badge tone="amber">{t('demoBadge')}</Badge>
              </div>
            )}

            <nav aria-label={t('ly_portal_nav')} className="space-y-0.5 px-3 py-4">
              {navItems.map((item) => (
                <React.Fragment key={item.to}>
                {item.group && <p className="px-3 pb-1 pt-4 text-xs font-medium text-slate-500">{item.group}</p>}
                <NavLink
                  to={item.to}
                  end={item.end}
                  onClick={() => setMobileOpen(false)}
                  className={({ isActive }) =>
                    `flex items-center gap-3 rounded-lg px-3 py-2 text-sm transition-colors [&>svg]:h-4 [&>svg]:w-4 ${
                      isActive
                        ? 'bg-sky-50 font-medium text-sky-900 shadow-ring [&>svg]:text-sky-700'
                        : 'text-slate-600 hover:bg-slate-100/70 hover:text-slate-900 [&>svg]:text-slate-400'
                    }`
                  }
                >
                  {item.icon}
                  <span>{item.label}</span>
                  {!!item.badge && (
                    <span className="ml-auto min-w-[1.25rem] rounded-full bg-sky-700 px-1.5 py-0.5 text-center text-[10px] font-semibold leading-none text-white">
                      {item.badge}
                    </span>
                  )}
                </NavLink>
                </React.Fragment>
              ))}
            </nav>
          </div>

          <div className="space-y-3 border-t border-slate-200/70 p-4">
            <div className="flex items-center gap-3 px-1 text-xs">
              <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-teal-100 to-sky-100 font-display text-[13px] font-semibold text-sky-800 ring-1 ring-inset ring-sky-200/70">
                {initials || '?'}
              </div>
              <div className="min-w-0">
                <p className="truncate font-medium text-slate-900">{user?.full_name}</p>
                <p className="truncate text-slate-500">{user?.email}</p>
                <div className="mt-0.5 flex items-center gap-1 text-slate-500">
                  <ShieldCheck className="h-3 w-3 text-teal-600" />
                  <span>{user ? roleLabel(user.role) : null}</span>
                </div>
              </div>
            </div>
            <Button variant="outline" className="w-full" onClick={handleLogout}>
              <LogOut className="h-4 w-4" />
              {t('signOut')}
            </Button>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Top Accessibility & Utility Bar */}
        <div className="sticky top-0 z-20 flex flex-wrap items-center justify-between gap-2 border-b border-slate-200/70 bg-white/80 px-4 py-2 backdrop-blur-md sm:px-6">
          <div className="flex items-center gap-2 rounded-full bg-rose-50/80 px-3 py-1 text-xs text-rose-700 ring-1 ring-inset ring-rose-100">
            <PhoneCall className="h-3.5 w-3.5" />
            <span className="font-medium">{t('emergencyBanner')}</span>
          </div>
          <div className="flex flex-wrap items-center gap-1">
            <LanguageSelect />
            <span className="mx-1 hidden h-4 w-px bg-slate-200 sm:block" aria-hidden="true" />
            <button
              type="button"
              aria-pressed={lowBandwidth}
              onClick={() => setLowBandwidth(!lowBandwidth)}
              className={toggleClass(lowBandwidth)}
            >
              <WifiOff className="h-3.5 w-3.5" />
              {t('lowBandwidth')}
            </button>
            <button
              type="button"
              aria-pressed={largeText}
              onClick={() => setLargeText(!largeText)}
              className={toggleClass(largeText)}
            >
              <Type className="h-3.5 w-3.5" />
              {t('largeText')}
            </button>
            <button
              type="button"
              aria-pressed={highContrast}
              onClick={() => setHighContrast(!highContrast)}
              className={toggleClass(highContrast)}
            >
              <Eye className="h-3.5 w-3.5" />
              {t('highContrast')}
            </button>
            <NotificationBell />
          </div>
        </div>

        <main className="mx-auto w-full max-w-7xl flex-1 animate-fade-up p-4 pb-24 sm:p-6 sm:pb-24 lg:p-8 lg:pb-24">{children}</main>
      </div>
      <DemoGuide />
    </div>
  );
};
