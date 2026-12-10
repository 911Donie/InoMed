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

export interface NavItem {
  to: string;
  label: string;
  icon: React.ReactNode;
  end?: boolean;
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
    navigate('/login');
  };

  const toggleClass = (on: boolean) =>
    `inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-xs font-medium transition-colors ${
      on ? 'border-sky-300 bg-sky-50 text-sky-800' : 'border-transparent text-slate-500 hover:bg-slate-100 hover:text-slate-700'
    }`;

  return (
    <div className="flex min-h-screen flex-col bg-slate-50 lg:flex-row">
      {/* Mobile Header */}
      <header className="flex items-center justify-between border-b border-slate-200 bg-white px-4 py-3 lg:hidden">
        <div className="flex items-center gap-2.5">
          <BrandMark size="sm" />
          <span className="font-semibold text-slate-900">{t('appTitle')}</span>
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
        } w-full shrink-0 border-r border-slate-200 bg-white lg:sticky lg:top-0 lg:block lg:h-screen lg:w-64 lg:overflow-y-auto`}
      >
        <div className="flex min-h-full flex-col justify-between">
          <div>
            <div className="hidden items-center gap-3 border-b border-slate-200 px-5 py-4 lg:flex">
              <BrandMark />
              <div className="min-w-0">
                <p className="text-[15px] font-semibold leading-tight text-slate-900">{t('appTitle')}</p>
                <p className="truncate text-xs text-slate-500">{portalTitle}</p>
              </div>
            </div>

            {user?.is_demo && (
              <div className="px-5 pt-4">
                <Badge tone="amber">{t('demoBadge')}</Badge>
              </div>
            )}

            <nav aria-label={t('ly_portal_nav')} className="space-y-0.5 py-4 pr-3">
              {navItems.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.end}
                  onClick={() => setMobileOpen(false)}
                  className={({ isActive }) =>
                    `flex items-center gap-3 rounded-r-md border-l-[3px] py-2 pl-[17px] pr-3 text-sm transition-colors [&>svg]:h-4 [&>svg]:w-4 ${
                      isActive
                        ? 'border-sky-700 bg-sky-50 font-medium text-sky-900 [&>svg]:text-sky-700'
                        : 'border-transparent text-slate-600 hover:bg-slate-50 hover:text-slate-900 [&>svg]:text-slate-400'
                    }`
                  }
                >
                  {item.icon}
                  <span>{item.label}</span>
                </NavLink>
              ))}
            </nav>
          </div>

          <div className="space-y-3 border-t border-slate-200 p-4">
            <div className="px-1 text-xs">
              <p className="font-medium text-slate-900">{user?.full_name}</p>
              <p className="truncate text-slate-500">{user?.email}</p>
              <div className="mt-1.5 flex items-center gap-1.5 text-slate-500">
                <ShieldCheck className="h-3.5 w-3.5 text-teal-600" />
                <span>{user ? roleLabel(user.role) : null}</span>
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
      <div className="flex flex-1 flex-col">
        {/* Top Accessibility & Utility Bar */}
        <div className="sticky top-0 z-20 flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 bg-white/95 px-4 py-2 backdrop-blur sm:px-6">
          <div className="flex items-center gap-2 text-xs text-rose-700">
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

        <main className="mx-auto w-full max-w-7xl flex-1 p-4 sm:p-6 lg:p-8">{children}</main>
      </div>
    </div>
  );
};
