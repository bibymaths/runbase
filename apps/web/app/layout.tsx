import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";
import { Providers } from "./providers";
import { ThemeToggle } from "@/components/ui/theme-toggle";
import { LogoutButton } from "@/components/ui/logout-button";
import { ParticlesConditional } from "@/components/ui/particles-conditional";
import { projectName } from "@/lib/project";
import { LogoMark } from "@/components/brand/logo";

export const metadata: Metadata = {
  title: `${projectName} — Computation Platform`,
  description: "Submit, monitor, and retrieve computation job results.",
};

const NAV_LINKS = [
  { href: "/dashboard", label: "Dashboard" },
  { href: "/jobs", label: "Jobs" },
  { href: "/sweeps", label: "Sweeps" },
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
            <div className="mx-auto max-w-7xl px-4 sm:px-8 h-14 flex items-center gap-4 sm:gap-10">
              <Link
                href="/"
                className="inline-flex shrink-0 items-center gap-2 text-sm font-bold tracking-tight"
              >
                <LogoMark className="h-5 w-5" />
                {projectName}
              </Link>
              <nav className="flex min-w-0 flex-1 items-center gap-1 overflow-x-auto">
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
          <main className="relative z-10 mx-auto max-w-7xl px-4 py-10 sm:px-8 sm:py-12">{children}</main>
        </Providers>
      </body>
    </html>
  );
}
