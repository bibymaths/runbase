"use client";

import { useState } from "react";
import Link from "next/link";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { apiFetch } from "@/lib/api";
import type { SearchResponse } from "@/types";

interface BrowseShellProps {
  title: string;
  description: string;
  entityType?: string;
}

const ENTITY_TYPES = ["study", "protein", "job"];

const ENTITY_TYPE_LABELS: Record<string, string> = {
  study: "Studies",
  protein: "Proteins",
  job: "Jobs",
};

function entityDetailPath(entityType: string, id: string): string {
  if (entityType === "protein") return `/proteins/${id}`;
  if (entityType === "job") return `/jobs/${id}`;
  if (entityType === "study") return `/studies/${id}`;
  return `/studies`;
}

export function BrowseShell({ title, description }: BrowseShellProps) {
  const [query, setQuery] = useState("");
  const [activeType, setActiveType] = useState<string | undefined>();
  const [results, setResults] = useState<SearchResponse | null>(null);
  const [loading, setLoading] = useState(false);

  async function handleSearch(type?: string) {
    setLoading(true);
    try {
      const data = await apiFetch<SearchResponse>("/search", {
        method: "POST",
        body: JSON.stringify({ query, entity_type: type }),
      });
      setResults(data);
    } finally {
      setLoading(false);
    }
  }

  function selectType(type: string | undefined) {
    setActiveType(type);
    if (query) handleSearch(type);
  }

  return (
    <div className="flex gap-10">
      {/* Filter sidebar */}
      <aside className="w-44 shrink-0 space-y-6 pt-1">
        <div>
          <h3 className="text-xs font-semibold uppercase tracking-wide text-gray-400 mb-2">
            Entity
          </h3>
          <div className="space-y-0.5">
            <button
              type="button"
              onClick={() => selectType(undefined)}
              className={`block w-full text-left rounded px-2 py-1.5 text-sm transition-colors ${
                !activeType
                  ? "bg-accent-50 text-accent-700 font-medium"
                  : "text-gray-600 hover:bg-gray-100"
              }`}
            >
              All
            </button>
            {ENTITY_TYPES.map((type) => (
              <button
                key={type}
                type="button"
                onClick={() => selectType(type)}
                className={`block w-full text-left rounded px-2 py-1.5 text-sm transition-colors ${
                  activeType === type
                    ? "bg-accent-50 text-accent-700 font-medium"
                    : "text-gray-600 hover:bg-gray-100"
                }`}
              >
                {ENTITY_TYPE_LABELS[type] ?? type}
              </button>
            ))}
          </div>
        </div>
      </aside>

      {/* Main area */}
      <div className="flex-1 min-w-0">
        <h1 className="text-2xl font-semibold tracking-tight text-gray-900">{title}</h1>
        <p className="mt-2 text-sm text-gray-500">{description}</p>

        <div className="mt-6 flex gap-2">
          <Input
            placeholder="Search by name, gene, type…"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && handleSearch(activeType)}
          />
          <Button onClick={() => handleSearch(activeType)} disabled={loading}>
            {loading ? "…" : "Search"}
          </Button>
        </div>

        {results && (
          <div className="mt-6">
            {results.items.length === 0 ? (
              <p className="text-sm text-gray-400">No results found.</p>
            ) : (
              <div className="space-y-2">
                {results.items.map((item) => {
                  const href = item.url ?? entityDetailPath(item.entity_type, item.id);
                  return (
                    <div
                      key={item.id}
                      className="rounded-lg border border-gray-200 bg-white px-4 py-3 shadow-sm"
                    >
                      <div className="flex items-center justify-between gap-4">
                        <div className="min-w-0">
                          {href ? (
                            <Link
                              href={href}
                              className="text-sm font-medium text-gray-900 hover:text-accent-600 transition-colors"
                            >
                              {item.title}
                            </Link>
                          ) : (
                            <span className="text-sm font-medium text-gray-900">{item.title}</span>
                          )}
                          {item.subtitle && (
                            <p className="mt-0.5 text-xs text-gray-500 truncate">{item.subtitle}</p>
                          )}
                        </div>
                        <span className="shrink-0 rounded-full bg-gray-100 px-2 py-0.5 text-xs text-gray-500 capitalize">
                          {item.entity_type}
                        </span>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
            <p className="mt-3 text-xs text-gray-400">
              {results.total} result{results.total !== 1 ? "s" : ""}
            </p>
          </div>
        )}
      </div>
    </div>
  );
}
