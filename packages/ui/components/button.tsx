/**
 * Button — foundational interactive element.
 *
 * Variants:   primary | secondary | ghost
 * Sizes:      sm | md
 *
 * Usage:
 *   <Button variant="primary" size="md" onClick={handleClick}>Save</Button>
 *   <Button variant="secondary" disabled>Cancel</Button>
 *   <Button variant="ghost" size="sm" aria-label="Close">✕</Button>
 */

import { cn } from "../utils";
import type { ButtonHTMLAttributes } from "react";

export type ButtonVariant = "primary" | "secondary" | "ghost";
export type ButtonSize = "sm" | "md";

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  /** Visual style of the button. Defaults to "primary". */
  variant?: ButtonVariant;
  /** Height and padding preset. Defaults to "md". */
  size?: ButtonSize;
}

export function Button({
  variant = "primary",
  size = "md",
  className,
  type = "button",
  ...props
}: ButtonProps) {
  return (
    <button
      type={type}
      className={cn(
        // Base
        "inline-flex items-center justify-center rounded-md font-medium transition-colors",
        "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent-500",
        "disabled:pointer-events-none disabled:opacity-50",
        // Size
        size === "sm" && "h-8 px-3 text-xs",
        size === "md" && "h-9 px-4 text-sm",
        // Variant
        variant === "primary" && "bg-accent-500 text-white hover:bg-accent-600",
        variant === "secondary" &&
          "border border-[hsl(var(--border))] bg-[hsl(var(--card))] hover:bg-accent-50",
        variant === "ghost" &&
          "text-[hsl(var(--muted-foreground))] hover:text-accent-500 hover:bg-accent-50",
        className
      )}
      {...props}
    />
  );
}
