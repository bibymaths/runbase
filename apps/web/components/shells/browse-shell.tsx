"use client";

import { useState } from "react";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { apiFetch } from "@/lib/api";
import type { SearchResponse } from "@/types";

interface BrowseShellProps {
  title: string;
  description: string;
  entityType?: string;
}

export function BrowseShell({ title, description, entityType }: BrowseShellProps) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<SearchResponse | null>(null);
  const [loading, setLoading] = useState(false);

  async function handleSearch() {
    setLoading(true);
    try {
      const data = await apiFetch<SearchResponse>("/search", {
        method: "POST",
        body: JSON.stringify({ query, entity_type: entityType }),
      });
      setResults(data);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="flex gap-8">
      {/* Filter sidebar */}
      <aside className="w-52 shrink-0">
        <h2 className="text-xs font-semibold uppercase tracking-wide text-gray-500 mb-3">
          Filters
        </h2>
        <div className="space-y-2 text-sm text-gray-600">
          {["All", "Studies", "Proteins", "Jobs"].map((type) => (
            <button
              key={type}
              className="block w-full text-left rounded px-2 py-1.5 hover:bg-gray-100 transition-colors"
            >
              {type}
            </button>
          ))}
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
            onKeyDown={(e) => e.key === "Enter" && handleSearch()}
          />
          <Button onClick={handleSearch} disabled={loading}>
            {loading ? "…" : "Search"}
          </Button>
        </div>

        {results && (
          <div className="mt-6 space-y-3">
            {results.items.length === 0 ? (
              <p className="text-sm text-gray-400">No results found.</p>
            ) : (
              results.items.map((item) => (
                <div
                  key={item.id}
                  className="rounded-lg border border-gray-200 bg-white px-4 py-3 shadow-sm"
                >
                  <div className="flex items-center justify-between">
                    <span className="text-sm font-medium text-gray-900">{item.title}</span>
                    <span className="text-xs text-gray-400">{item.entity_type}</span>
                  </div>
                  {item.subtitle && (
                    <p className="mt-0.5 text-xs text-gray-500">{item.subtitle}</p>
                  )}
                </div>
              ))
            )}
          </div>
        )}
      </div>
    </div>
  );
}
