// apps/web/components/ui/accent-provider.tsx
"use client";

import { useEffect } from "react";
import { usePreferences } from "@/hooks/use-preferences";
import type { UserPreference } from "@/types";
import { defaultAccent } from "@/lib/project";

const ACCENT_MAP: Record<string, string> = {
  turquoise: "20 184 166",
  violet:    "139 92 246",
  rose:      "244 63 94",
  amber:     "245 158 11",
  sky:       "14 165 233",
  emerald:   "16 185 129",
};

export function AccentProvider({ children }: { children: React.ReactNode }) {
  const { data: prefs } = usePreferences();
  const accentColor = (prefs as UserPreference | undefined)?.accent_color ?? defaultAccent;

  useEffect(() => {
    const rgb = ACCENT_MAP[accentColor] ?? ACCENT_MAP.turquoise;
    document.documentElement.style.setProperty("--accent-rgb", rgb);
  }, [accentColor]);

  return <>{children}</>;
}
