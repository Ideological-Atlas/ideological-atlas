import re
import time
import unicodedata
from typing import Any

from app.core.security import hash_password
from app.db.client import table
from app.db.keys import (
    email_lookup_key,
    new_uuid,
    reset_lookup_key,
    unverified_status_key,
    user_key,
    username_lookup_key,
    verification_lookup_key,
)

PUBLIC_FIELDS = (
    "uuid",
    "username",
    "email",
    "first_name",
    "last_name",
    "is_verified",
    "is_active",
    "is_superuser",
    "preferred_language",
    "auth_provider",
    "bio",
    "appearance",
    "is_public",
    "atlas_onboarding_completed",
    "created",
    "modified",
)


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime())


def to_me(user: dict[str, Any]) -> dict[str, Any]:
    return {field: user.get(field) for field in PUBLIC_FIELDS}


def to_simple_user(user: dict[str, Any]) -> dict[str, Any]:
    return {
        "uuid": user.get("uuid"),
        "username": user.get("username"),
        "bio": user.get("bio"),
        "appearance": user.get("appearance", "auto"),
        "is_public": bool(user.get("is_public", False)),
    }


def to_public_user(user: dict[str, Any]) -> dict[str, Any]:
    return {
        "uuid": user.get("uuid"),
        "username": user.get("username"),
        "bio": user.get("bio"),
        "is_public": bool(user.get("is_public", False)),
    }


def _normalize_username_part(value: str) -> str:
    ascii_value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]", "", ascii_value.lower())


def _username_parts(email: str, first_name: str, last_name: str, auth_provider: str) -> list[str]:
    if auth_provider == "google" and (first_name.strip() or last_name.strip()):
        source_parts = [first_name, last_name]
    else:
        local_part = email.partition("@")[0].split("+", 1)[0]
        source_parts = re.split(r"[._-]+", local_part)

    return [part for part in (_normalize_username_part(value) for value in source_parts) if part]


def _username_candidates(
    email: str, first_name: str, last_name: str, auth_provider: str
) -> list[str]:
    parts = _username_parts(email, first_name, last_name, auth_provider)
    if not parts:
        return ["user"]

    candidates = ["".join(parts)]
    if len(parts) > 1:
        candidates.extend((f"{parts[0][0]}{parts[-1]}", parts[0], parts[-1]))
    return list(dict.fromkeys(candidates))


def generate_unique_username(
    email: str, first_name: str = "", last_name: str = "", auth_provider: str = "internal"
) -> str:
    candidates = _username_candidates(email, first_name, last_name, auth_provider)
    for candidate in candidates:
        if not get_by_username(candidate):
            return candidate

    base = candidates[0]
    suffix = 2
    while True:
        candidate = f"{base}{suffix}"
        if not get_by_username(candidate):
            return candidate
        suffix += 1


def get_by_uuid(user_uuid: str) -> dict[str, Any] | None:
    return table().get(**user_key(user_uuid))


def get_by_email(email: str) -> dict[str, Any] | None:
    lookup = table().get(**email_lookup_key(email))
    if not lookup:
        return None
    return get_by_uuid(lookup["user_uuid"])


def get_by_username(username: str) -> dict[str, Any] | None:
    lookup = table().get(**username_lookup_key(username))
    if not lookup:
        return None
    return get_by_uuid(lookup["user_uuid"])


def get_by_verification_token(token: str) -> dict[str, Any] | None:
    lookup = table().get(**verification_lookup_key(token))
    if not lookup:
        return None
    return get_by_uuid(lookup["user_uuid"])


def get_by_reset_token(token: str) -> dict[str, Any] | None:
    lookup = table().get(**reset_lookup_key(token))
    if not lookup:
        return None
    return get_by_uuid(lookup["user_uuid"])


def create_user(
    email: str,
    password: str | None,
    username: str | None = None,
    *,
    is_verified: bool = False,
    auth_provider: str = "internal",
    first_name: str = "",
    last_name: str = "",
    preferred_language: str = "es",
    is_superuser: bool = False,
    is_active: bool = True,
) -> dict[str, Any]:
    user_uuid = new_uuid()
    identifier = username or generate_unique_username(
        email=email,
        first_name=first_name,
        last_name=last_name,
        auth_provider=auth_provider,
    )
    created = _now()
    verification_uuid = None if is_verified else new_uuid()

    item: dict[str, Any] = {
        "uuid": user_uuid,
        "username": identifier,
        "email": email.strip().lower(),
        "password_hash": hash_password(password) if password else None,
        "first_name": first_name,
        "last_name": last_name,
        "is_verified": is_verified,
        "is_active": is_active,
        "is_superuser": is_superuser,
        "preferred_language": preferred_language,
        "auth_provider": auth_provider,
        "bio": None,
        "appearance": "auto",
        "is_public": False,
        "atlas_onboarding_completed": False,
        "verification_uuid": verification_uuid,
        "reset_password_uuid": None,
        "created": created,
        "modified": created,
    }

    key = user_key(user_uuid)
    item.update(key)
    table().put(item)

    lookup = email_lookup_key(item["email"])
    table().put({**lookup, "user_uuid": user_uuid})

    username_key = username_lookup_key(identifier)
    table().put({**username_key, "user_uuid": user_uuid})

    if verification_uuid:
        token_key = verification_lookup_key(verification_uuid)
        table().put({**token_key, "user_uuid": user_uuid})
        status_key = unverified_status_key(created, user_uuid)
        table().put({**status_key, "user_uuid": user_uuid})

    return item


