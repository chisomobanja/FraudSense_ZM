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
        black: "#FFFFFF",
        surface: "#F9FAFB",
        elevated: "#F3F4F6",
        card: "transparent",
        fraud: "#E8192C",
        safe: "#00CC6A",
        warning: "#FFB300",
        info: "#1565C0",
        "text-primary": "#1A1A1A",
        "text-secondary": "#4B5563",
        "text-muted": "#9CA3AF",
        border: "#E5E7EB",
        "border-subtle": "#F3F4F6",
        info: "#1565C0",
      },
    },
  },
  plugins: [],
};
