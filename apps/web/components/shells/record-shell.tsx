"use client";

import { useState } from "react";
import type { ReactNode } from "react";

interface Fact {
  label: string;
  value: string;
}

interface Tab {
  label: string;
  content: ReactNode;
}

interface RecordShellProps {
  title: string;
  subtitle?: string;
  facts: Fact[];
  tabs: Tab[];
}

export function RecordShell({ title, subtitle, facts, tabs }: RecordShellProps) {
  const [activeTab, setActiveTab] = useState(0);

  return (
    <div>
      {/* Header */}
      <div className="border-b border-gray-200 pb-6">
        <h1 className="text-2xl font-semibold tracking-tight text-gray-900">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-gray-500">{subtitle}</p>}

        <dl className="mt-6 grid grid-cols-2 gap-x-8 gap-y-3 sm:grid-cols-3">
          {facts.map(({ label, value }) => (
            <div key={label}>
              <dt className="text-xs font-medium uppercase tracking-wide text-gray-400">{label}</dt>
              <dd className="mt-0.5 text-sm text-gray-900">{value}</dd>
            </div>
          ))}
        </dl>
      </div>

      {/* Tabs */}
      <div className="mt-6">
        <div className="flex gap-4 border-b border-gray-200">
          {tabs.map((tab, i) => (
            <button
              key={tab.label}
              onClick={() => setActiveTab(i)}
              className={`pb-3 text-sm font-medium transition-colors ${
                activeTab === i
                  ? "border-b-2 border-accent-600 text-accent-600"
                  : "text-gray-500 hover:text-gray-900"
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>
        <div className="mt-6">{tabs[activeTab]?.content}</div>
      </div>
    </div>
  );
}
