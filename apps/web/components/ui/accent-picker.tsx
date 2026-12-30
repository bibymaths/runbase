// apps/web/components/ui/accent-picker.tsx
"use client";

import { Check } from "lucide-react";
import { usePreferences, useUpdatePreferences } from "@/hooks/use-preferences";
import { toast } from "sonner";
import type { UserPreference } from "@/types";
import { defaultAccent } from "@/lib/project";

export const ACCENTS = [
  { name: "turquoise", label: "Turquoise", hex: "#14b8a6", rgb: "20 184 166"  },
  { name: "violet",    label: "Violet",    hex: "#8b5cf6", rgb: "139 92 246"  },
  { name: "rose",      label: "Rose",      hex: "#f43f5e", rgb: "244 63 94"   },
  { name: "amber",     label: "Amber",     hex: "#f59e0b", rgb: "245 158 11"  },
  { name: "sky",       label: "Sky",       hex: "#0ea5e9", rgb: "14 165 233"  },
  { name: "emerald",   label: "Emerald",   hex: "#10b981", rgb: "16 185 129"  },
];

export function AccentPicker() {
  const { data: prefs } = usePreferences();
  const updatePrefs = useUpdatePreferences();
  const current = (prefs as UserPreference | undefined)?.accent_color ?? defaultAccent;

  const handleSelect = async (name: string) => {
    try {
      await updatePrefs.mutateAsync({ accent_color: name });
      toast.success("Accent color saved");
    } catch {
      toast.error("Failed to save accent color");
    }
  };

  return (
    <div className="flex flex-wrap gap-3">
      {ACCENTS.map(({ name, label, hex }) => (
        <button
          key={name}
          type="button"
          disabled={updatePrefs.isPending}
          onClick={() => handleSelect(name)}
          className={`relative flex items-center gap-2 rounded-lg border px-3 py-2 text-sm transition-colors disabled:opacity-50 ${
            current === name
              ? "border-accent-500 bg-accent-50 dark:bg-accent-950/40"
              : "border-[hsl(var(--border))] hover:border-accent-400 bg-[hsl(var(--card))]"
          }`}
        >
          <span
            className="h-4 w-4 rounded-full shrink-0"
            style={{ backgroundColor: hex }}
          />
          <span className={current === name ? "text-accent-500 font-medium" : ""}>
            {label}
          </span>
          {current === name && (
            <Check className="h-3 w-3 text-accent-500" />
          )}
        </button>
      ))}
    </div>
  );
}
