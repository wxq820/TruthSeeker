/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        dark: {
          50: '#0d0d12',
          100: '#111116',
          200: '#131318',
          300: '#1a1a21',
          400: '#222230',
          500: '#2C2C34',
          600: '#3A3A44',
        },
        primary: {
          DEFAULT: '#4A90D9',
          light: '#6BA3E0',
          dark: '#357ABD',
        },
        accent: {
          purple: '#BF5AF2',
          green: '#34C759',
          orange: '#FF9500',
          red: '#FF453A',
        },
      },
      spacing: {
        'xs': '4px',
        'sm': '8px',
        'md': '12px',
        'lg': '16px',
        'xl': '24px',
        '2xl': '32px',
      },
      borderRadius: {
        'sm': '4px',
        'md': '8px',
        'lg': '12px',
      },
    },
  },
  plugins: [],
}
