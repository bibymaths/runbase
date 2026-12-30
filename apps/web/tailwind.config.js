/** @type {import('tailwindcss').Config} */
module.exports = {
  darkMode: 'class',
  content: [
    './app/**/*.{js,ts,jsx,tsx}',
    './components/**/*.{js,ts,jsx,tsx}',
    // The shared UI package.
    '../../packages/ui/**/*.{ts,tsx}',
  ],
  theme: {
    extend: {
      fontFamily: { sans: ['Ubuntu', 'system-ui', 'sans-serif'] },
      colors: {
        accent: {
          50:  "rgb(var(--accent-rgb) / 0.05)",
          100: "rgb(var(--accent-rgb) / 0.10)",
          200: "rgb(var(--accent-rgb) / 0.20)",
          300: "rgb(var(--accent-rgb) / 0.40)",
          400: "rgb(var(--accent-rgb) / 0.60)",
          500: "rgb(var(--accent-rgb) / 1)",
          600: "rgb(var(--accent-rgb) / 0.85)",
          700: "rgb(var(--accent-rgb) / 0.70)",
          800: "rgb(var(--accent-rgb) / 0.55)",
          900: "rgb(var(--accent-rgb) / 0.40)",
          950: "rgb(var(--accent-rgb) / 0.05)",
        },
      },
    },
  },
  plugins: [],
}
