import React from 'react';

/** An open loop around a turmeric centre: care that comes back to the patient. */
export const Logo: React.FC<{ className?: string }> = ({ className }) => (
  <svg viewBox="0 0 32 32" className={className} aria-hidden>
    <path d="M16 4a12 12 0 1 1-10.4 6" fill="none" stroke="currentColor" strokeWidth="4" strokeLinecap="round" />
    <circle cx="16" cy="16" r="4.5" fill="#f3b115" />
  </svg>
);
