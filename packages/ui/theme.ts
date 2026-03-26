/**
 * Design tokens — single source of truth for the AlgoCell visual system.
 *
 * In the `apps/web` project, only a subset of these values (currently
 * `fontFamily` and `colors.accent`) are mirrored into tailwind.config.js.
 * Additional tokens such as `colors.surface`, `borderRadius`, `boxShadow`,
 * and `transitionDuration` are defined here for consumers that explicitly
 * extend their own Tailwind theme.
 *
 * When this package is consumed from another app, you can import this object
 * and spread it into your Tailwind config's `theme.extend` section:
 *
 *   // tailwind.config.js
 *   const { theme } = require("./packages/ui/theme");
 *   module.exports = { theme: { extend: theme } };
 */

export const theme = {
  fontFamily: {
    /**
     * Consumers must ensure these fonts are loaded in their application.
     * In Next.js, use next/font/google (see apps/web/app/layout.tsx for the
     * Inter example).  For plain HTML, add a <link> to Google Fonts or bundle
     * the font files locally.
     */
    sans: ["Inter", "system-ui", "sans-serif"],
    mono: ["JetBrains Mono", "Menlo", "monospace"],
  },

  colors: {
    /** Primary accent — blue-600 in the Tailwind default palette. */
    accent: {
      DEFAULT: "#2563eb",
      50: "#eff6ff",
      100: "#dbeafe",
      500: "#3b82f6",
      600: "#2563eb",
      700: "#1d4ed8",
    },
    /** Neutral surface scale used across backgrounds and borders. */
    surface: {
      0: "#ffffff",
      50: "#f9fafb",
      100: "#f3f4f6",
      200: "#e5e7eb",
    },
  },

  borderRadius: {
    sm: "0.25rem",   // 4 px
    md: "0.375rem",  // 6 px
    lg: "0.5rem",    // 8 px
    xl: "0.75rem",   // 12 px
  },

  /** Box shadows used for card and dropdown surfaces. */
  boxShadow: {
    card: "0 1px 3px 0 rgb(0 0 0 / 0.07), 0 1px 2px -1px rgb(0 0 0 / 0.07)",
    dropdown: "0 4px 6px -1px rgb(0 0 0 / 0.08), 0 2px 4px -2px rgb(0 0 0 / 0.08)",
  },

  /** Transitions for interactive elements. */
  transitionDuration: {
    fast: "100ms",
    base: "150ms",
    slow: "250ms",
  },
} as const;

export type Theme = typeof theme;
