# url@himc29 — frontend

React + Vite + Tailwind CSS v4. The design brief is `../docs/ui.md`;
the API contract is `../docs/API.md` (the app always calls the relative
`POST /api/links`, so Flask can serve the built files from one origin).

## Run locally

```bash
npm install
npm run dev        # http://localhost:5173
```

Out of the box a **dev-only mock API** is on (`VITE_MOCK_API=success` in
`.env.local`, see `.env.example`). Switch scenarios per test by editing
the page URL — no restart needed:

| URL                   | Simulates                                             |
| --------------------- | ----------------------------------------------------- |
| `/?mock=success`      | API success (`aB3xYz` short link)                     |
| `/?mock=invalid`      | API error “Please enter a valid URL”                  |
| `/?mock=network`      | Network failure → generic error + Technical details   |
| `/?mock=server-error` | HTTP 500, no body → generic error + Technical details |
| `/?mock=off`          | Mock off: real request via the Vite proxy to Flask    |

**Backend port (dev):** edit `API_PROXY_TARGET` in `vite.config.js`
(default `http://localhost:5000`, proxies `/api`).

When Flask is ready: set `VITE_MOCK_API=off` (or delete `.env.local`)
and run the backend on that port. The mock is loaded only behind
`import.meta.env.DEV` with a dynamic `import()`, so it is **not** in
production builds (check: `grep -r himc29-mock-only-never-ship dist`
prints nothing).

## Build

```bash
npm run build      # output in frontend/dist/ — serve that folder with Flask
```
