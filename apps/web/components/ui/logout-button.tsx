"use client";

import { LogIn, LogOut } from "lucide-react";
import Link from "next/link";
import { useSyncExternalStore } from "react";
import { api } from "@/lib/api";
import { clearToken, getToken } from "@/lib/auth";

// The token lives in local storage: read it on the client, and as "logged
// out" while rendering on the server.
function subscribe(onChange: () => void): () => void {
  window.addEventListener("storage", onChange);
  return () => window.removeEventListener("storage", onChange);
}

/** Log out (forget the token), or a link to the login page when logged out. */
export function LogoutButton() {
  const loggedIn = useSyncExternalStore(subscribe, () => getToken() !== null, () => false);

  const className =
    "inline-flex h-8 w-8 items-center justify-center rounded-md text-[hsl(var(--muted-foreground))] hover:text-accent-500 hover:bg-accent-50 dark:hover:bg-accent-950 transition-colors";

  if (!loggedIn) {
    return (
      <Link href="/login" aria-label="Log in" className={className}>
        <LogIn className="h-4 w-4" />
      </Link>
    );
  }
  return (
    <button
      type="button"
      aria-label="Log out"
      className={className}
      onClick={async () => {
        await api.logout().catch(() => undefined);
        clearToken();
        // A full load, so every part of the page sees the logout.
        // eslint-disable-next-line @next/next/no-location-assign-relative-destination
        window.location.assign("/login");
      }}
    >
      <LogOut className="h-4 w-4" />
    </button>
  );
}
