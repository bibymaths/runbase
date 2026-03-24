import Link from "next/link";

export default function HomePage() {
  return (
    <div className="max-w-2xl">
      <h1 className="text-3xl font-semibold tracking-tight text-gray-900">
        Bioinformatics Platform
      </h1>
      <p className="mt-4 text-base text-gray-500 leading-relaxed">
        A modular scientific data platform for PTM time-series studies, RNA-seq analysis,
        and sequence alignment jobs.
      </p>

      <div className="mt-10 grid grid-cols-1 gap-4 sm:grid-cols-2">
        {[
          { href: "/studies", label: "Studies", desc: "Browse PTM and RNA-seq studies" },
          { href: "/proteins", label: "Proteins", desc: "Explore proteins and PTM sites" },
          { href: "/jobs", label: "Alignment Jobs", desc: "Submit and track sequence alignment" },
          { href: "/explore", label: "Explore", desc: "Cross-entity search and filtering" },
        ].map(({ href, label, desc }) => (
          <Link
            key={href}
            href={href}
            className="group block rounded-lg border border-gray-200 bg-white p-6 shadow-sm hover:border-accent-600 hover:shadow-md transition-all"
          >
            <div className="text-sm font-medium text-gray-900 group-hover:text-accent-600 transition-colors">
              {label}
            </div>
            <div className="mt-1 text-sm text-gray-500">{desc}</div>
          </Link>
        ))}
      </div>
    </div>
  );
}
