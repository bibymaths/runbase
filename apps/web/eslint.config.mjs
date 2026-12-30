// ESLint flat config (ESLint 10): Next.js's core-web-vitals and TypeScript rules.
import { defineConfig, globalIgnores } from 'eslint/config';
import nextVitals from 'eslint-config-next/core-web-vitals';
import nextTypescript from 'eslint-config-next/typescript';

export default defineConfig([
  ...nextVitals,
  ...nextTypescript,
  {
    // The React Compiler rules that came with eslint-config-next 16 flag
    // existing components that set state in an effect (the mounted-flag
    // pattern for themes and particles). They work at runtime but block the
    // compiler's optimisations; they are warnings until those components are
    // rewritten, so they stay visible without failing CI (as in studybase).
    rules: {
      'react-hooks/set-state-in-effect': 'warn',
    },
  },
  {
    // Config files run in Node as CommonJS.
    files: ['*.config.js'],
    rules: { '@typescript-eslint/no-require-imports': 'off' },
  },
  globalIgnores(['.next/**', 'out/**', 'build/**', 'next-env.d.ts']),
]);
