/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#15171A",
        paper: "#F7F5EF",
        blurple: "#5865F2",
        verified: "#1F9D68",
        amber: "#D9901A",
        line: "#D8D3C7",
      },
      fontFamily: {
        display: ["Space Grotesk", "Sora", "Inter", "system-ui", "sans-serif"],
        body: ["Inter", "system-ui", "sans-serif"],
        mono: ["JetBrains Mono", "IBM Plex Mono", "Consolas", "monospace"],
      },
      boxShadow: {
        panel: "0 18px 50px rgba(21, 23, 26, 0.08)",
      },
    },
  },
  plugins: [],
};
