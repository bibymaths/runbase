/**
 * @bioplat/ui — shared component library
 *
 * Re-exports every public component and utility so consumers can import
 * from a single entry point:
 *
 *   import { Button, Card, CardHeader, theme } from "@bioplat/ui";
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
