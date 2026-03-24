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
          ? "bg-accent-50 text-accent-700 font-medium"
          : "text-gray-600 hover:bg-gray-100"
      }`}
    >
      {children}
    </button>
  );
}
