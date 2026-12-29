import pytest
from argon2 import PasswordHasher

from app.core.security import hash_password, password_needs_rehash, verify_password

PASSWORD = "a long enough test password"


@pytest.mark.anyio
async def test_hash_is_argon2id_with_the_agreed_parameters():
    password_hash = await hash_password(PASSWORD)

    assert password_hash.startswith("$argon2id$v=19$m=65536,t=3,p=4$")
    assert PASSWORD not in password_hash


@pytest.mark.anyio
async def test_the_right_password_verifies_and_a_wrong_one_does_not():
    password_hash = await hash_password(PASSWORD)

    assert await verify_password(PASSWORD, password_hash) is True
    assert await verify_password(PASSWORD + "x", password_hash) is False


@pytest.mark.anyio
async def test_the_same_password_gets_a_different_hash_every_time():
    assert await hash_password(PASSWORD) != await hash_password(PASSWORD)  # random salt


@pytest.mark.anyio
async def test_unicode_forms_of_the_same_text_are_the_same_password():
    composed = "caf\u00e9 caf\u00e9 caf\u00e9 caf\u00e9"  # é as one character
    decomposed = "cafe\u0301 cafe\u0301 cafe\u0301 cafe\u0301"  # e plus a combining accent

    assert await verify_password(decomposed, await hash_password(composed)) is True


@pytest.mark.anyio
async def test_a_damaged_hash_is_a_failed_check_not_a_crash():
    assert await verify_password(PASSWORD, "not-a-hash") is False
    assert await verify_password(PASSWORD, "") is False


@pytest.mark.anyio
async def test_hashes_made_with_weaker_parameters_need_a_rehash():
    weak_hash = PasswordHasher(time_cost=1, memory_cost=8, parallelism=1).hash(PASSWORD)

    assert password_needs_rehash(weak_hash) is True
    assert password_needs_rehash(await hash_password(PASSWORD)) is False