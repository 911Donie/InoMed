/** @type {import('tailwindcss').Config} */
// The palette keeps Tailwind's names so every screen inherits it:
// sky = indigo dye, teal and emerald = neem leaf, amber = turmeric, rose = hibiscus, slate = ink with a violet tint.
const leaf = {
  50: '#eff8f2', 100: '#d8eee0', 200: '#b2dcc2', 300: '#82c49c', 400: '#4fa574', 500: '#2f8a59',
  600: '#257549', 700: '#1f6440', 800: '#1a5035', 900: '#14402b', 950: '#0a2418',
};

export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['"Anek Latin Variable"', '"Anek Tamil Variable"', '"Anek Devanagari Variable"', 'system-ui', 'sans-serif'],
      },
      fontSize: {
        xs: ['0.8125rem', { lineHeight: '1.2rem' }],
        sm: ['0.9375rem', { lineHeight: '1.4rem' }],
      },
      colors: {
        sky: {
          50: '#f1f2fc', 100: '#e1e4f8', 200: '#c5caf1', 300: '#a0a8e6', 400: '#747fd6', 500: '#4f5bc4',
          600: '#3d47aa', 700: '#30388c', 800: '#272d70', 900: '#1e2254', 950: '#13163a',
        },
        teal: leaf,
        emerald: leaf,
        amber: {
          50: '#fff8e5', 100: '#feedbd', 200: '#fcdd85', 300: '#f9c846', 400: '#f3b115', 500: '#d99500',
          600: '#b37800', 700: '#8a5c00', 800: '#6b4700', 900: '#4d3300', 950: '#2e1f00',
        },
        rose: {
          50: '#fdf1f4', 100: '#fadfe6', 200: '#f4bcca', 300: '#eb90a6', 400: '#dc5c7c', 500: '#c93a60',
          600: '#b02449', 700: '#8f1a3a', 800: '#73162f', 900: '#571125', 950: '#330814',
        },
        slate: {
          50: '#f7f7fb', 100: '#eeeef5', 200: '#dfe0ea', 300: '#c4c6d6', 400: '#8b8ea6', 500: '#666982',
          600: '#4e516a', 700: '#3a3d54', 800: '#262940', 900: '#171930', 950: '#0d0f20',
        },
      },
    },
  },
  plugins: [],
}
