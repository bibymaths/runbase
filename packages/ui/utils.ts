/**
 * Utility helper — class name merge.
 *
 * Lightweight alternative to the ``cn`` helper used in apps/web/lib/utils.ts.
 * Matches its call signature but only concatenates truthy class name strings,
 * keeping this package zero-dependency at the design-token utility level.
 *
 * If you extract this package into a proper workspace package, you can replace
 * this implementation with clsx + tailwind-merge for full Tailwind class
 * conflict resolution and advanced merging behaviour.
 */
export function cn(...classes: (string | false | null | undefined)[]): string {
  return classes.filter(Boolean).join(" ");
}
