/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        background: '#0B0F19',
        surface: '#131B2E',
        'surface-highlight': '#1E293B',
        border: '#1E293B',
        accent: {
          blue: '#38BDF8',
          cyan: '#22D3EE',
          indigo: '#6366F1',
          green: '#10B981',
          amber: '#F59E0B',
          red: '#EF4444',
        }
      },
    },
  },
  plugins: [],
}
