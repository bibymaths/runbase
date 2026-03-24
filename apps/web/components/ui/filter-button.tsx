import type { ReactNode } from "react";

interface FilterButtonProps {
  active: boolean;
  onClick: () => void;
  children: ReactNode;
}

export function FilterButton({ active, onClick, children }: FilterButtonProps) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`block w-full text-left rounded px-2 py-1.5 text-sm transition-colors ${
        active
          ? "text-accent-600 font-medium bg-accent-50/70"
          : "text-gray-500 hover:text-gray-900 hover:bg-gray-50"
      }`}
    >
      {children}
    </button>
  );
}
