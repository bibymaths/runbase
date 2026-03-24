import type { Metadata } from "next";
import { Inter } from "next/font/google";
import Link from "next/link";
import "./globals.css";
import { Providers } from "./providers";

const inter = Inter({ subsets: ["latin"] });

export const metadata: Metadata = {
  title: "BioPlat — Bioinformatics Platform",
  description: "Modular scientific data platform for PTM, RNA-seq, and sequence alignment.",
};

const NAV_LINKS = [
  { href: "/studies", label: "Studies" },
  { href: "/proteins", label: "Proteins" },
  { href: "/jobs", label: "Jobs" },
  { href: "/explore", label: "Explore" },
];

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={inter.className}>
      <body className="min-h-screen bg-white text-gray-900">
        <Providers>
          <header className="sticky top-0 z-10 border-b border-gray-100 bg-white/95 backdrop-blur-sm">
            <div className="mx-auto max-w-7xl px-8 h-14 flex items-center gap-10">
              <Link
                href="/"
                className="text-sm font-semibold tracking-tight text-gray-900 shrink-0"
              >
                BioPlat
              </Link>
              <nav className="flex items-center gap-1">
                {NAV_LINKS.map(({ href, label }) => (
                  <Link
                    key={href}
                    href={href}
                    className="px-3 py-1.5 rounded-md text-sm text-gray-500 hover:text-gray-900 hover:bg-gray-50 transition-colors"
                  >
                    {label}
                  </Link>
                ))}
              </nav>
            </div>
          </header>
          <main className="mx-auto max-w-7xl px-8 py-12">{children}</main>
        </Providers>
      </body>
    </html>
  );
}
