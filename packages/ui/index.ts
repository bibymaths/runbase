/**
 * @algocell/ui — shared component library
 *
 * Re-exports every public component and utility so consumers can import
 * from a single entry point.
 *
 * When this package is published or wired into a workspace, it can be consumed as:
 *
 *   import { Button, Card, CardHeader, theme } from "@algocell/ui";
 *
 * Until then, import directly from the file path relative to your project.
 */

export { Button } from "./components/button";
export type { ButtonProps, ButtonVariant, ButtonSize } from "./components/button";

export {
  Card,
  CardHeader,
  CardTitle,
  CardDescription,
  CardContent,
  CardFooter,
} from "./components/card";

export { cn } from "./utils";
export { theme } from "./theme";
