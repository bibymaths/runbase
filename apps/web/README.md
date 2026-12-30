# Runbase Web

Next.js frontend for the Runbase computation-job platform.

## Quick start

```bash
npm ci        # from the repository root (npm workspaces)
npm run dev   # NEXT_PUBLIC_API_URL etc. come from infra/.env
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
| `/admin/tools` | Register and edit tools |
| `/admin/users` | Users and roles (`AUTH_MODE=jwt`) |
| `/admin/audit` | The audit log |

## Stack

- Next.js 15.2.9 (App Router)
- TypeScript
- Tailwind CSS
- TanStack Query (data fetching)
- TanStack Table (tables)
