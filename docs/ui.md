# url@himc29 — UI Design Brief (v1)

One page, one job: paste a long URL, click **Shorten**, copy the short link.
Works against `docs/API.md` unchanged: `POST /api/links` with `{ "url": "..." }`,
success `{ code, shortUrl }`, error `{ error, message }`.

## Direction

Terminal-like, toned down, matching himc29.dev. Monospace only for the header
name, the input, and the short link; Instrument Sans everywhere else. No
animation, no extra features, no dependencies beyond React + Vite + Tailwind v4.

## Design tokens (Tailwind v4 `@theme`, single source of truth)

Defined once in a `@theme` block, exactly as the portfolio does, plus one
error colour:

| Token           | Value                                                                       | Use                                                     |
| --------------- | --------------------------------------------------------------------------- | ------------------------------------------------------- |
| `--font-sans`   | `"Instrument Sans", ui-sans-system, system-ui, sans-serif`                  | Body text, headings, buttons, labels                    |
| `--font-mono`   | `"IBM Plex Mono", ui-monospace, SFMono-Regular, Menlo, Consolas, monospace` | Header, input, short link                               |
| `--color-ink`   | `#1c1917`                                                                   | Page background, text on brass                          |
| `--color-panel` | `#23201d`                                                                   | Input and result panel background                       |
| `--color-brass` | `#c9a96a`                                                                   | Accent: button fill, header `@`, links, focus/selection |
| `--color-error` | `#fca5a5`                                                                   | Error text and invalid-input border only                |

- Body: `bg-ink font-sans text-stone-200 antialiased`.
- Fonts load the simplest way: Google Fonts `<link>` tags in `index.html`
  (preconnect + `display=swap`), same as the portfolio. No font packages/files.
- Selection: brass background, ink text.
- Focus (global `:focus-visible`): `outline: 2px solid brass; outline-offset: 3px`.
- `@media (prefers-reduced-motion: reduce)`: transitions/animations off,
  smooth scrolling off. There is no motion anyway (see States).
- Contrast (AA): brass on ink 7.8:1, brass on panel 7.2:1, error red on ink
  9.2:1, stone-200 on panel 12.9:1, stone-400 on ink 6.9:1.

## Layout

- Full-height ink page. Small mono header top-left: a link to `/` reading
  `url@himc29` (stone-400, only the `@` in brass).
- Main content in one horizontally centred column, `max-w-xl` (36rem),
  top-anchored roughly a third of the way down the screen (`pt-[24vh]` on
  `<main>`, on top of the header). Top-anchoring (not vertical centring)
  means the result panel appearing pushes the page taller downwards
  without the heading/form shifting up. `<main>` is `flex-1` inside the
  `min-h-screen` column, so the footer stays at the bottom on short
  pages; on short/phone screens the `vh` offset scales down and the page
  scrolls instead of compressing. No card around the form itself.
- Heading (sans): **“Shorten a URL”**, subtext: “Paste a long link to get a
  short one.”
- Form row: visible label “Long URL” above a flex row — input grows
  (`flex-1`), `Shorten` button beside it. Below `sm`, the row stacks and the
  button is full-width.
- Result panel (success only) sits below the form: `bg-panel`, `rounded-lg`,
  padding, `flex` row wrapping on mobile — label + mono link, `Copy` button.
- Slim footer, centred, small stone-400 text: “Made by Him C.” with
  `himc29.dev` linking to the portfolio.
- Browser tab: title `url@himc29 — URL Shortener`; `favicon.svg` in `public/`:
  brass `@` on an ink rounded square.
- Input/button/panel share `rounded-lg`. Input: panel background, stone-700
  border, stone-400 placeholder. Primary button: brass fill, ink text.
  `Copy` is secondary: transparent with a stone border, brass on hover.

## Form behaviour

- Input is `type="text"` with `inputMode="url"`, `spellCheck={false}`,
  `autoComplete="off"`, real `<label htmlFor>` (“Long URL”). No native browser
  validation (`noValidate` on the form) so our inline error always shows.
- The backend decides URL format. Frontend only trims whitespace and locally
  rejects empty input (no request sent). Everything else is POSTed and the
  API's `message` is shown on error.
- Editing the input clears any error and any previous result, so a stale
  link is never shown for a new URL.
- The `Shorten` button is always enabled when idle (including when empty);
  it is only disabled while a request is in flight.

## States

### Empty (initial)

- Input empty, mono placeholder `https://example.com/a-very-long-url`.
- `Shorten` enabled. No error, no result, no helper text beyond the label.

### Loading

- Button disabled, text changes to `Shortening…`. No spinner/progress bar.
- Input stays as-is; the disabled button prevents double submits.
- Outcome is announced via a polite live region (`aria-live="polite"`) when
  it arrives; focus is not moved.

### Success

- Result panel appears below the form: small sans label “Your short link:”,
  then the `shortUrl` in mono brass as a real link (clickable, e.g.
  `https://url.himc29.dev/aB3xYz`), breaking onto multiple lines if needed.
- `Copy` button copies `shortUrl` (`navigator.clipboard.writeText`). On
  success its text becomes `Copied` for ~2 seconds, then reverts; a polite
  live region announces “Link copied”. Tab order after `Shorten`: link, `Copy`.
- If clipboard access fails: the link text is auto-selected and a small note
  shows: “Copy didn't work — select the link and copy manually.”
- Shortening again replaces the result. Clicking `Shorten` with an empty
  input after a success clears the result and shows the empty error.

### Error

- Inline directly below the input, in `--color-error`, formatted
  `Error: {message}`. Input gets `aria-invalid="true"` and
  `aria-describedby` pointing at the error; border turns error-coloured.
  Focus is not moved programmatically.
- API errors use the API's own `message` verbatim (e.g. “Please enter a
  valid URL” for `invalid_url`). Empty/whitespace input uses that same
  wording locally, without a request, and shows no technical details.
- Failures with no usable API message (network down, non-JSON/empty error
  body): `Error: Couldn't shorten that link. Please try again.` plus a
  collapsed `<details>` titled “Technical details” showing only the HTTP
  status (or “Network error” when there is no response) and the short error
  name (e.g. `Failed to fetch`). The full server response is never shown.
- Errors clear when the input is edited or a new submit succeeds.

## Accessibility checklist

- Visible label on the input; placeholder never stands in for a label.
- Global brass `:focus-visible` outline (2px, 3px offset) on every control.
- `aria-invalid` + `aria-describedby` on error; polite live region for
  success/copy outcomes; link text is the URL itself (meaningful out of context).
- All text/background pairs AA or better (ratios above); error never conveyed
  by colour alone — it has the `Error:` prefix and field linkage.
- `prefers-reduced-motion` honoured; no animation exists to begin with.

## Out of scope for v1

History/saved links, custom codes, QR codes, link previews with stats,
accounts, a “Shorten another” button, toast popups, loading spinners.
