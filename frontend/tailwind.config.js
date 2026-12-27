/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        bg:      '#0D0A0E',
        card:    '#17141A',
        border:  '#2A252E',
        primary: '#E11D2E',
        'primary-dark': '#5A1A20',
        success: '#22C55E',
        warning: '#F59E0B',
        muted:   '#A8A3AD',
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
      },
      borderRadius: {
        DEFAULT: '10px',
        lg: '14px',
        xl: '18px',
        '2xl': '20px',
      },
      boxShadow: {
        'red-glow':  '0 0 60px 10px rgba(225,29,46,0.20)',
        'red-glow-sm': '0 0 20px 4px rgba(225,29,46,0.15)',
        card: '0 2px 20px rgba(0,0,0,0.5)',
      },
      backgroundImage: {
        'hero-gradient': 'radial-gradient(ellipse 60% 50% at 70% 50%, rgba(90,26,32,0.35) 0%, transparent 70%)',
      }
    },
  },
  plugins: [],
}
