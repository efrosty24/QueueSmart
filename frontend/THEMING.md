# Theming

QueueSmart uses one set of CSS variables (design tokens) for every color, glass effect, spacing value and font size. Light, dark and system modes all come from the same tokens, so components never need to know which mode is active.

The look: **red brand color**, warm neutral backgrounds and deep green photo banners, with opaque clinic panels, restrained borders and small shadows. The student portal prioritizes clear task labels and concise guidance. `ClinicBrand` supplies the shared stethoscope mark and campus-clinic identity. Real, locally hosted stock photos appear on authentication and both dashboards; credits and license links are in `public/images/CREDITS.md`.

Photo sections use `--hero-bg`, `--hero-text`, `--hero-muted` and `--hero-shade` for readable overlays in both themes. `--color-bg-accent` supplies the subtle green tint on the page background. `ClinicPhotoBanner` keeps signed-in dashboard imagery consistent and moves the photograph above its text on narrow screens. Keep photographs out of forms, data tables and queue controls.

## Files

| File | What it holds |
|---|---|
| `src/theme/tokens.css` | All tokens. Light values on `:root`, dark values on `:root[data-theme='dark']`. |
| `src/theme/global.css` | Base page styles and shared classes: `.glass`, `.btn`, `.alert`, `.visually-hidden`. |
| `src/theme/theme.ts` | Reads/saves the user's choice and applies it to `<html data-theme>`. |
| `src/theme/ThemeProvider.tsx` | React context. Exposes `useTheme()`. |
| `src/components/ThemeToggle.tsx` | The Light / System / Dark switch. |
| `src/components/AppHeader.tsx` | Top bar for signed-out pages (login, register). |
| `src/components/ClinicBrand.tsx` | Shared QueueSmart mark and Campus health clinic subtitle for student and staff headers. |
| `src/components/AppShell.tsx` | Layout for signed-in pages: sidebar with navigation, theme switch and sign out. Becomes a slide-in drawer below 900px. |
| `index.html` | Small inline script that applies the saved theme before first paint, so there's no flash. |

## Rules

1. **Use tokens, never raw colors.** Write `color: var(--color-text-muted)`, not `color: #52525b`. Raw hex values belong only in `tokens.css`.
2. **New token? Add it to both blocks** in `tokens.css` (light and dark), then list it below.
3. **Panels use `.glass`.** This existing shared class now creates an opaque panel; reuse it instead of adding custom shadows and borders per page.
4. **Spacing uses the 4px scale** (`--space-*`). Avoid one-off pixel values.

## Light / dark / system

- The user's choice is saved in `localStorage` under `queuesmart-theme` (`light`, `dark` or `system`). Default is `system`.
- `system` follows the OS setting and updates live when it changes.
- The resolved mode is set as `data-theme="light"` or `data-theme="dark"` on `<html>`. Style mode-specific things through tokens, not by checking `data-theme` in components.

Reading or changing it in React:

```tsx
import { useTheme } from '../theme/ThemeProvider'

const { preference, resolvedTheme, setPreference } = useTheme()
setPreference('dark')
```

## Panels (`.glass`)

`.glass` gives an opaque panel with a thin border and a small shadow. The class name is retained for compatibility across the student and admin screens. Panels stay readable without relying on background blur:

```tsx
<section className="glass">…</section>
```

It's built from these tokens, so tune the look here instead of in components:

| Token | Purpose |
|---|---|
| `--glass-bg` | Opaque panel fill |
| `--glass-bg-strong` | Opaque fill for dialogs and the mobile menu |
| `--glass-border` | Thin edge around the panel |
| `--glass-highlight` | Inner top highlight |
| `--glass-blur` / `--glass-saturate` | Legacy effect tokens retained for compatibility; the shared panel does not apply blur |
| `--glass-shadow` | Drop shadow |

**Inside a panel**, don't reuse `--glass-bg` (it would vanish against the panel). Use the surface tints instead:

| Token | Use for |
|---|---|
| `--surface-subtle` | Faint gray tint: stat tiles, row and button hover states |
| `--surface-selected` | Faint red tint: active nav item, selected toggle, icon chips |

## Token reference

**Color**

| Token | Use for |
|---|---|
| `--color-primary` / `--color-primary-hover` | Brand red: main actions, links, brand mark, active states |
| `--color-on-primary` | Text on top of primary |
| `--color-text` | Body text |
| `--color-text-muted` | Secondary text, hints |
| `--color-text-subtle` | Placeholders |
| `--color-bg` | Page background (solid) |
| `--surface-subtle` / `--surface-selected` | Tints inside panels (see Panels above) |
| `--color-danger` / `--color-danger-bg` | Error text and tinted error backgrounds |
| `--color-danger-solid` / `--color-danger-solid-hover` / `--color-on-danger` | Solid red buttons (sign out on hover, destructive confirms) |
| `--color-warning` / `--color-warning-bg` | "Almost ready" and other heads-up states |
| `--color-success` / `--color-success-bg` | Success messages |
| `--overlay-bg` | Dimmed backdrop behind dialogs and the mobile drawer |

**Form fields:** `--field-bg`, `--field-border`, `--field-border-focus`, `--focus-ring`

**Spacing:** `--space-1` (4px), `-2` (8px), `-3` (12px), `-4` (16px), `-5` (20px), `-6` (24px), `-8` (32px), `-10` (40px)

**Radius:** `--radius-sm` (8px), `--radius-md` (12px), `--radius-lg` (20px), `--radius-full`

**Type:** `--font-sans`, `--text-xs` through `--text-2xl`

**Motion:** `--duration-fast`, `--duration-base`, `--ease`. Motion is turned off for users with "reduce motion" enabled.

## Shared classes

| Class | What it is |
|---|---|
| `.glass` | Opaque bordered panel |
| `.btn` + `.btn-primary` / `.btn-ghost` / `.btn-danger` | Buttons. Add `.btn-block` for full width, `.btn-pill` for rounded ends. |
| `.btn-secondary` | Bordered secondary action, including service review links. |
| `.btn-danger-hover` | Quiet outline button that turns solid red on hover (sign out) |
| `.badge` + `.badge-success` / `-warning` / `-danger` / `-neutral` / `-primary` | Small rounded status labels |
| `.alert` + `.alert-error` / `.alert-success` / `.alert-warning` | Inline status messages |
| `.visually-hidden` | Hidden on screen, still read by screen readers |

## Shared components

| Component | Use for |
|---|---|
| `AppShell` | Wraps every signed-in route (set up in `App.tsx`). Pages render inside it. |
| `PageHeader` | The title and description at the top of each signed-in page. |
| `ConfirmDialog` | "Are you sure?" popups. Built on the native `<dialog>`, so focus trapping and Escape work automatically. Admin's own form dialogs (e.g. `ServiceFormDialog.tsx`) follow the same native-`<dialog>` pattern for a bigger form instead of a yes/no choice. |
| `TextField` | Every text input. Handles the label, hint, error message, accessibility attributes and the password Show/Hide button. |
| `TextArea` / `SelectField` | Multi-line text and fixed-choice siblings of `TextField` — all three share its stylesheet, so they always look consistent. |

## Icons

Use [React Icons](https://react-icons.github.io/react-icons/), Lucide set only (`react-icons/lu`), so icons share one style. Mark decorative icons `aria-hidden="true"`; an icon-only button needs an `aria-label`.

```tsx
import { LuHistory } from 'react-icons/lu'

<LuHistory aria-hidden="true" />
```
