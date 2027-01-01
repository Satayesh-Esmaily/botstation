# Security

## Passwords

- Stored as Argon2id hashes (`argon2-cffi`, 64 MiB, 3 passes, 4 lanes). The hash contains its
  salt and parameters. Passwords are never stored or logged.
- Hashing runs in a dedicated pool of 4 threads, so it never blocks the API and the memory used
  by simultaneous logins is capped.
- Passwords are normalized to Unicode NFC before hashing.
- Policy (NIST SP 800-63B-4): 15 to 128 characters, no composition rules, no email address
  inside, and a small blocklist of weak passwords.
- A hash made with older, weaker parameters is upgraded automatically at the next login.
- `UserPublic` is the only way users leave the API. It has no password or hash field.

## Login and sessions

- The server keeps the sessions (table `user_sessions`). The browser holds a random 256-bit
  token in a cookie; only the SHA-256 hash of the token is stored, so a copy of the database
  cannot be used to log in.
- Cookie: `HttpOnly` (JavaScript cannot read it), `SameSite=Lax`, `Secure` in production,
  `Path=/`.
- A session ends after 24 hours without activity or 14 days in total
  (`BOTSTATION_SESSION_IDLE_TIMEOUT_HOURS`, `BOTSTATION_SESSION_LIFETIME_DAYS`).
- Every request re-checks the session and that the account is active, so logging out, revoking
  a session or disabling a user takes effect immediately.
- A new login replaces the browser's previous session. `revoke_all_sessions` ends every session
  of a user (password change, account disabled).
- Login fails the same way for an unknown email, a wrong password and a disabled account: the
  same message, and a dummy hash is checked so the response time is the same too.

## CSRF

Browsers attach cookies to requests started by other websites, so a cookie alone is not enough.

- Requests that change something need the header `X-CSRF-Token`. The token is an HMAC of the
  session id with `BOTSTATION_SECRET_KEY`, and is returned in the body of the login and
  `/auth/me` responses (never in a cookie). The dashboard keeps it in memory.
- `SameSite=Lax` and the CORS allowlist are extra layers, not the main defence.
- Login has no session yet, so it checks the `Origin` header: only the dashboard origins
  (`BOTSTATION_CORS_ORIGINS`) and the server's own origin are accepted.
- New routes that need a login and change data must use `dependencies=[Depends(require_csrf)]`.

## Registration

- Closed by default (`BOTSTATION_REGISTRATION_OPEN=false`). See `docs/decisions.md`.
- A client cannot choose its role (`extra="forbid"` on the request).
- Duplicate emails are decided by the database UNIQUE constraint, so simultaneous requests
  cannot both succeed.

## Error responses

Validation errors contain only `loc`, `msg` and `type`. The submitted values are removed,
because FastAPI would otherwise repeat the password in its answer.

## Known limitations

- No rate limiting yet on login and registration. Argon2 makes each guess expensive, but a
  limit per address and per account is still needed (planned: Nginx `limit_req` and a Redis
  based limiter).
- Registering with an existing email answers `409`, which reveals that the email is registered.
  Hiding this needs email verification, which does not exist yet.
- The password blocklist is small. A check against leaked-password lists is planned.
- The dashboard and the API must be on the same site. In development use `localhost` for both:
  `localhost` and `127.0.0.1` count as different sites, and the `SameSite=Lax` cookie would not
  be sent between them.