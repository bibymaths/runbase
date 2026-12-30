const fs = require('fs');
const path = require('path');

/**
 * The deployment's settings live in infra/.env (see infra/.env.example),
 * shared with the API.  Load the keys the web app uses, without overriding
 * values already set in the environment.
 */
const KEYS = ['NEXT_PUBLIC_API_URL', 'PROJECT_NAME', 'ACCENT_COLOR'];

function loadInfraEnv(file = path.join(__dirname, '..', '..', 'infra', '.env')) {
  if (!fs.existsSync(file)) return;
  for (const line of fs.readFileSync(file, 'utf8').split(/\r?\n/)) {
    const match = line.match(/^\s*([A-Z_][A-Z0-9_]*)\s*=\s*(.*?)\s*$/);
    if (!match) continue;
    const [, key, raw] = match;
    if (!KEYS.includes(key) || key in process.env) continue;
    process.env[key] = raw.replace(/^(['"])(.*)\1$/, '$2');
  }
}

loadInfraEnv();

/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  // The shared UI package (packages/ui) is compiled from source.
  transpilePackages: ['@runbase/ui'],
  env: {
    // Public to the browser, fixed at build time.
    NEXT_PUBLIC_API_URL: process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000',
    NEXT_PUBLIC_PROJECT_NAME: process.env.PROJECT_NAME || 'Runbase',
    NEXT_PUBLIC_ACCENT_COLOR: process.env.ACCENT_COLOR || 'turquoise',
  },
};

module.exports = nextConfig;
