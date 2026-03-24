"use client";

/**
 * NotificationContext — global notification / toast provider.
 *
 * Wrap your root layout with <NotificationProvider> and consume
 * notifications anywhere in the tree via the useNotifications() hook.
 *
 * Usage:
 *   const { notify, dismiss } = useNotifications();
 *   notify({ message: "Saved!", level: "success" });
 */

import {
  createContext,
  useCallback,
  useContext,
  useReducer,
  type ReactNode,
} from "react";

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

export type NotificationLevel = "info" | "success" | "warning" | "error";

export interface Notification {
  id: string;
  message: string;
  level: NotificationLevel;
}

interface NotificationState {
  notifications: Notification[];
}

type NotificationAction =
  | { type: "ADD"; payload: Notification }
  | { type: "DISMISS"; id: string }
  | { type: "CLEAR" };

interface NotificationContextValue {
  notifications: Notification[];
  notify: (opts: { message: string; level?: NotificationLevel }) => string;
  dismiss: (id: string) => void;
  clear: () => void;
}

// ---------------------------------------------------------------------------
// Reducer
// ---------------------------------------------------------------------------

function reducer(state: NotificationState, action: NotificationAction): NotificationState {
  switch (action.type) {
    case "ADD":
      return { notifications: [...state.notifications, action.payload] };
    case "DISMISS":
      return { notifications: state.notifications.filter((n) => n.id !== action.id) };
    case "CLEAR":
      return { notifications: [] };
    default:
      return state;
  }
}

// ---------------------------------------------------------------------------
// Context
// ---------------------------------------------------------------------------

const NotificationContext = createContext<NotificationContextValue | null>(null);

function nextId(): string {
  // Use the Web Crypto API when available (browser + Node ≥ 19) so that IDs
  // are stable across hot-module reloads and guaranteed to be collision-free.
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  // Fallback for environments without crypto.randomUUID (e.g., older Node).
  return `notif-${Date.now()}-${Math.random().toString(36).slice(2)}`;
}

export function NotificationProvider({ children }: { children: ReactNode }) {
  const [state, dispatch] = useReducer(reducer, { notifications: [] });

  const notify = useCallback(
    ({ message, level = "info" }: { message: string; level?: NotificationLevel }): string => {
      const id = nextId();
      dispatch({ type: "ADD", payload: { id, message, level } });
      return id;
    },
    []
  );

  const dismiss = useCallback((id: string) => {
    dispatch({ type: "DISMISS", id });
  }, []);

  const clear = useCallback(() => {
    dispatch({ type: "CLEAR" });
  }, []);

  return (
    <NotificationContext.Provider value={{ notifications: state.notifications, notify, dismiss, clear }}>
      {children}
    </NotificationContext.Provider>
  );
}

// ---------------------------------------------------------------------------
// Hook
// ---------------------------------------------------------------------------

export function useNotifications(): NotificationContextValue {
  const ctx = useContext(NotificationContext);
  if (!ctx) {
    throw new Error("useNotifications must be used within a <NotificationProvider>.");
  }
  return ctx;
}
