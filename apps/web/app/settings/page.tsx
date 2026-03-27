"use client";

import { useTheme } from "next-themes";
import { useEffect, useState } from "react";
import { usePreferences, useUpdatePreferences } from "@/hooks/use-preferences";
import type { UserPreference } from "@/types";
import { toast } from "sonner";
import { Sun, Moon, Monitor, Check } from "lucide-react";

const THEME_OPTIONS = [
  { value: "light", label: "Light", icon: Sun },
  { value: "dark", label: "Dark", icon: Moon },
  { value: "system", label: "System", icon: Monitor },
] as const;

export default function SettingsPage() {
  const { theme, setTheme } = useTheme();
  const [mounted, setMounted] = useState(false);
  const { data: prefs } = usePreferences();
  const updatePrefs = useUpdatePreferences();

  const userPrefs = prefs as UserPreference | undefined;
  // Initialize to true; sync from API once loaded
  const [particlesEnabled, setParticlesEnabled] = useState(true);

  useEffect(() => setMounted(true), []);
  useEffect(() => {
    if (userPrefs?.particles_enabled !== undefined) {
      setParticlesEnabled(userPrefs.particles_enabled);
    }
  }, [userPrefs]);

  if (!mounted) return null;

  const handleParticlesToggle = async (enabled: boolean) => {
    // Capture previous value deterministically so rollback is correct even
    // with rapid toggles or concurrent preference refetches.
    const previous = userPrefs?.particles_enabled ?? particlesEnabled;
    setParticlesEnabled(enabled);
    try {
      await updatePrefs.mutateAsync({ particles_enabled: enabled });
      toast.success("Preferences saved");
    } catch (err) {
      const message =
        err instanceof Error && err.message.trim().length > 0
          ? err.message
          : "Failed to save preferences";
      toast.error(message);
      // Revert to the known previous value, not just the inverse of `enabled`
      setParticlesEnabled(previous);
    }
  };

  return (
    <div className="max-w-lg space-y-10">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Settings</h1>
        <p className="mt-1 text-sm text-[hsl(var(--muted-foreground))]">
          Customize your AlgoCell experience.
        </p>
      </div>

      {/* Theme */}
      <section className="space-y-4">
        <h2 className="text-sm font-semibold uppercase tracking-wider text-[hsl(var(--muted-foreground))]">
          Theme
        </h2>
        <div className="flex gap-3">
          {THEME_OPTIONS.map(({ value, label, icon: Icon }) => (
            <button
              key={value}
              type="button"
              onClick={() => setTheme(value)}
              className={`relative flex flex-1 flex-col items-center gap-2 rounded-lg border px-4 py-4 transition-colors ${
                theme === value
                  ? "border-accent-500 bg-accent-50 dark:bg-accent-950/40"
                  : "border-[hsl(var(--border))] hover:border-accent-400 bg-[hsl(var(--card))]"
              }`}
            >
              <Icon
                className={`h-5 w-5 ${theme === value ? "text-accent-500" : "text-[hsl(var(--muted-foreground))]"}`}
              />
              <span
                className={`text-xs font-medium ${theme === value ? "text-accent-500" : ""}`}
              >
                {label}
              </span>
              {theme === value && (
                <Check className="absolute right-2 top-2 h-3 w-3 text-accent-500" />
              )}
            </button>
          ))}
        </div>
      </section>

      {/* Particles */}
      <section className="space-y-4">
        <h2 className="text-sm font-semibold uppercase tracking-wider text-[hsl(var(--muted-foreground))]">
          Background
        </h2>
        <div className="rounded-lg border border-[hsl(var(--border))] bg-[hsl(var(--card))] p-4 flex items-center justify-between">
          <div>
            <p className="text-sm font-medium">Particles animation</p>
            <p className="text-xs text-[hsl(var(--muted-foreground))] mt-0.5">
              Ambient background particle effect
            </p>
          </div>
          <button
            type="button"
            role="switch"
            aria-checked={particlesEnabled}
            disabled={updatePrefs.isPending}
            onClick={() => handleParticlesToggle(!particlesEnabled)}
            className={`relative h-6 w-11 rounded-full transition-colors disabled:opacity-50 disabled:cursor-not-allowed ${
              particlesEnabled ? "bg-accent-500" : "bg-[hsl(var(--muted))]"
            }`}
          >
            <span
              className={`absolute top-0.5 left-0.5 h-5 w-5 rounded-full bg-white shadow transition-transform ${
                particlesEnabled ? "translate-x-5" : "translate-x-0"
              }`}
            />
          </button>
        </div>
      </section>

      {/* Accent */}
      <section className="space-y-4">
        <h2 className="text-sm font-semibold uppercase tracking-wider text-[hsl(var(--muted-foreground))]">
          Accent Color
        </h2>
        <div className="rounded-lg border border-[hsl(var(--border))] bg-[hsl(var(--card))] p-4 flex items-center gap-4">
          <div className="h-8 w-8 rounded-full bg-accent-500 ring-2 ring-accent-500/30" />
          <div>
            <p className="text-sm font-medium">Turquoise</p>
            <p className="text-xs text-[hsl(var(--muted-foreground))]">
              #14b8a6
            </p>
          </div>
          <Check className="ml-auto h-4 w-4 text-accent-500" />
        </div>
      </section>

      {/* Platform info */}
      <section className="space-y-2 text-xs text-[hsl(var(--muted-foreground))]">
        <p>
          <span className="font-medium text-[hsl(var(--foreground))]">AlgoCell</span>{" "}
          — Computation Job Platform
        </p>
        <p>Next.js 15 · React 19 · TanStack Query</p>
      </section>
    </div>
  );
}
