/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        background: "#0c0d0e", // Głębsza czerń Matrix
        primary: "#10b981",    // Emerald 500
        emerald: {
          400: "#34d399",
          500: "#10b981",
          600: "#059669",
          800: "#065f46",
        }
      },
      borderRadius: {
        'cinematic': '0.75rem', // Przymusowy radius 12px
      }
    },
  },
  plugins: [],
}
