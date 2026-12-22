# API

Base address: `/api/v1`. The full schema, generated from the code, is at `/api/docs` on a running
server.

## Authentication

The browser uses the session cookie set by `POST /auth/login`. Every request that writes also needs
the header `X-CSRF-Token`, with the value returned by `GET /auth/me`.

The CLI uses `Authorization: Bearer snt_...`. Tokens work only for uploading a new version and for
reading the state of its analysis.

Errors have the form `{"detail": "text for people"}`. Someone else's resource answers 404, the same
as one that does not exist. A rate limit answers 429 with `Retry-After`.

## Endpoints

| Method and path | Purpose |
| --- | --- |
| `GET /auth/config` | What this server allows |
| `POST /auth/register`, `/auth/login`, `/auth/logout` | Account and session |
| `GET`, `PATCH /auth/me` | Profile and CSRF token |
| `POST /auth/password`, `/auth/delete-account` | Password and account removal |
| `GET /auth/github/start`, `/auth/github/callback`, `DELETE /auth/github` | GitHub connection |
| `GET`, `POST /tokens`, `DELETE /tokens/{id}` | Command line tokens |
| `GET /overview` | Latest result of each repository, and recent analyses |
| `GET`, `POST /repositories` | List, or add from GitHub |
| `POST /repositories/upload` | Add from a ZIP file |
| `GET`, `PATCH`, `DELETE /repositories/{id}` | Read, change settings, remove |
| `GET`, `POST /repositories/{id}/analyses` | History, or start an analysis |
| `POST /repositories/{id}/upload` | New version of an uploaded repository |
| `GET /repositories/{id}/disabled-rules`, `PUT`, `DELETE .../{rule}` | Turn rules off, with a reason |
| `GET`, `POST /repositories/{id}/architecture-rules`, `PUT`, `DELETE .../{id}` | Custom architecture rules |
| `GET /analyses/{id}` | State, score, summary, tools and limitations |
| `GET /analyses/{id}/files`, `/graph`, `/architecture`, `/inventory` | Detailed results |
| `POST /analyses/{id}/cancel`, `/retry` | Stop, or run again |
| `GET /analyses/{id}/report?format=pdf\|html\|md\|json` | Report |
| `GET /findings` | Filter, search, sort and group |
| `GET`, `PATCH /findings/{id}`, `POST /findings/bulk` | Detail and status |
| `GET /rules` | Catalogue, limits and score constants. Public. |
| `GET`, `PUT`, `DELETE /ai/settings` | AI provider |
| `POST /repositories/{id}/reviews/preview` | What a review would send |
| `GET`, `POST /repositories/{id}/reviews`, `GET /reviews/{id}` | Reviews |
| `POST /reviews/{id}/suggestions/{index}/finding` | Turn a suggestion into a finding |

## Filtering findings

`severity`, `status`, `category` and `origin` can repeat. `repository_id`, `rule`, `path` and `q`
take one value. `sort` is `severity`, `path`, `rule` or `created`. `group` is `rule`, `file`,
`category` or `severity`. `size` goes up to 100.

```
GET /api/v1/findings?severity=critical&severity=high&status=open&group=rule
```
