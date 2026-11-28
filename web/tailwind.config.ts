import type { Config } from "tailwindcss";
import animate from "tailwindcss-animate";

// Every colour resolves to a token declared in src/app/globals.css (:root).
// `<alpha-value>` keeps Tailwind's opacity modifiers (bg-primary/20) working on oklch tokens.
const t = (name: string) => `color-mix(in oklab, var(--${name}) calc(<alpha-value> * 100%), transparent)`;
const ramp = (family: string, steps: number[]) => Object.fromEntries(steps.map((s) => [s, t(`${family}-${s}`)]));
const STEPS = [50, 100, 200, 300, 400, 500, 600, 700, 800, 900];

export default {
  darkMode: ["class"],
  content: ["./src/pages/**/*.{js,ts,jsx,tsx,mdx}", "./src/components/**/*.{js,ts,jsx,tsx,mdx}", "./src/app/**/*.{js,ts,jsx,tsx,mdx}"],
  theme: {
    container: { center: true, padding: "1rem", screens: { "2xl": "1440px" } },
    extend: {
      fontFamily: {
        sans: ["var(--font-body)"],
        display: ["var(--font-display)"],
        mono: ["var(--font-outlier)"],
      },
      colors: {
        white: t("surface"),
        // shadcn/ui
        border: t("border"),
        input: t("input"),
        ring: t("ring"),
        background: t("background"),
        foreground: t("foreground"),
        primary: { DEFAULT: t("primary"), foreground: t("primary-foreground"), deep: t("color-accent-deep"), soft: t("color-accent-soft") },
        secondary: { DEFAULT: t("secondary"), foreground: t("secondary-foreground") },
        destructive: { DEFAULT: t("destructive"), foreground: t("destructive-foreground") },
        muted: { DEFAULT: t("muted"), foreground: t("muted-foreground") },
        accent: { DEFAULT: t("accent"), foreground: t("accent-foreground") },
        popover: { DEFAULT: t("popover"), foreground: t("popover-foreground") },
        card: { DEFAULT: t("card"), foreground: t("card-foreground") },
        ink: { DEFAULT: t("color-ink"), 2: t("color-ink-2") },
        paper: { DEFAULT: t("color-paper"), 2: t("color-paper-2"), 3: t("color-paper-3") },
        brand: { DEFAULT: t("color-brand"), glass: t("color-brand-glass"), wave: t("color-brand-wave") },
        bubble: { in: t("bubble-in"), out: t("bubble-out") },
        tint: { mon: t("p-mon"), tue: t("p-tue"), wed: t("p-wed"), thu: t("p-thu"), fri: t("p-fri"), sat: t("p-sat"), sun: t("p-sun") },
        wa: { head: t("wa-head"), send: t("wa-send"), out: t("wa-out"), bar: t("wa-bar"), note: t("wa-note"), wall: t("wa-wall") },
        // The screens' existing palette names, re-pointed at Dose's ramps.
        slate: ramp("slate", STEPS),
        emerald: ramp("emerald", STEPS),
        red: ramp("red", STEPS),
        amber: ramp("amber", STEPS),
        sky: ramp("sky", STEPS),
        violet: ramp("violet", STEPS),
      },
      borderRadius: {
        lg: "var(--radius)",
        md: "var(--radius-input)",
        sm: "calc(var(--radius-input) - 4px)",
        xl: "calc(var(--radius) + 4px)",
      },
      boxShadow: {
        card: "var(--shadow-card)",
        lift: "var(--shadow-lift)",
      },
    },
  },
  plugins: [animate],
} satisfies Config;
