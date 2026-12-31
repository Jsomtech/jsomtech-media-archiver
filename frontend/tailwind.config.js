/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        jsom: {
          navy: '#002244',
          'navy-mid': '#1A2853',
          'navy-dark': '#001730',
          lime: '#97F827',
          'lime-dark': '#7AD615',
          slate: '#F4F6FA',
        },
      },
      fontFamily: {
        sans: ['Inter', 'Plus Jakarta Sans', 'system-ui', '-apple-system', 'sans-serif'],
      },
      boxShadow: {
        card: '0 1px 3px 0 rgba(0, 34, 68, 0.06), 0 1px 2px -1px rgba(0, 34, 68, 0.04)',
        elevated: '0 10px 25px -5px rgba(0, 34, 68, 0.12), 0 8px 10px -6px rgba(0, 34, 68, 0.06)',
      },
    },
  },
  plugins: [],
};
