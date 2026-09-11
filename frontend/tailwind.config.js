/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        bg: {
          primary: "#07080D",
          secondary: "#0D0F1B",
          card: "#111325",
        },
        border: {
          default: "#181A2B",
          subtle: "#141626",
        },
        text: {
          primary: "#E4E5F0",
          secondary: "#8A8DA8",
          muted: "#32354E",
        },
        accent: {
          purple: "#6E63FF",
          "purple-light": "#9B8FFF",
        },
        success: "#00C896",
        warning: "#F5A623",
        error: "#E85555",
      },
      fontFamily: {
        sans: ["system-ui", "-apple-system", "BlinkMacSystemFont", "Segoe UI", "Roboto", "Helvetica Neue", "Arial", "sans-serif"],
        mono: ["SF Mono", "Menlo", "Consolas", "Courier New", "monospace"],
      },
      animation: {
        "pulse-slow": "pulse 3s cubic-bezier(0.4, 0, 0.6, 1) infinite",
        "shimmer": "shimmer 2s infinite linear",
      },
      keyframes: {
        shimmer: {
          "0%": { backgroundPosition: "-200% 0" },
          "100%": { backgroundPosition: "200% 0" },
        },
      },
    },
  },
  plugins: [],
}
