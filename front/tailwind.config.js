/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        bg: {
          base:     '#0f1117',
          surface:  '#1a1d27',
          elevated: '#222535',
        },
        border: '#2e3147',
        text: {
          primary:   '#e8eaf0',
          secondary: '#8b90a8',
          muted:     '#555a72',
        },
        accent:         '#6c8fff',
        'accent-hover': '#5a7aff',
        green:          '#4caf88',
        yellow:         '#f5c842',
        red:            '#e05c5c',
      },
    },
  },
  plugins: [],
}
