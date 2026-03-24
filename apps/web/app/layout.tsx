import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";
import { Providers } from "./providers";

export const metadata: Metadata = {
  title: "BioPlat — Bioinformatics Platform",
  description: "Modular scientific data platform for PTM, RNA-seq, and sequence alignment.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-gray-50 text-gray-900">
        <Providers>
          <nav className="border-b border-gray-200 bg-white">
            <div className="mx-auto max-w-7xl px-6 py-4 flex items-center gap-8">
              <Link href="/" className="text-sm font-semibold tracking-tight text-gray-900">
                BioPlat
              </Link>
              <div className="flex items-center gap-6 text-sm text-gray-500">
                <Link href="/studies" className="hover:text-gray-900 transition-colors">Studies</Link>
                <Link href="/proteins" className="hover:text-gray-900 transition-colors">Proteins</Link>
                <Link href="/jobs" className="hover:text-gray-900 transition-colors">Jobs</Link>
                <Link href="/explore" className="hover:text-gray-900 transition-colors">Explore</Link>
              </div>
            </div>
          </nav>
          <main className="mx-auto max-w-7xl px-6 py-10">{children}</main>
        </Providers>
      </body>
    </html>
  );
}
