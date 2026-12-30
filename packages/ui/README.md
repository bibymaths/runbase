# @runbase/ui

Shared UI components for the Runbase web app: an npm workspace package
(`packages/ui`, listed in the root `package.json`) that `apps/web` depends on
and imports:

```tsx
import { Button, Card, CardContent } from "@runbase/ui";
```

Next.js compiles it from source (`transpilePackages` in
`apps/web/next.config.js`), and Tailwind scans it for class names
(`apps/web/tailwind.config.js`), so there is no build step. Run `npm ci` once
at the repository root; there is one `package-lock.json`, at the root.

Contents: `Button`, `Card` (with `CardHeader`, `CardTitle`,
`CardDescription`, `CardContent`, `CardFooter`), `cn` and the design tokens in
`theme.ts`. Add a component here when more than one page or app needs it.