def update_user(user_uuid: str, values: dict[str, Any]) -> dict[str, Any]:
    payload = {key: value for key, value in values.items() if value is not None}
    payload["modified"] = _now()
    return table().update(**user_key(user_uuid), values=payload)


def change_username(user_uuid: str, new_username: str) -> dict[str, Any]:
    user = get_by_uuid(user_uuid)
    if not user or user.get("username") == new_username:
        return user or {}

    old_key = username_lookup_key(user.get("username", ""))
    if old_key:
        table().delete(**old_key)

    table().update(**user_key(user_uuid), values={"username": new_username, "modified": _now()})
    new_key = username_lookup_key(new_username)
    table().put({**new_key, "user_uuid": user_uuid})
    return get_by_uuid(user_uuid) or {}


def set_password(user_uuid: str, password: str) -> dict[str, Any]:
    return table().update(
        **user_key(user_uuid),
        values={"password_hash": hash_password(password), "modified": _now()},
    )


def verify_user(user_uuid: str) -> dict[str, Any]:
    user = get_by_uuid(user_uuid)
    if not user:
        return {}

    token = user.get("verification_uuid")
    if token:
        table().delete(**verification_lookup_key(token))

    table().delete(**unverified_status_key(user.get("created", ""), user_uuid))

    return table().update(
        **user_key(user_uuid),
        values={
            "is_verified": True,
            "verification_uuid": None,
            "modified": _now(),
        },
    )


def initiate_password_reset(user_uuid: str, ttl_seconds: int) -> str:
    token = new_uuid()
    expires_at = int(time.time()) + ttl_seconds
    table().update(
        **user_key(user_uuid),
        values={"reset_password_uuid": token, "modified": _now()},
    )
    key = reset_lookup_key(token)
    table().put({**key, "user_uuid": user_uuid, "expires_at": expires_at, "ttl": expires_at})
    return token


def clear_password_reset(user_uuid: str, token: str | None = None) -> None:
    user = get_by_uuid(user_uuid)
    if not user:
        return

    active_token = token or user.get("reset_password_uuid")
    if active_token:
        table().delete(**reset_lookup_key(active_token))

    table().update(**user_key(user_uuid), values={"reset_password_uuid": None, "modified": _now()})


def delete_user(user_uuid: str) -> dict[str, Any] | None:
    user = get_by_uuid(user_uuid)
    if not user:
        return None

    lookups = [
        email_lookup_key(user.get("email", "")),
        username_lookup_key(user.get("username", "")),
        unverified_status_key(user.get("created", ""), user_uuid),
    ]
    if user.get("verification_uuid"):
        lookups.append(verification_lookup_key(user["verification_uuid"]))
    if user.get("reset_password_uuid"):
        lookups.append(reset_lookup_key(user["reset_password_uuid"]))

    table().batch_delete(lookups)

    items = table().query_all(pk=f"USER#{user_uuid}")
    keys = [{"pk": item["pk"], "sk": item["sk"]} for item in items]
    if keys:
        table().batch_delete(keys)

    return user


def list_unverified_created_on(day: str) -> list[dict[str, Any]]:
    items = table().query_all(pk="STATUS#UNVERIFIED", sk_prefix=day)
    users: list[dict[str, Any]] = []
    for item in items:
        user = get_by_uuid(item["user_uuid"])
        if user and not user.get("is_verified"):
            users.append(user)
    return users


def list_unverified_before(cutoff_date: str) -> list[dict[str, Any]]:
    items = table().query_all(pk="STATUS#UNVERIFIED")
    users: list[dict[str, Any]] = []
    for item in items:
        created = item.get("created") or item["sk"].split("#")[0]
        if created[:10] <= cutoff_date:
            user = get_by_uuid(item["user_uuid"])
            if user and not user.get("is_verified"):
                users.append(user)
    return users
