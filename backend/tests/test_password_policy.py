import pytest

from app.core.password_policy import MAX_LENGTH, MIN_LENGTH, PasswordPolicyError, check_password_policy


def test_the_minimum_is_fifteen_characters():
    assert MIN_LENGTH == 15  # NIST SP 800-63B-4, password as the only factor


def test_a_long_passphrase_is_accepted_without_any_composition_rules():
    check_password_policy("correct horse battery")  # no digit, no symbol, no capital: fine


def test_fourteen_characters_are_too_short_and_fifteen_are_enough():
    with pytest.raises(PasswordPolicyError, match="at least 15"):
        check_password_policy("a" * 5 + "b" * 5 + "c" * 4)
    check_password_policy("abcdefghij12345")


def test_every_unicode_character_counts_as_one():
    check_password_policy("رمز عبور خیلی طولانی")  # 19 characters, Persian


def test_a_very_long_password_is_refused():
    with pytest.raises(PasswordPolicyError, match="at most"):
        check_password_policy("ab12" * (MAX_LENGTH // 4 + 1))


@pytest.mark.parametrize("password", ["PasswordPassword", "  1234567890123456 ", "QWERTYUIOPASDFGH"])
def test_known_bad_passwords_are_refused(password):
    with pytest.raises(PasswordPolicyError, match="too common"):
        check_password_policy(password)


@pytest.mark.parametrize("password", ["a" * 20, "abab" * 6, " " * 20])
def test_repetitive_passwords_are_refused(password):
    with pytest.raises(PasswordPolicyError, match="repetitive"):
        check_password_policy(password)


def test_the_email_address_cannot_be_part_of_the_password():
    with pytest.raises(PasswordPolicyError, match="email"):
        check_password_policy("my-ann.lee-password-1", email="Ann.Lee@example.com")
    with pytest.raises(PasswordPolicyError, match="email"):
        check_password_policy("xx ann.lee@example.com xx", email="ann.lee@example.com")


def test_a_short_part_of_the_email_is_not_a_problem():
    check_password_policy("this is a harmless passphrase", email="al@example.com")