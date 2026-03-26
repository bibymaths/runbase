# AlgoCell Web

Next.js frontend for the AlgoCell computation-job platform.

## Quick start

```bash
cd apps/web
npm install

# Configure API URL
echo "NEXT_PUBLIC_API_URL=http://localhost:8000" > .env.local

# Start dev server
npm run dev
```

The app will be at <http://localhost:3000>.

## Pages

| Route | Description |
|---|---|
| `/` | Overview and navigation |
| `/jobs` | Job list |
| `/jobs/new` | New job submission |
| `/jobs/[id]` | Job detail with logs and downloads |
| `/tools` | Tool catalogue |
| `/tools/[slug]` | Tool detail |
| `/settings` | Theme and preferences |
| `/login` | Sign-in page |
| `/admin` | System health and operations |

## Stack

- Next.js 15.2.9 (App Router)
- TypeScript
- Tailwind CSS
- TanStack Query (data fetching)
- TanStack Table (tables)
