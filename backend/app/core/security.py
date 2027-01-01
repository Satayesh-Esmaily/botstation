"""Password hashing with Argon2id.

Argon2id is the algorithm recommended by OWASP and standardised in RFC 9106. The defaults of
argon2-cffi (64 MiB of memory, 3 passes, 4 lanes) follow the "low memory" profile of that RFC.
A hash string contains its own salt and parameters, so no extra columns are needed.
"""
import asyncio
import unicodedata
from concurrent.futures import ThreadPoolExecutor

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

_hasher = PasswordHasher()

# One hash takes ~150 ms and 64 MiB. A small dedicated pool keeps it off the event loop and puts
# a ceiling on memory use (4 x 64 MiB) when many people log in at the same moment.
_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="password-hash")

# A hash of a throwaway password. When a login names an unknown email, the password is still
# checked against this hash, so "no such account" and "wrong password" take equally long.
DUMMY_PASSWORD_HASH = _hasher.hash("botstation-dummy-password-for-timing")

def prepare_password(password: str) -> str:
    """Unicode NFC normalization (NIST SP 800-63B-4), so the same visible password always
    produces the same bytes, whatever keyboard or system typed it."""
    return unicodedata.normalize("NFC", password)


async def hash_password(password: str) -> str:
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(_executor, _hasher.hash, prepare_password(password))


async def verify_password(password: str, password_hash: str) -> bool:
    """True only if the password matches. A wrong password or a damaged hash both give False."""
    loop = asyncio.get_running_loop()
    try:
        return await loop.run_in_executor(
            _executor, _hasher.verify, password_hash, prepare_password(password)
        )
    except (VerificationError, InvalidHashError):
        return False


def password_needs_rehash(password_hash: str) -> bool:
    """True if the hash was made with weaker parameters than today's. The login code re-hashes
    the password with the current parameters while it has the plain password at hand."""
    return _hasher.check_needs_rehash(password_hash)