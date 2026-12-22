import time
import uuid as uuid_module
from typing import Any

import jwt
from pwdlib import PasswordHash

from app.core.config import settings
from app.db.client import table
from app.db.keys import lockout_key

password_hasher = PasswordHash.recommended()

COMMON_PASSWORDS = {
    "123456",
    "123456789",
    "qwerty",
    "password",
    "12345678",
    "111111",
    "123123",
    "abc123",
    "1234567",
    "password1",
    "qwerty123",
    "1q2w3e4r",
    "000000",
    "iloveyou",
    "dragon",
    "monkey",
    "letmein",
    "sunshine",
    "princess",
    "football",
    "baseball",
    "welcome",
    "admin",
    "login",
    "passw0rd",
    "starwars",
    "whatever",
    "trustno1",
    "qazwsx",
    "superman",
    "batman",
    "master",
    "hello",
    "freedom",
    "charlie",
    "aa123456",
    "donald",
    "secret",
    "zxcvbnm",
    "121212",
    "654321",
    "123321",
    "contraseña",
    "contrasena",
    "españa",
    "espana",
    "holamundo",
    "hola1234",
}


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(password: str, hashed: str | None) -> bool:
    if not hashed:
        return False
    try:
        return password_hasher.verify(password, hashed)
    except Exception:
        return False


def validate_password_strength(password: str, user: dict[str, Any] | None = None) -> list[str]:
    errors: list[str] = []

    if len(password) < settings.password_min_length:
        errors.append(
            "This password is too short. It must contain at least "
            f"{settings.password_min_length} characters."
        )

    if password.isdigit():
        errors.append("This password is entirely numeric.")

    if password.strip().lower() in COMMON_PASSWORDS:
        errors.append("This password is too common.")

    def attributes() -> list[str]:
        if not user:
            return []
        return [
            str(user.get("username") or ""),
            str(user.get("email") or ""),
            str(user.get("first_name") or ""),
            str(user.get("last_name") or ""),
        ]

    lowered = password.strip().lower()
    if len(password) >= 3:
        for attribute in attributes():
            if not attribute:
                continue
            candidate = attribute.strip().lower()
            if candidate and (lowered in candidate or candidate in lowered):
                errors.append("The password is too similar to the user information.")
                break

    return errors


def _encode(payload: dict[str, Any], lifetime: int) -> str:
    issued_at = int(time.time())
    body = {
        **payload,
        "iat": issued_at,
        "exp": issued_at + lifetime,
        "jti": uuid_module.uuid4().hex,
    }
    return jwt.encode(body, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def create_access_token(user_uuid: str, version: int = 0) -> str:
    return _encode(
        {"sub": user_uuid, "ver": version, "token_type": "access"},
        settings.access_token_lifetime,
    )


def create_refresh_token(user_uuid: str, version: int = 0) -> str:
    return _encode(
        {"sub": user_uuid, "ver": version, "token_type": "refresh"},
        settings.refresh_token_lifetime,
    )


def is_current_session(payload: dict[str, Any], user: dict[str, Any]) -> bool:
    """Tell whether a token was issued after the last password change.

    Tokens issued before session versions existed carry no `ver` claim and count
    as version 0, so nobody is signed out until they change their password.
    """
    return int(payload.get("ver") or 0) == int(user.get("token_version") or 0)


def decode_token(token: str, expected_type: str | None = None) -> dict[str, Any]:
    payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    if expected_type and payload.get("token_type") != expected_type:
        raise jwt.InvalidTokenError("Wrong token type")
    return payload


def _lockout_item(identifier: str) -> dict[str, Any] | None:
    return table().get(**lockout_key(identifier))


def is_locked_out(identifier: str, max_attempts: int | None = None) -> bool:
    item = _lockout_item(identifier)
    if not item:
        return False

    attempts = int(item.get("attempts", 0))
    expires_at = int(item.get("expires_at", 0))
    if expires_at and expires_at < int(time.time()):
        return False
    return attempts >= (max_attempts or settings.lockout_max_attempts)


def register_failed_attempt(identifier: str) -> int:
    """Count a failure inside the current window, or open a new one.

    DynamoDB deletes expired items up to days later, so the window has to be
    restarted here instead of relying on the TTL.
    """
    now = int(time.time())
    key = lockout_key(identifier)
    dynamo = table().table
    try:
        response = dynamo.update_item(
            Key=key,
            UpdateExpression="ADD attempts :one",
            ConditionExpression="expires_at >= :now",
            ExpressionAttributeValues={":one": 1, ":now": now},
            ReturnValues="UPDATED_NEW",
        )
        return int(response["Attributes"]["attempts"])
    except dynamo.meta.client.exceptions.ConditionalCheckFailedException:
        expires_at = now + settings.lockout_window_seconds
        table().put({**key, "attempts": 1, "expires_at": expires_at, "ttl": expires_at})
        return 1


def clear_failed_attempts(identifier: str) -> None:
    key = lockout_key(identifier)
    table().delete(pk=key["pk"], sk=key["sk"])
