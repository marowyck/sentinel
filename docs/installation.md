# Installation

## Requirements

Docker with Compose 2.24 or newer, 4 GB of free memory and about 5 GB of disk. The scanner
binaries are built for x86-64.

## Start

```sh
git clone https://github.com/marowyck/sentinel
cd sentinel
./scripts/setup.sh          # creates .env with random secrets
docker compose up --build
```

Open <http://localhost:3000> and create an account. On Windows, run the script in Git Bash or WSL,
or copy `.env.example` to `.env` and fill in the two secrets.

## Settings

All of them live in `.env`.

| Variable | Default | Meaning |
| --- | --- | --- |
| `SENTINEL_SECRET_KEY` | required | Encrypts stored tokens and keys. If it changes, people have to connect GitHub and AI again. |
| `POSTGRES_PASSWORD` | required | Password of the database container. |
| `SENTINEL_PUBLIC_URL` | `http://localhost:3000` | Address people open. With `https://`, cookies are marked secure. |
| `SENTINEL_PORT` | `3000` | Local port. |
| `SENTINEL_ALLOW_REGISTRATION` | `true` | Set to `false` after creating your accounts. |
| `SENTINEL_PROXIES_IN_FRONT` | `0` | Reverse proxies in front of Sentinel. Needed for correct rate limits. |
| `SENTINEL_GITHUB_CLIENT_ID`, `SENTINEL_GITHUB_CLIENT_SECRET` | empty | GitHub sign-in and private repositories. |
| `SENTINEL_AI_COMPATIBLE_BASE_URL` | empty | Address of an OpenAI-compatible server, such as a local model. |

## On a server

Sentinel listens only on `127.0.0.1`. Put a reverse proxy with HTTPS in front, set
`SENTINEL_PUBLIC_URL` to the public address and `SENTINEL_PROXIES_IN_FRONT=1`. The proxy must add
the visitor to `X-Forwarded-For` and accept bodies of 100 MB for ZIP uploads.

## GitHub

1. Create an OAuth App at <https://github.com/settings/developers>.
2. Set the callback address to `<SENTINEL_PUBLIC_URL>/api/v1/auth/github/callback`.
3. Put the client id and secret in `.env`, then run `docker compose up -d`.

Signing in asks only for the profile and email. Private repositories are a separate step in
Settings, because GitHub's `repo` scope also allows writing. Sentinel only ever clones.

## AI review

Each person adds their own key in Settings. It is stored encrypted and never shown again. Nothing
is sent until they ask for a review and confirm what will be sent.

## Command line

```sh
pip install "git+https://github.com/marowyck/sentinel#subdirectory=packages/engine"
sentinel scan .                     # print findings
sentinel scan . --json result.json  # everything, for other tools
sentinel scan . --fail-on high      # exit with 1, for CI
sentinel rules                      # list the rules
```

Security scanners run when `gitleaks`, `osv-scanner` and `semgrep` are installed. Otherwise the
result says that they did not run.

To send a local folder to a server, create a token in Settings:

```sh
SENTINEL_TOKEN=snt_... sentinel push . --server https://sentinel.example.com --repository <id>
```

## Backup and update

```sh
docker compose exec postgres pg_dump -U sentinel sentinel > backup.sql
git pull && docker compose up --build -d   # migrations run on start
```

Keep `.env` with the backup. Without the secret key, stored tokens cannot be read.
