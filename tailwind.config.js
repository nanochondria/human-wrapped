/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    "./templates/**/*.html",
    "./static/js/**/*.js"
  ],
  theme: {
    extend: {
      colors: {
        obsidian: "#07080B",
        hull: "#111318",
        terminal: "#0B0D12",
        "solar-gold": "#F2B84B",
        champagne: "#FFE299",
        "eridian-bronze": "#B88228",
        ivory: "#F4EFE4",
        paper: "#F5EFE2",
        "tau-emerald": "#38C448",
        "xenonite-blue": "#9CC3DF",
        astrophage: "#B8252A",
        orrery: "#C97828"
      },
      fontFamily: {
        display: ['"Unbounded"', "system-ui", "sans-serif"],
        mono: ['"JetBrains Mono"', "ui-monospace", "SFMono-Regular", "monospace"],
        sans: ['"Inter"', "system-ui", "-apple-system", "sans-serif"]
      },
      boxShadow: {
        "gold-glow": "0 0 28px rgba(242, 184, 75, 0.18)",
        "crimson-glow": "0 0 40px rgba(184, 37, 42, 0.25)"
      }
    }
  },
  plugins: []
};
