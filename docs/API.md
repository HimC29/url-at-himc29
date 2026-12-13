POST /api/links

send: { "url": "https://example.com/long" }
When TURNSTILE_SECRET_KEY is configured on the backend, also send
{ "turnstileToken": "..." } from the frontend widget.

success (201):
{ "code": "aB3xYz", "shortUrl": "http://localhost:5000/aB3xYz" }

errors (400 bad_request): invalid URL — examples:
{ "error": "bad_request", "message": "Request body must be a JSON object." }
{ "error": "bad_request", "message": "Url data cannot be empty." }
{ "error": "bad_request", "message": "Url must start with http:// or https://." }
{ "error": "bad_request", "message": "Url hostname must not be an IP address." }
{ "error": "bad_request", "message": "Url file type is not allowed." }
{ "error": "bad_request", "message": "Url domain is banned." }
{ "error": "bad_request", "message": "Url must not point to this shortener." }

error (403 captcha_failed, only when Turnstile is configured):
{ "error": "captcha_failed", "message": "Please complete the captcha and try again." }

error (429 rate_limited, with a Retry-After header):
{ "error": "rate_limited", "message": "Too many links created. Please try again later." }

GET /<code>

success (302):
Redirects to the original URL via the Location header.

errors (JSON, or a small HTML page when the client accepts text/html):
404: { "error": "not_found", "message": "Short link not found." }
410: { "error": "gone", "message": "Short link has expired." }

GET /<code>+

success (200, text/plain):
Domain: example.com
URL: https://example.com/long

errors: same 404/410 as GET /<code>.

GET /api/health

success (200): { "status": "ok", "db": true }
failure (503): { "status": "degraded", "db": false }
