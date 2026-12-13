## Basics

- [ ] Only http:// and https:// URLs are accepted
- [ ] Invalid or empty input returns a clear error, not a crash
- [ ] Short codes are random and checked for duplicates
- [ ] Short codes only use letters and numbers
- [ ] Redirect uses 302, not 301
- [ ] Unknown codes show a friendly 404 page

## Safety (add one at a time)

- [ ] Links expire after a set time (e.g. 7 days)
- [ ] Block links that use raw IP addresses
- [ ] Block links to risky file types (.exe, .apk, .dmg, .zip, .msi)
- [ ] Block links that point back to my own domain
- [ ] Preview page showing the full target domain before redirecting
- [ ] Rate limit link creation per visitor
- [ ] Cloudflare Turnstile captcha on link creation
- [ ] Check links against a phishing blocklist
- [ ] Report button and abuse@himc29.dev

## Reliability

- [ ] SQLite database stored on the HDD
- [ ] Regular database backups
- [ ] App restarts automatically after a reboot or crash
- [ ] Secrets (API keys) are in a .env file and not in git

## Advanced (last)

- [ ] Follow redirects safely before accepting a link
- [ ] New-domain and lookalike-domain checks
- [ ] Click-spike pause
- [ ] Domain-wide bans
