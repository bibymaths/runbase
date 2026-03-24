import Link from "next/link";

const MODULES = [
  { href: "/studies", label: "Studies", desc: "Browse PTM and RNA-seq studies" },
  { href: "/proteins", label: "Proteins", desc: "Explore proteins and PTM sites" },
  { href: "/jobs", label: "Alignment Jobs", desc: "Submit and track sequence alignment" },
  { href: "/explore", label: "Explore", desc: "Cross-entity search and filtering" },
];

export default function HomePage() {
  return (
    <div className="max-w-xl">
      <p className="text-xs font-medium uppercase tracking-widest text-gray-400">
        Bioinformatics Platform
      </p>
      <h1 className="mt-3 text-4xl font-semibold tracking-tight text-gray-900 leading-tight">
        Scientific data, structured for discovery.
      </h1>
      <p className="mt-5 text-base text-gray-500 leading-relaxed">
        A modular platform for PTM time-series studies, RNA-seq analysis,
        and sequence alignment. Designed to be extended.
      </p>

      <div className="mt-12 space-y-px">
        {MODULES.map(({ href, label, desc }) => (
          <Link
            key={href}
            href={href}
            className="group flex items-center justify-between py-4 border-b border-gray-100 hover:border-gray-300 transition-colors"
          >
            <div>
              <span className="text-sm font-medium text-gray-900 group-hover:text-accent-600 transition-colors">
                {label}
              </span>
              <span className="ml-3 text-sm text-gray-400">{desc}</span>
            </div>
            <span className="text-gray-300 group-hover:text-accent-600 transition-colors text-sm">→</span>
          </Link>
        ))}
      </div>
    </div>
  );
}
