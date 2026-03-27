# Theming

AlgoCell supports user-configurable theming through a combination of `next-themes`, Tailwind CSS, and server-persisted preferences.

---

## Theme modes

Three modes are available, stored in the `user_preferences.theme` column:

| Mode | Behavior |
|---|---|
| `light` | Force light color scheme |
| `dark` | Force dark color scheme |
| `system` | Follow the operating system preference (default) |

The `ThemeToggle` component in the navigation bar switches between modes. The selection is persisted to the API via `PUT /preferences` and loaded on page mount via `GET /preferences`.

---

## Implementation

### next-themes

The `ThemeProvider` from `next-themes` wraps the application in `app/providers.tsx`. It handles:

- CSS class toggling on `<html>` (`class="dark"` or `class="light"`)
- System preference detection via `prefers-color-scheme` media query
- Flash-free hydration with the `attribute="class"` strategy

### Tailwind dark mode

Tailwind CSS is configured with `darkMode: "class"`, so dark styles are applied via the `dark:` variant:

```tsx
<div className="bg-white dark:bg-gray-900 text-gray-900 dark:text-gray-100">
  ...
</div>
```

---

## Accent color

Each user can choose an accent color, stored in `user_preferences.accent_color` (default: `turquoise`). The accent color is applied to interactive elements such as buttons, links, and status indicators.

---

## Particles background

The canvas-based particle animation (`components/ui/particles-bg.tsx`) renders a subtle animated background. It can be toggled per user via `user_preferences.particles_enabled`.

The `ParticlesConditional` wrapper checks the preference before rendering:

```tsx
// Only renders if user has particles_enabled = true
<ParticlesConditional />
```

The particle system runs on `requestAnimationFrame` and is rendered globally in the root layout.

---

## Preferences API

### Get preferences

```
GET /preferences
```

```json
{
  "theme": "dark",
  "accent_color": "turquoise",
  "particles_enabled": true
}
```

### Update preferences

```
PUT /preferences
```

```json
{
  "theme": "light",
  "accent_color": "blue",
  "particles_enabled": false
}
```

### Reset to defaults

```
DELETE /preferences
```

Resets to: `theme=system`, `accent_color=turquoise`, `particles_enabled=true`.

---

## Database schema

```sql
CREATE TABLE user_preferences (
    id                UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id           UUID NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
    theme             VARCHAR(10) NOT NULL DEFAULT 'system'
                          CHECK (theme IN ('light', 'dark', 'system')),
    accent_color      VARCHAR(20) NOT NULL DEFAULT 'turquoise',
    particles_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);
```
