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
      <div className="pb-8 border-b border-gray-100">
        <h1 className="text-2xl font-semibold tracking-tight text-gray-900">{title}</h1>
        {subtitle && <p className="mt-1.5 text-sm text-gray-400">{subtitle}</p>}

        {facts.length > 0 && (
          <dl className="mt-8 flex flex-wrap gap-x-10 gap-y-5">
            {facts.map(({ label, value }) => (
              <div key={label} className="min-w-[7rem]">
                <dt className="text-xs font-medium text-gray-400 uppercase tracking-wide">{label}</dt>
                <dd className="mt-1 text-sm text-gray-900">{value}</dd>
              </div>
            ))}
          </dl>
        )}
      </div>

      {/* Tabs */}
      {tabs.length > 0 && (
        <div className="mt-8">
          <div className="flex gap-6 border-b border-gray-100">
            {tabs.map((tab, i) => (
              <button
                key={tab.label}
                onClick={() => setActiveTab(i)}
                className={`pb-3 text-sm transition-colors ${
                  activeTab === i
                    ? "border-b-2 border-gray-900 text-gray-900 font-medium"
                    : "text-gray-400 hover:text-gray-700"
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>
          <div className="mt-7">{tabs[activeTab]?.content}</div>
        </div>
      )}
    </div>
  );
}
