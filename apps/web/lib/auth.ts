/** The login token, kept in the browser's local storage. */
const KEY = "auth_token";

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(KEY);
}

export function setToken(token: string): void {
  window.localStorage.setItem(KEY, token);
}

export function clearToken(): void {
  if (typeof window !== "undefined") window.localStorage.removeItem(KEY);
}

/** Forget the token and go to the login page (after a 401). */
export function redirectToLogin(): void {
  clearToken();
  if (typeof window !== "undefined" && window.location.pathname !== "/login") {
    // Outside React (from the API client), so no router: a full load.
    // eslint-disable-next-line @next/next/no-location-assign-relative-destination
    window.location.assign("/login");
  }
}
