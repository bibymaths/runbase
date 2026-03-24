/**
 * Utility helper — class name merge.
 *
 * Mirrors the ``cn`` helper used in apps/web/lib/utils.ts.
 * Kept minimal (no clsx/tailwind-merge dependency) so this package
 * stays zero-dependency at design-token level.
 *
 * If you extract this package into a proper workspace package, replace
 * this implementation with clsx + tailwind-merge for full Tailwind support.
 */
export function cn(...classes: (string | false | null | undefined)[]): string {
  return classes.filter(Boolean).join(" ");
}
