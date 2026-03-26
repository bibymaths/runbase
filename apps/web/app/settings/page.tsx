"use client";

import { useTheme } from "next-themes";
import { useEffect, useState } from "react";

export default function SettingsPage() {
  const { theme, setTheme } = useTheme();
  const [mounted, setMounted] = useState(false);
  useEffect(() => setMounted(true), []);

  if (!mounted) return null;

  return (
    <div className="max-w-lg space-y-8">
      <h1 className="text-2xl font-bold tracking-tight">Settings</h1>

      <section className="space-y-3">
        <h2 className="text-sm font-semibold">Theme</h2>
        <div className="flex gap-2">
          {(["light", "dark", "system"] as const).map((t) => (
            <button
              key={t}
              onClick={() => setTheme(t)}
              className={`rounded-md px-4 py-2 text-sm font-medium border transition-colors ${
                theme === t
                  ? "border-accent-500 bg-accent-50 dark:bg-accent-950 text-accent-700 dark:text-accent-300"
                  : "border-[hsl(var(--border))] hover:border-accent-400"
              }`}
            >
              {t.charAt(0).toUpperCase() + t.slice(1)}
            </button>
          ))}
        </div>
      </section>

      <section className="space-y-3">
        <h2 className="text-sm font-semibold">Accent Color</h2>
        <div className="flex items-center gap-3">
          <div className="h-8 w-8 rounded-full bg-accent-500" />
          <span className="text-sm text-[hsl(var(--muted-foreground))]">Turquoise (#14b8a6)</span>
        </div>
      </section>

      <section className="space-y-3">
        <h2 className="text-sm font-semibold">Platform</h2>
        <p className="text-sm text-[hsl(var(--muted-foreground))]">AlgoCell — Computation Job Platform</p>
      </section>
    </div>
  );
}
