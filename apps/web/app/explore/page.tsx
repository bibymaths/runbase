"use client";

import { BrowseShell } from "@/components/shells/browse-shell";

export default function ExplorePage() {
  return (
    <BrowseShell
      title="Explore"
      description="Search across studies, proteins, and alignment jobs."
      entityType={undefined}
    />
  );
}
