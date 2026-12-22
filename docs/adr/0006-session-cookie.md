# 6. Session cookie on one origin

Status: accepted, December 2026.

## Context

Tokens in browser storage can be read by any injected script. Cookies across origins need looser settings.

## Decision

The web server forwards `/api` to the API, so the browser sees one origin. The session is a random value in an httpOnly, SameSite=Lax cookie, and only its hash is stored. Every write needs a CSRF token. Passwords use Argon2id.

## Consequences

- A stolen database does not give working sessions.
- Signing out and changing a password end sessions at once.
- The address of the API is fixed when the web image is built.
- Next.js forwards `X-Forwarded-For` as the visitor sent it, so `forwarded.cjs` adds the real address at the end.
