# Security

## Passwords

- Stored as Argon2id hashes (`argon2-cffi`, 64 MiB, 3 passes, 4 lanes). The hash contains its
  salt and parameters. Passwords are never stored or logged.
- Hashing runs in a dedicated pool of 4 threads, so it never blocks the API and the memory used
  by simultaneous logins is capped.
- Passwords are normalized to Unicode NFC before hashing.
- Policy (NIST SP 800-63B-4): 15 to 128 characters, no composition rules, no email address
  inside, and a small blocklist of weak passwords.
- `UserPublic` is the only way users leave the API. It has no password or hash field.

## Registration

- Closed by default (`BOTSTATION_REGISTRATION_OPEN=false`). See `docs/decisions.md`.
- A client cannot choose its role (`extra="forbid"` on the request).
- Duplicate emails are decided by the database UNIQUE constraint, so simultaneous requests
  cannot both succeed.

## Error responses

Validation errors contain only `loc`, `msg` and `type`. The submitted values are removed,
because FastAPI would otherwise repeat the password in its answer.

## Known limitations

- Registering with an existing email answers `409`, which reveals that the email is registered.
  Hiding this needs email verification, which does not exist yet.
- No rate limiting yet on registration and login.
- The password blocklist is small. A check against leaked-password lists is planned.