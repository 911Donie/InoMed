/** @type {import('tailwindcss').Config} */

// MediBridge clinical palette.
// The app's components use Tailwind's default colour families (sky, teal, rose, amber,
// emerald, slate). Re-tuning those families here gives the whole portal a calm,
// hospital-style look without touching every class name: muted clinical blue as the
// primary, sage teal as the secondary, and desaturated status colours that still meet
// WCAG AA contrast at the 700/800 shades used for text.
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        // Inter has no Tamil or Devanagari letters; the Anek fonts supply them
        sans: ['Inter', '"Anek Tamil Variable"', '"Anek Devanagari Variable"', 'system-ui', '-apple-system', 'Segoe UI', 'Roboto', 'sans-serif'],
        display: ['"Plus Jakarta Sans"', 'Inter', '"Anek Tamil Variable"', '"Anek Devanagari Variable"', 'system-ui', 'sans-serif'],
      },
      colors: {
        // Primary: clinical blue
        sky: {
          50: '#f1f7fa',
          100: '#e1eef4',
          200: '#c3dde8',
          300: '#97c3d6',
          400: '#62a2bd',
          500: '#3f86a3',
          600: '#2d6d89',
          700: '#255a72',
          800: '#1f4a5e',
          900: '#1a3d4d',
        },
        // Secondary: sage teal
        teal: {
          50: '#f2f8f6',
          100: '#e0efea',
          200: '#c3ded5',
          300: '#9cc7b9',
          400: '#6eaa98',
          500: '#4d8e7c',
          600: '#3b7464',
          700: '#315f53',
          800: '#294d44',
          900: '#223f38',
        },
        // Status: muted clinical red
        rose: {
          50: '#fbf4f4',
          100: '#f5e3e3',
          200: '#ebc8c8',
          300: '#dca2a2',
          400: '#c77777',
          500: '#b05757',
          600: '#984444',
          700: '#7f3737',
          800: '#672e2e',
          900: '#552828',
        },
        // Status: muted ochre
        amber: {
          50: '#fbf8ef',
          100: '#f4ebd3',
          200: '#e8d6aa',
          300: '#d8ba76',
          400: '#c69d4c',
          500: '#ad8235',
          600: '#8f682a',
          700: '#735325',
          800: '#5f4522',
          900: '#4f3920',
        },
        // Status: muted green
        emerald: {
          50: '#f1f7f2',
          100: '#dfeee2',
          200: '#c0dcc6',
          300: '#97c3a1',
          400: '#6ca67a',
          500: '#4f8a5e',
          600: '#3e704b',
          700: '#345b3f',
          800: '#2c4a35',
          900: '#253d2d',
        },
        // Neutrals: cool clinical grey
        slate: {
          50: '#f5f7f8',
          100: '#eceff2',
          200: '#dde2e7',
          300: '#c5ccd4',
          400: '#98a2ae',
          500: '#6b7684',
          600: '#525c69',
          700: '#3d4652',
          800: '#2a313b',
          900: '#1b2129',
        },
      },
      borderRadius: {
        lg: '0.5rem',
        xl: '0.75rem',
        '2xl': '1rem',
      },
      boxShadow: {
        sm: '0 1px 2px rgba(16, 24, 40, 0.04)',
        DEFAULT: '0 1px 3px rgba(16, 24, 40, 0.06), 0 1px 2px rgba(16, 24, 40, 0.03)',
        md: '0 4px 14px -4px rgba(16, 24, 40, 0.08)',
        lg: '0 14px 32px -10px rgba(16, 24, 40, 0.14)',
        ring: '0 0 0 1px rgba(16, 24, 40, 0.04), 0 1px 2px rgba(16, 24, 40, 0.04)',
      },
      keyframes: {
        'fade-up': { from: { opacity: '0', transform: 'translateY(4px)' }, to: { opacity: '1', transform: 'none' } },
      },
      animation: {
        'fade-up': 'fade-up 0.25s ease-out both',
      },
    },
  },
  plugins: [],
}
