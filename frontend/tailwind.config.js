/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        forest: {
          DEFAULT: "#246B45",
          dark: "#1B5235",
          light: "#2F8456",
        },
        leaf: {
          DEFAULT: "#78A95B",
          soft: "#A3C78C",
        },
        cream: "#F7F8F2",
        sage: {
          DEFAULT: "#E8F0E4",
          border: "#D5E2CF",
          muted: "#5A7260",
        },
        ink: "#1E3325",
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "sans-serif"],
        display: ["Plus Jakarta Sans", "Inter", "system-ui", "sans-serif"],
      },
      boxShadow: {
        card: "0 2px 12px rgba(30, 51, 37, 0.06)",
        soft: "0 6px 24px rgba(36, 107, 69, 0.08)",
      },
    },
  },
  plugins: [],
};
