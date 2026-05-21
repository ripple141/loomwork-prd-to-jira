/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        ink: {
          DEFAULT: '#1a1612',
          soft: '#2d2620',
          mute: '#5e544a',
          faint: '#9a8f81',
        },
        paper: {
          DEFAULT: '#f5f0e6',
          soft: '#ebe4d6',
          deep: '#1a1612',
        },
        amber: {
          flame: '#d4521a',
          glow: '#e8893a',
        },
        signal: {
          go: '#3d6a4a',
          warn: '#a06622',
          stop: '#8b2a2a',
        },
      },
      fontFamily: {
        display: ['"Fraunces"', 'Georgia', 'serif'],
        body: ['"Inter Tight"', 'system-ui', 'sans-serif'],
        mono: ['"JetBrains Mono"', 'ui-monospace', 'monospace'],
      },
      letterSpacing: {
        widest: '0.2em',
      },
    },
  },
  plugins: [],
}
