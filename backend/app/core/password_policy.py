"""Rules for new passwords, following NIST SP 800-63B-4.

- A password that is the only login factor must have at least 15 characters. Every Unicode
  code point counts as one character.
- No composition rules ("one digit, one symbol"): they push people to predictable patterns.
- Passwords must be screened against a blocklist of known-bad choices, including words from
  the context of the account (here: the email address).

The blocklist below is deliberately small. Checking against a large list of leaked passwords
(for example the Have I Been Pwned range API, which never receives the password) is a planned
improvement.
"""
import unicodedata

MIN_LENGTH = 15
MAX_LENGTH = 128
MIN_DISTINCT_CHARACTERS = 5

# Long passwords that still appear in every list of weak passwords (lowercase).
COMMON_PASSWORDS = frozenset(
    {
        "passwordpassword",
        "password1234567",
        "password12345678",
        "123456789012345",
        "1234567890123456",
        "12345678901234567890",
        "123456789123456789",
        "qwertyuiopasdfgh",
        "qwertyuiopasdfghjkl",
        "qwertyuiop1234567890",
        "abcdefghijklmnop",
        "abcdefghijklmnopqrstuvwxyz",
        "iloveyouiloveyou",
        "letmeinletmeinletmein",
        "administrator123456",
        "welcomewelcomewelcome",
        "thequickbrownfoxjumpsoverthelazydog",
        "correcthorsebatterystaple",
    }
)


class PasswordPolicyError(ValueError):
    """The password is not acceptable. The message is safe to show to the user."""


def check_password_policy(password: str, *, email: str | None = None) -> None:
    normalized = unicodedata.normalize("NFC", password)

    if len(normalized) < MIN_LENGTH:
        raise PasswordPolicyError(f"Password must be at least {MIN_LENGTH} characters long.")
    if len(normalized) > MAX_LENGTH:
        raise PasswordPolicyError(f"Password must be at most {MAX_LENGTH} characters long.")

    lowered = normalized.casefold().strip()
    if lowered in COMMON_PASSWORDS:
        raise PasswordPolicyError("This password is too common. Choose a different one.")
    if len(set(lowered)) < MIN_DISTINCT_CHARACTERS:
        raise PasswordPolicyError("This password is too repetitive. Choose a different one.")

    if email:
        address = email.strip().casefold()
        local_part = address.split("@", 1)[0]
        if address in lowered or (len(local_part) >= 4 and local_part in lowered):
            raise PasswordPolicyError("Password must not contain your email address.")