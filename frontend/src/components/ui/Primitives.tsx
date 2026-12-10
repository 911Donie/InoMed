import React from 'react';
import { clsx } from 'clsx';

/** MediBridge mark: a plain medical cross on a clinical-blue tile. */
export const BrandMark: React.FC<{ size?: 'sm' | 'md'; className?: string }> = ({ size = 'md', className }) => (
  <div
    aria-hidden="true"
    className={clsx(
      'flex shrink-0 items-center justify-center rounded-md bg-sky-800 text-white',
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
  <div className={clsx('card-surface rounded-lg border border-slate-200 bg-white p-5', className)}>
    {children}
  </div>
);

export const Button: React.FC<
  React.ButtonHTMLAttributes<HTMLButtonElement> & {
    variant?: 'primary' | 'secondary' | 'outline' | 'danger' | 'ghost';
    size?: 'sm' | 'md';
  }
> = ({ variant = 'primary', size = 'md', className, children, ...props }) => {
  const variants = {
    primary: 'bg-sky-700 text-white hover:bg-sky-800 disabled:bg-sky-300',
    secondary: 'bg-teal-700 text-white hover:bg-teal-800 disabled:bg-teal-300',
    outline: 'border border-slate-300 bg-white text-slate-700 hover:border-slate-400 hover:bg-slate-50',
    danger: 'bg-rose-700 text-white hover:bg-rose-800 disabled:bg-rose-300',
    ghost: 'text-slate-600 hover:bg-slate-100 hover:text-slate-800',
  };
  const sizes = {
    sm: 'px-3 py-1.5 text-xs',
    md: 'px-4 py-2 text-sm',
  };
  return (
    <button
      className={clsx(
        'inline-flex items-center justify-center gap-2 rounded-md font-medium transition-colors focus-visible:outline-none disabled:cursor-not-allowed',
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
}> = ({ children, tone = 'neutral' }) => {
  const tones = {
    neutral: 'bg-slate-100 text-slate-700 border-slate-200',
    blue: 'bg-sky-50 text-sky-800 border-sky-200',
    green: 'bg-emerald-50 text-emerald-800 border-emerald-200',
    amber: 'bg-amber-50 text-amber-800 border-amber-200',
    red: 'bg-rose-50 text-rose-800 border-rose-200',
  };
  return (
    <span className={clsx('inline-flex items-center rounded border px-2 py-0.5 text-[11px] font-medium', tones[tone])}>
      {children}
    </span>
  );
};

const labelClass = 'block text-xs font-medium text-slate-600';
const fieldClass =
  'w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-sky-600 focus:outline-none focus:ring-2 focus:ring-sky-100';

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
    info: 'border-l-sky-600 bg-sky-50 text-sky-900',
    warning: 'border-l-amber-500 bg-amber-50 text-amber-900',
    danger: 'border-l-rose-600 bg-rose-50 text-rose-900',
    success: 'border-l-emerald-600 bg-emerald-50 text-emerald-900',
  };
  return (
    <div role="alert" className={clsx('rounded-md border border-l-4 border-slate-200 p-3.5 text-sm', styles[tone])}>
      {title && <p className="mb-1 font-semibold">{title}</p>}
      <div>{children}</div>
    </div>
  );
};

export const StatCard: React.FC<{
  label: string;
  value: string | number;
  hint?: string;
  icon?: React.ReactNode;
}> = ({ label, value, hint, icon }) => (
  <Card className="flex items-start justify-between">
    <div>
      <p className="text-xs font-medium text-slate-500">{label}</p>
      <p className="mt-1 text-2xl font-semibold tabular-nums text-slate-900">{value}</p>
      {hint && <p className="mt-1 text-xs text-slate-500">{hint}</p>}
    </div>
    {icon && <div className="text-slate-400">{icon}</div>}
  </Card>
);
