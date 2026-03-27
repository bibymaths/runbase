"use client";

import { usePreferences } from "@/hooks/use-preferences";
import { ParticlesBg } from "./particles-bg";
import type { UserPreference } from "@/types";

/**
 * Renders ParticlesBg only when the user's `particles_enabled` preference is
 * true (or not yet loaded — defaults to visible until the preference is known).
 */
export function ParticlesConditional() {
  const { data: prefs } = usePreferences();
  // Show particles by default; hide only when the preference is explicitly false.
  const enabled = (prefs as UserPreference | undefined)?.particles_enabled !== false;
  return enabled ? <ParticlesBg /> : null;
}
