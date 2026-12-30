"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { ShieldAlert } from "lucide-react";
import { api } from "@/lib/api";
import { Skeleton } from "@/components/ui/skeleton";
import type { Me } from "@/types";

const TABS = [
  { href: "/admin", label: "Overview" },
  { href: "/admin/tools", label: "Tools" },
  { href: "/admin/users", label: "Users" },
  { href: "/admin/audit", label: "Audit log" },
];

/** The caller, from GET /auth/me. */
export function useMe() {
  return useQuery({ queryKey: ["me"], queryFn: () => api.getMe() as Promise<Me>, retry: false });
}

/** The admin pages' frame: a title, the tabs, and the page for admins only. */
export function AdminShell({ title, children }: { title: string; children: React.ReactNode }) {
  const pathname = usePathname();
  const { data: me, isLoading } = useMe();

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">{title}</h1>
        <nav className="mt-4 flex gap-1 border-b border-[hsl(var(--border))]" aria-label="Admin">
          {TABS.map(({ href, label }) => (
            <Link
              key={href}
              href={href}
              aria-current={pathname === href ? "page" : undefined}
              className={`-mb-px border-b-2 px-3 py-2 text-sm transition-colors ${
                pathname === href
                  ? "border-accent-500 text-accent-500"
                  : "border-transparent text-[hsl(var(--muted-foreground))] hover:text-accent-500"
              }`}
            >
              {label}
            </Link>
          ))}
        </nav>
      </div>
      {isLoading ? (
        <Skeleton className="h-40 w-full" />
      ) : me?.role !== "admin" ? (
        <div className="flex items-start gap-3 rounded-lg border border-[hsl(var(--border))] p-6">
          <ShieldAlert className="h-5 w-5 text-accent-500 shrink-0" />
          <div>
            <p className="font-medium">Admins only</p>
            <p className="mt-1 text-sm text-[hsl(var(--muted-foreground))]">
              {me
                ? `You are logged in as ${me.email}, with the ${me.role} role.`
                : "Log in as an admin to see this page."}
            </p>
          </div>
        </div>
      ) : (
        children
      )}
    </div>
  );
}

export const inputClass =
  "w-full rounded-md border border-[hsl(var(--border))] bg-[hsl(var(--background))] px-3 py-2 text-sm focus:outline-none focus:ring-1 focus:ring-accent-500";
