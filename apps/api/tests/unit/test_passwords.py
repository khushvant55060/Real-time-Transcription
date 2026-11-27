"""Password hashes verify and do not echo the password."""

from app.security.passwords import hash_password, verify_password


def test_hash_verifies_the_same_password() -> None:
    stored = hash_password("correct-horse-1")
    assert verify_password("correct-horse-1", stored)
    assert stored != "correct-horse-1"


def test_wrong_password_does_not_verify() -> None:
    stored = hash_password("correct-horse-1")
    assert not verify_password("wrong-password", stored)
