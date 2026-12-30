import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";
import { Providers } from "./providers";
import { ThemeToggle } from "@/components/ui/theme-toggle";
import { LogoutButton } from "@/components/ui/logout-button";
import { ParticlesConditional } from "@/components/ui/particles-conditional";
import { projectName } from "@/lib/project";

export const metadata: Metadata = {
  title: `${projectName} — Computation Platform`,
  description: "Submit, monitor, and retrieve computation job results.",
};

const NAV_LINKS = [
  { href: "/dashboard", label: "Dashboard" },
  { href: "/jobs", label: "Jobs" },
  { href: "/tools", label: "Tools" },
  { href: "/settings", label: "Settings" },
  { href: "/admin", label: "Admin" },
];

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className="min-h-screen font-sans antialiased bg-[hsl(var(--background))] text-[hsl(var(--foreground))]">
        <Providers>
          <ParticlesConditional />
          <header className="sticky top-0 z-30 border-b border-[hsl(var(--border))] bg-[hsl(var(--background))]/95 backdrop-blur-sm">
            <div className="mx-auto max-w-7xl px-8 h-14 flex items-center gap-10">
              <Link href="/" className="text-sm font-bold tracking-tight text-accent-500 shrink-0">
                {projectName}
              </Link>
              <nav className="flex items-center gap-1 flex-1">
                {NAV_LINKS.map(({ href, label }) => (
                  <Link
                    key={href}
                    href={href}
                    className="px-3 py-1.5 rounded-md text-sm text-[hsl(var(--muted-foreground))] hover:text-accent-500 hover:bg-accent-50 dark:hover:bg-accent-950 transition-colors"
                  >
                    {label}
                  </Link>
                ))}
              </nav>
              <ThemeToggle />
              <LogoutButton />
            </div>
          </header>
          <main className="relative z-10 mx-auto max-w-7xl px-8 py-12">{children}</main>
        </Providers>
      </body>
    </html>
  );
}
