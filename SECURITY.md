# Security policy

## Reporting a vulnerability

Use **Report a vulnerability** in the Security tab of
[this repository](https://github.com/marowyck/sentinel/security). Please do not open a public issue.
Include the version or commit, the steps and the impact. Only the latest commit on `main` gets
fixes.

## What Sentinel assumes

Every analysed repository is hostile. The people who run the server and hold `.env` are trusted.

| Threat | Protection |
| --- | --- |
| Code that runs when analysed | Nothing is installed, built, imported or executed. Clones skip hooks, submodules and LFS. |
| Hostile clone address | Only `https://github.com/owner/name` is accepted, checked by pattern, and the branch cannot start with a dash. |
| Hostile ZIP | Limits on size, files and compression ratio. Links, absolute paths and `..` are refused before writing. |
| A parser or scanner is exploited | The worker has no root, no capabilities, a read-only system and limits on memory, processor, processes and time. |
| Secrets leaking from analysed code | They are masked before results are stored, logged, exported or sent to a model. |
| Another person's data | Every query checks the owner. Someone else's id answers 404. |
| Stolen database | Passwords use Argon2id. Session and API tokens are hashed. GitHub tokens and AI keys are encrypted with a key that is not in the database. |
| Cross-site requests and scripts | SameSite cookie, CSRF token, Content-Security-Policy, and analysed code is always shown as text. |
| Guessing passwords | Limits per account and per address. Visitors cannot choose the address that is counted. |
| Text in code that tries to steer the AI | The model has no tools. Its output is checked against the lines it received and only shown as a suggestion. |

## Known limits

- The worker needs the network to clone and to query advisories, so an exploited scanner could
  reach it too. Run Sentinel on a separate network if you analyse code you strongly distrust.
- `script-src` allows inline scripts, which Next.js needs for static pages.
- Masking covers what Gitleaks recognises. A secret in an unusual format can go unnoticed.
- A `.sentinel.yml` inside the analysed repository can exclude paths and turn rules off.
- GitHub has no read-only scope for private repositories in OAuth Apps. Sentinel only reads, but
  the stored token could write.
