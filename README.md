# url@himc29

![Flask](https://img.shields.io/badge/Flask-3.1-blue)
![React](https://img.shields.io/badge/React-19-61dafb)
![License](https://img.shields.io/badge/License-MIT-green)

**Live at [url.himc29.dev](https://url.himc29.dev)** — use it like any other
URL shortener. Flask serves the built React frontend, stores links in SQLite,
and redirects each short code to its destination.

## Using it

Paste an `http://` or `https://` URL, hit **Shorten**, and copy the short
link from the result panel.

To see where a short link goes before following it, append `+` to the code —
`<base>/<code>+` returns the destination domain and URL as plain text instead
of redirecting. Short links last 30 days; unknown codes return `404` and
expired ones `410`. There are no accounts and no saved-link history.

## Features

- **Shorten** — `POST /api/links` with `{ "url": "..." }` returns `201`
  `{ code, shortUrl }`. Codes are 6 random letters/digits (generated with
  `secrets`, collision-checked), e.g. `aB3xYz`.
- **Redirect** — `GET /<code>` replies `302` to the original URL; serving the
  frontend and the API from one Flask origin keeps `shortUrl` same-origin.
- **Preview** — `GET /<code>+` shows the target domain and URL without
  redirecting.
- **Validation** — the backend accepts only `http://`/`https://` URLs up to
  2048 characters, with no whitespace or control characters, no embedded
  credentials, a valid non-zero port, and a non-IP, ASCII, non-punycode
  (`xn--`) hostname. Risky file types (`.exe`, `.apk`, `.dmg`, `.zip`,
  `.msi`), domains in the SQLite `banned_domains` blocklist (subdomains
  included), and URLs pointing back at this shortener are rejected with
  `400`.
- **Rate limiting & captcha** — link creation is throttled per client IP
  (default 20/hour, `429` with `Retry-After`, counted in SQLite) and can
  require a Cloudflare Turnstile token when configured (`403` without a
  valid one). Unknown/expired codes return a small HTML page to browsers
  and JSON to API clients; expired links are purged as new ones are created.
- **Copy & errors** — the **Copy** button copies the short link ("Copied" for
  ~2s, or auto-selects the link text if clipboard access fails). API errors
  show their own `message` inline; failures with no usable message fall back
  to a generic error plus expandable Technical details. Editing the input
  clears the error and any stale result.
- **Accessible single page** — visible label, `aria-invalid`/`aria-describedby`
  on errors, a polite live region announcing outcomes, a clear focus outline,
  and `prefers-reduced-motion` respected.

## Tech stack

- **Backend:** Flask 3.1 (`app.py` routes, `config.py` settings) with
  `python-dotenv` — copy `.env.example` to `.env` at the repo root for
  `BASE_URL` (default `http://localhost:5000`, used to build `shortUrl`),
  `DB_LOCATION` (default `data/links.db`), the rate-limit settings,
  `TURNSTILE_SECRET_KEY`, and `TRUST_PROXY_HEADERS` (only behind a reverse
  proxy you control)
- **Frontend:** React 19 + Vite with Tailwind CSS v4 — one small component in
  `frontend/src/App.jsx`, design tokens centralized in `frontend/src/index.css`
- **Data:** SQLite in WAL mode (`db.py`) — `links` (code, URL,
  created/expiry timestamps), `banned_domains`, and `rate_limits` tables;
  new links expire 30 days after creation

| File / Folder             | What's in it                                                       |
| ------------------------- | ------------------------------------------------------------------ |
| `app.py`                  | Routes: serve frontend, create link, redirect, preview, health     |
| `config.py`               | Env config (URLs, DB, rate limits, Turnstile) and risky extensions |
| `db.py`                   | SQLite storage, codes, expiry purge, blocklist and rate counters   |
| `validation.py`           | URL validation before a link is saved                              |
| `frontend/src/App.jsx`    | The whole page: form, error/result states, copy button             |
| `frontend/src/mockApi.js` | Dev-only mock API (stripped from production builds)                |
| `tests/`                  | Backend `unittest` suite (throwaway temp DB)                       |
| `docs/`                   | `API.md` contract, `ui.md` design brief, `improvements.md` backlog |

## Run locally

Requires Python 3.11+ and Node `^20.19.0 || >=22.12.0` (Vite's requirement).

```bash
git clone https://github.com/HimC29/url-at-himc29
cd url-at-himc29
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cd frontend
npm install
npm run build
cd ..
flask --app app run
```

Then open `http://localhost:5000`, paste a URL, and hit **Shorten**.

For frontend-only work, `npm run dev` in `frontend/` serves
`http://localhost:5173` and proxies `/api` to Flask on port 5000 (edit
`API_PROXY_TARGET` in `frontend/vite.config.js` to change it). A dev-only
mock API can fake success/invalid/network/server-error responses — copy
`frontend/.env.example` to `frontend/.env.local`, or append
`?mock=off`/`?mock=network`/etc. to the page URL; it is never included in
`npm run build`.

Backend tests (stdlib `unittest`, throwaway temp DB):
`python -m unittest discover -s tests -v`.

## Building for production

Flask serves the built frontend from `frontend/dist/` at `/`, so there is no
separate static host to configure:

```bash
cd frontend
npm install
npm run build
cd ..
gunicorn app:app --bind 0.0.0.0:5000
```

Set `BASE_URL` in `.env` to the public origin (e.g.
`https://url.himc29.dev`) so returned short links use it, and point
`DB_LOCATION` at wherever the SQLite file should live. For abuse
protection, also set `TURNSTILE_SECRET_KEY` in `.env` and
`VITE_TURNSTILE_SITE_KEY` in `frontend/.env.local`, then rebuild; set
`TRUST_PROXY_HEADERS=true` only when a reverse proxy you control forwards
the real client IP. `dist/` is git-ignored, so build it wherever you deploy.

## Changelog

### v1.1.0

- Privacy Policy page at `/privacy`, linked from the footer — covering what
  is stored, IP rate-limit retention, Cloudflare/Google Fonts processing,
  and how to request removal of a link

### v1.0.0

First release of url@himc29.

- One-page React shortener: paste a URL, get a copyable 6-character short link
- Flask API (`POST /api/links`) with redirects, a `+` preview route, and
  30-day link expiry (`404` unknown, `410` expired)
- URL validation and a domain blocklist: scheme/length/host checks, no raw
  IPs, embedded credentials, or risky file types, and no links back to this
  shortener
- Per-IP rate limiting on link creation, optional Cloudflare Turnstile
  captcha, friendly 404/410 pages, expired-link purging, and a health check
- SQLite persistence (WAL) with random, collision-checked codes
- Accessible terminal-style UI matching himc29.dev, with a dev-only mock API
  for testing frontend states without the backend

## Disclaimer

Short links redirect to third-party destinations whose content is not
controlled by this project. To inspect a destination before visiting it,
append `+` to the short code (e.g. `/aB3xYz+`). Links expire 30 days after
creation.

## License

MIT

Bug reports and suggestions welcome — open an issue.
