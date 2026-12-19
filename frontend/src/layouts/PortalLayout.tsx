import React, { useState } from 'react';
import { NavLink, useNavigate } from 'react-router-dom';
import {
  Eye,
  LogOut,
  Menu,
  ShieldCheck,
  Type,
  WifiOff,
  X,
} from 'lucide-react';
import { useAccessibility } from '../contexts/AccessibilityContext';
import { useAuth } from '../contexts/AuthContext';
import { Badge, Button } from '../components/ui/Primitives';
import { LanguageSelect } from '../components/LanguageSelect';
import { NotificationBell } from '../components/NotificationBell';
import { DemoGuide } from '../features/careloop/DemoGuide';
import { Logo } from '../components/Logo';

export interface NavItem {
  to: string;
  label: string;
  icon: React.ReactNode;
  end?: boolean;
  /** Heading shown above the first item of a group */
  group?: string;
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

  return (
    <div className="flex min-h-screen flex-col bg-slate-50 lg:flex-row">
      {/* Mobile Header */}
      <header className="flex items-center justify-between border-b border-slate-200 bg-white px-4 py-3 lg:hidden">
        <div className="flex items-center gap-2">
          <Logo className="h-7 w-7 text-sky-700" />
          <span className="font-bold text-slate-900">{t('appTitle')}</span>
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
        } w-full shrink-0 border-r border-slate-200 bg-white lg:block lg:w-64`}
      >
        <div className="flex h-full flex-col justify-between p-4">
          <div>
            <div className="hidden items-center gap-2.5 px-2 py-2 lg:flex">
              <Logo className="h-9 w-9 shrink-0 text-sky-700" />
              <div>
                <p className="text-base font-bold leading-tight text-slate-900">{t('appTitle')}</p>
                <p className="text-xs text-slate-600">{portalTitle}</p>
              </div>
            </div>

            {user?.is_demo && (
              <div className="mt-3 px-2">
                <Badge tone="amber">{t('demoBadge')}</Badge>
              </div>
            )}

            <nav aria-label={t('ly_portal_nav')} className="mt-5 space-y-1">
              {navItems.map((item) => (
                <React.Fragment key={item.to}>
                {item.group && <p className="px-3 pb-1 pt-4 text-xs font-semibold text-slate-600">{item.group}</p>}
                <NavLink
                  to={item.to}
                  end={item.end}
                  onClick={() => setMobileOpen(false)}
                  className={({ isActive }) =>
                    `flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                      isActive
                        ? 'bg-sky-100 font-semibold text-sky-900'
                        : 'text-slate-700 hover:bg-slate-100'
                    }`
                  }
                >
                  {item.icon}
                  <span>{item.label}</span>
                </NavLink>
                </React.Fragment>
              ))}
            </nav>
          </div>

          <div className="mt-6 space-y-3 border-t border-slate-200 pt-4">
            <div className="rounded-lg bg-slate-50 p-3 text-xs">
              <p className="font-semibold text-slate-900">{user?.full_name}</p>
              <p className="truncate text-slate-500">{user?.email}</p>
              <div className="mt-1.5 flex items-center gap-1.5">
                <ShieldCheck className="h-3.5 w-3.5 text-teal-700" />
                <span className="text-slate-700">{user ? roleLabel(user.role) : null}</span>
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
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 bg-white px-4 py-2.5 sm:px-6">
          <div className="flex items-center gap-2 text-xs text-rose-700">
            <span className="font-semibold">{t('emergencyBanner')}</span>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <LanguageSelect />
            <button
              type="button"
              aria-pressed={lowBandwidth}
              onClick={() => setLowBandwidth(!lowBandwidth)}
              className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1 text-xs font-medium ${
                lowBandwidth ? 'border-teal-600 bg-teal-50 text-teal-800' : 'border-slate-200 text-slate-700'
              }`}
            >
              <WifiOff className="h-3.5 w-3.5" />
              {t('lowBandwidth')}
            </button>
            <button
              type="button"
              aria-pressed={largeText}
              onClick={() => setLargeText(!largeText)}
              className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1 text-xs font-medium ${
                largeText ? 'border-sky-600 bg-sky-50 text-sky-800' : 'border-slate-200 text-slate-700'
              }`}
            >
              <Type className="h-3.5 w-3.5" />
              {t('largeText')}
            </button>
            <button
              type="button"
              aria-pressed={highContrast}
              onClick={() => setHighContrast(!highContrast)}
              className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1 text-xs font-medium ${
                highContrast ? 'border-slate-900 bg-slate-900 text-white' : 'border-slate-200 text-slate-700'
              }`}
            >
              <Eye className="h-3.5 w-3.5" />
              {t('highContrast')}
            </button>
            <NotificationBell />
          </div>
        </div>

        <main className="flex-1 p-4 pb-24 sm:p-6 sm:pb-24 lg:p-8 lg:pb-24">{children}</main>
      </div>
      <DemoGuide />
    </div>
  );
};
