/** @type {import('tailwindcss').Config} */
export default {
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Montserrat", "sans-serif"],
        display: ["Anton", "sans-serif"],
      },
      colors: {
        black: "#0A0A0A",
        surface: "#111111",
        elevated: "#1A1A1A",
        card: "transparent",
        fraud: "#E8192C",
        safe: "#00CC6A",
        warning: "#FFB300",
        info: "#1565C0",
        "text-primary": "#F5F5F5",
        "text-secondary": "#888888",
        "text-muted": "#555555",
        border: "#222222",
        "border-subtle": "#1C1C1C",
        info: "#1565C0",
      },
    },
  },
  plugins: [],
};
