import React from 'react';
import { clsx } from 'clsx';
import { AlertTriangle, CheckCircle2, Info, OctagonAlert } from 'lucide-react';

/** MediBridge mark: a plain medical cross on a soft clinical-blue tile. */
export const BrandMark: React.FC<{ size?: 'sm' | 'md'; className?: string }> = ({ size = 'md', className }) => (
  <div
    aria-hidden="true"
    className={clsx(
      'flex shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-sky-600 to-sky-800 text-white shadow-sm ring-1 ring-inset ring-white/10',
      size === 'sm' ? 'h-7 w-7' : 'h-9 w-9',
      className
    )}
  >
    <svg viewBox="0 0 24 24" className={size === 'sm' ? 'h-4 w-4' : 'h-5 w-5'} fill="currentColor">
      <path d="M9.5 3.5h5v6h6v5h-6v6h-5v-6h-6v-5h6z" />
    </svg>
  </div>
);

export const Card: React.FC<{
  children: React.ReactNode;
  className?: string;
}> = ({ children, className }) => (
  <div className={clsx('card-surface rounded-xl border border-slate-200/70 bg-white p-5 shadow-sm', className)}>{children}</div>
);

/** Page title with an optional line of explanation and actions on the right. */
export const PageHeader: React.FC<{
  title: string;
  subtitle?: React.ReactNode;
  actions?: React.ReactNode;
  icon?: React.ReactNode;
}> = ({ title, subtitle, actions, icon }) => (
  <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
    <div className="flex min-w-0 items-start gap-3">
      {icon && <div className="mt-0.5 rounded-xl bg-sky-50 p-2 text-sky-700 ring-1 ring-inset ring-sky-100 [&>svg]:h-5 [&>svg]:w-5">{icon}</div>}
      <div className="min-w-0">
        <h1 className="text-xl font-semibold text-slate-900">{title}</h1>
        {subtitle && <p className="mt-0.5 max-w-3xl text-sm text-slate-500">{subtitle}</p>}
      </div>
    </div>
    {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
  </div>
);

/** Small heading inside a card. */
export const SectionTitle: React.FC<{ children: React.ReactNode; hint?: React.ReactNode; right?: React.ReactNode; className?: string }> = ({
  children,
  hint,
  right,
  className,
}) => (
  <div className={clsx('mb-3 flex items-start justify-between gap-3', className)}>
    <div className="min-w-0">
      <h2 className="text-[15px] font-semibold text-slate-900">{children}</h2>
      {hint && <p className="mt-0.5 text-xs text-slate-500">{hint}</p>}
    </div>
    {right}
  </div>
);

export const Button: React.FC<
  React.ButtonHTMLAttributes<HTMLButtonElement> & {
    variant?: 'primary' | 'secondary' | 'outline' | 'danger' | 'ghost' | 'soft';
    size?: 'sm' | 'md';
  }
> = ({ variant = 'primary', size = 'md', className, children, ...props }) => {
  const variants = {
    primary: 'bg-sky-700 text-white shadow-sm hover:bg-sky-800 disabled:bg-sky-300 disabled:shadow-none',
    secondary: 'bg-teal-700 text-white shadow-sm hover:bg-teal-800 disabled:bg-teal-300',
    outline: 'border border-slate-200 bg-white text-slate-700 shadow-sm hover:border-slate-300 hover:bg-slate-50 disabled:text-slate-400',
    danger: 'bg-rose-700 text-white shadow-sm hover:bg-rose-800 disabled:bg-rose-300',
    ghost: 'text-slate-600 hover:bg-slate-100 hover:text-slate-800',
    soft: 'bg-sky-50 text-sky-800 ring-1 ring-inset ring-sky-100 hover:bg-sky-100 disabled:opacity-60',
  };
  const sizes = {
    sm: 'h-8 px-3 text-xs',
    md: 'h-10 px-4 text-sm',
  };
  return (
    <button
      className={clsx(
        'inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-lg font-medium transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sky-300 focus-visible:ring-offset-1 active:translate-y-px disabled:cursor-not-allowed disabled:active:translate-y-0',
        variants[variant],
        sizes[size],
        className
      )}
      {...props}
    >
      {children}
    </button>
  );
};

export const Badge: React.FC<{
  children: React.ReactNode;
  tone?: 'neutral' | 'blue' | 'green' | 'amber' | 'red';
  className?: string;
}> = ({ children, tone = 'neutral', className }) => {
  const tones = {
    neutral: 'bg-slate-100 text-slate-700 ring-slate-200/80',
    blue: 'bg-sky-50 text-sky-800 ring-sky-200/70',
    green: 'bg-emerald-50 text-emerald-800 ring-emerald-200/70',
    amber: 'bg-amber-50 text-amber-800 ring-amber-200/70',
    red: 'bg-rose-50 text-rose-800 ring-rose-200/70',
  };
  return (
    <span className={clsx('inline-flex shrink-0 items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-medium ring-1 ring-inset', tones[tone], className)}>
      {children}
    </span>
  );
};

const labelClass = 'block text-xs font-medium text-slate-600';
export const fieldClass =
  'w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 shadow-sm transition-shadow placeholder:text-slate-400 focus:border-sky-500 focus:outline-none focus:ring-4 focus:ring-sky-100';

export const Input: React.FC<React.InputHTMLAttributes<HTMLInputElement> & { label?: string }> = ({
  label,
  className,
  id,
  ...props
}) => (
  <div className="space-y-1">
    {label && (
      <label htmlFor={id} className={labelClass}>
        {label}
      </label>
    )}
    <input id={id} className={clsx(fieldClass, className)} {...props} />
  </div>
);

export const Select: React.FC<React.SelectHTMLAttributes<HTMLSelectElement> & { label?: string }> = ({
  label,
  className,
  id,
  children,
  ...props
}) => (
  <div className="space-y-1">
    {label && (
      <label htmlFor={id} className={labelClass}>
        {label}
      </label>
    )}
    <select id={id} className={clsx(fieldClass, className)} {...props}>
      {children}
    </select>
  </div>
);

export const Alert: React.FC<{
  tone?: 'info' | 'warning' | 'danger' | 'success';
  title?: string;
  children: React.ReactNode;
}> = ({ tone = 'info', title, children }) => {
  const styles = {
    info: 'border-sky-200/70 bg-sky-50/70 text-sky-900 [&_.alert-icon]:text-sky-600',
    warning: 'border-amber-200/80 bg-amber-50/70 text-amber-900 [&_.alert-icon]:text-amber-600',
    danger: 'border-rose-200/80 bg-rose-50/70 text-rose-900 [&_.alert-icon]:text-rose-600',
    success: 'border-emerald-200/80 bg-emerald-50/70 text-emerald-900 [&_.alert-icon]:text-emerald-600',
  };
  const Icon = { info: Info, warning: AlertTriangle, danger: OctagonAlert, success: CheckCircle2 }[tone];
  return (
    <div role="alert" className={clsx('flex gap-2.5 rounded-xl border p-3.5 text-sm', styles[tone])}>
      <Icon className="alert-icon mt-0.5 h-4 w-4 shrink-0" />
      <div className="min-w-0">
        {title && <p className="mb-0.5 font-semibold">{title}</p>}
        <div>{children}</div>
      </div>
    </div>
  );
};

export const StatCard: React.FC<{
  label: string;
  value: string | number;
  hint?: string;
  icon?: React.ReactNode;
}> = ({ label, value, hint, icon }) => (
  <Card className="flex items-start justify-between transition-shadow hover:shadow-md">
    <div>
      <p className="text-xs font-medium text-slate-500">{label}</p>
      <p className="mt-1.5 font-display text-2xl font-semibold tabular-nums text-slate-900">{value}</p>
      {hint && <p className="mt-1 text-xs text-slate-500">{hint}</p>}
    </div>
    {icon && <div className="rounded-lg bg-sky-50 p-2 text-sky-700 ring-1 ring-inset ring-sky-100 [&>svg]:h-4 [&>svg]:w-4">{icon}</div>}
  </Card>
);

/** A quiet placeholder for empty lists. */
export const EmptyState: React.FC<{ icon?: React.ReactNode; title: string; body?: React.ReactNode; action?: React.ReactNode }> = ({ icon, title, body, action }) => (
  <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-200 bg-slate-50/60 px-6 py-8 text-center">
    {icon && <div className="mb-2 text-slate-400 [&>svg]:h-6 [&>svg]:w-6">{icon}</div>}
    <p className="text-sm font-medium text-slate-700">{title}</p>
    {body && <p className="mt-1 max-w-sm text-xs text-slate-500">{body}</p>}
    {action && <div className="mt-3">{action}</div>}
  </div>
);
