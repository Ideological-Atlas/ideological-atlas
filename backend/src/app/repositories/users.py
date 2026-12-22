import re
import time
import unicodedata
from typing import Any

from app.core.security import hash_password
from app.db.client import normalize_numbers, table
from app.db.keys import (
    answer_hash_lookup_key,
    email_lookup_key,
    new_uuid,
    reset_lookup_key,
    unverified_status_key,
    user_gsi,
    user_key,
    username_lookup_key,
    verification_lookup_key,
)

# A used verification link keeps answering "already verified" for this long.
USED_VERIFICATION_TTL_SECONDS = 90 * 86400
CREATE_ATTEMPTS = 5
NULLABLE_FIELDS = {"bio", "first_name", "last_name"}
USERNAME_PATTERN = re.compile(r"^[\w.+-]{1,150}$")


class EmailTakenError(Exception):
    pass


class UsernameTakenError(Exception):
    pass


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
    return {
        **{field: user.get(field) for field in PUBLIC_FIELDS},
        "has_password": bool(user.get("password_hash")),
    }


def to_admin_user(user: dict[str, Any]) -> dict[str, Any]:
    return {
        "uuid": user["uuid"],
        "email": user.get("email"),
        "username": user.get("username"),
        "is_verified": bool(user.get("is_verified")),
        "is_staff": bool(user.get("is_superuser")),
        "is_active": bool(user.get("is_active", True)),
        "date_joined": user.get("created"),
    }


def is_valid_username(username: str) -> bool:
    """Usernames share the login field with emails, so they cannot contain an @."""
    return bool(USERNAME_PATTERN.match(username))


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
        if username_available(candidate):
            return candidate

    base = candidates[0]
    suffix = 2
    while True:
        candidate = f"{base}{suffix}"
        if username_available(candidate):
            return candidate
        suffix += 1


def _lookup_user_uuid(key: dict[str, str]) -> str | None:
    """User behind a lookup item, releasing it first when that user is gone."""
    lookup = table().get(**key)
    if not lookup:
        return None
    if get_by_uuid(lookup["user_uuid"]):
        return str(lookup["user_uuid"])
    table().delete_owned(key, "user_uuid", lookup["user_uuid"])
    return None


def _claim(key: dict[str, str], user_uuid: str) -> dict[str, Any]:
    """Transaction step that takes a lookup only while nobody else owns it."""
    return {
        "Put": {
            "Item": {**key, "user_uuid": user_uuid},
            "ConditionExpression": "attribute_not_exists(pk)",
        }
    }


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


def username_available(username: str) -> bool:
    return _lookup_user_uuid(username_lookup_key(username)) is None


def get_by_verification_token(token: str) -> dict[str, Any] | None:
    lookup = table().get(**verification_lookup_key(token))
    if not lookup:
        return None
    return get_by_uuid(lookup["user_uuid"])


def get_by_reset_token(token: str) -> dict[str, Any] | None:
    """User behind a reset link that has neither expired nor been replaced."""
    lookup = table().get(**reset_lookup_key(token))
    if not lookup or int(lookup.get("expires_at") or 0) < int(time.time()):
        return None
    user = get_by_uuid(lookup["user_uuid"])
    return user if user and user.get("reset_password_uuid") == token else None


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
    """Create an account together with the lookups that make its email and username unique.

    Everything goes in one transaction: two simultaneous sign-ups, or a chosen
    username that belongs to somebody else, can never take over a lookup.
    """
    user_uuid = new_uuid()
    created = _now()
    verification_uuid = None if is_verified else new_uuid()

    item: dict[str, Any] = {
        "uuid": user_uuid,
        "username": username,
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
        "token_version": 0,
        "created": created,
        "modified": created,
        **user_key(user_uuid),
        **user_gsi(created, user_uuid),
    }

    extra: list[dict[str, Any]] = []
    if verification_uuid:
        extra = [
            {"Put": {"Item": {**key, "user_uuid": user_uuid}}}
            for key in (
                verification_lookup_key(verification_uuid),
                unverified_status_key(created, user_uuid),
            )
        ]

    for _ in range(CREATE_ATTEMPTS):
        if _lookup_user_uuid(email_lookup_key(item["email"])):
            raise EmailTakenError(item["email"])
        if username:
            if not username_available(username):
                raise UsernameTakenError(username)
        else:
            item["username"] = generate_unique_username(
                email=email,
                first_name=first_name,
                last_name=last_name,
                auth_provider=auth_provider,
            )
        if table().transact(
            [
                {"Put": {"Item": item}},
                _claim(email_lookup_key(item["email"]), user_uuid),
                _claim(username_lookup_key(item["username"]), user_uuid),
                *extra,
            ]
        ):
            return item

    raise UsernameTakenError(item["username"])


def update_user(user_uuid: str, values: dict[str, Any]) -> dict[str, Any]:
    payload = {
        key: value for key, value in values.items() if value is not None or key in NULLABLE_FIELDS
    }
    payload["modified"] = _now()
    return table().update(**user_key(user_uuid), values=payload)


def change_username(user_uuid: str, new_username: str) -> dict[str, Any]:
    user = get_by_uuid(user_uuid)
    if not user or user.get("username") == new_username:
        return user or {}

    old_key = username_lookup_key(user.get("username") or "")
    new_key = username_lookup_key(new_username)
    if old_key != new_key and not username_available(new_username):
        raise UsernameTakenError(new_username)

    operations: list[dict[str, Any]] = [
        {
            "Update": {
                "Key": user_key(user_uuid),
                "UpdateExpression": "SET username = :username, #modified = :now",
                "ExpressionAttributeNames": {"#modified": "modified"},
                "ExpressionAttributeValues": {":username": new_username, ":now": _now()},
            }
        }
    ]
    if old_key != new_key:
        operations.append(_claim(new_key, user_uuid))
    if not table().transact(operations):
        raise UsernameTakenError(new_username)
    if old_key != new_key:
        table().delete_owned(old_key, "user_uuid", user_uuid)
    return get_by_uuid(user_uuid) or {}


def set_password(user_uuid: str, password: str | None) -> dict[str, Any]:
    """Change the password and invalidate every session opened with the previous one."""
    response = table().table.update_item(
        Key=user_key(user_uuid),
        UpdateExpression="SET password_hash = :hash, #modified = :now ADD token_version :one",
        ExpressionAttributeNames={"#modified": "modified"},
        ExpressionAttributeValues={
            ":hash": hash_password(password) if password else None,
            ":now": _now(),
            ":one": 1,
        },
        ReturnValues="ALL_NEW",
    )
    return dict(normalize_numbers(response["Attributes"]))


def adopt_with_google(user: dict[str, Any]) -> dict[str, Any]:
    """Hand an unverified account over to whoever proved to own its email.

    Anybody can sign up with somebody else's address. The password chosen then
    stops working, and so do the sessions opened with it.
    """
    verify_user(user["uuid"])
    if user.get("password_hash"):
        set_password(user["uuid"], None)
    return table().update(
        **user_key(user["uuid"]), values={"auth_provider": "google", "modified": _now()}
    )


def verify_user(user_uuid: str) -> dict[str, Any]:
    user = get_by_uuid(user_uuid)
    if not user:
        return {}

    token = user.get("verification_uuid")
    if token:
        # Kept for a while so that opening the link twice is not reported as an error.
        table().update(
            **verification_lookup_key(token),
            values={
                "user_uuid": user_uuid,
                "ttl": int(time.time()) + USED_VERIFICATION_TTL_SECONDS,
            },
        )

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
    """Issue a reset token. The previous one stops working at this point."""
    user = get_by_uuid(user_uuid) or {}
    if user.get("reset_password_uuid"):
        table().delete(**reset_lookup_key(user["reset_password_uuid"]))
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

    # Shared results are public links: they go first, while the account can still be found.
    for answer in table().query_all(pk=f"USER#{user_uuid}#ANSWERS", index_name="GSI1"):
        if answer.get("answer_hash"):
            table().delete_owned(
                answer_hash_lookup_key(answer["answer_hash"]), "answer_uuid", answer["uuid"]
            )
        table().delete(pk=answer["pk"], sk=answer["sk"])

    for key in (
        email_lookup_key(user.get("email") or ""),
        username_lookup_key(user.get("username") or ""),
    ):
        table().delete_owned(key, "user_uuid", user_uuid)

    lookups = [unverified_status_key(user.get("created", ""), user_uuid)]
    if user.get("verification_uuid"):
        lookups.append(verification_lookup_key(user["verification_uuid"]))
    if user.get("reset_password_uuid"):
        lookups.append(reset_lookup_key(user["reset_password_uuid"]))

    table().batch_delete(lookups)

    items = table().query_all(pk=f"USER#{user_uuid}")
    table().batch_delete(
        [{"pk": item["pk"], "sk": item["sk"]} for item in items if item["sk"] != "META"]
    )
    table().delete(**user_key(user_uuid))

    return user


def index_user(user: dict[str, Any]) -> None:
    """Add the listing index to an account created before it existed."""
    if not user.get("gsi1pk"):
        table().update(
            **user_key(user["uuid"]), values=user_gsi(user.get("created") or "", user["uuid"])
        )


def list_users(
    search: str = "", limit: int = 25, cursor: str | None = None
) -> tuple[list[dict[str, Any]], str | None]:
    """Page of accounts, newest first. The cursor is the index key of the last one."""
    needle = search.strip().lower()
    start_key = None
    if cursor:
        user_uuid = cursor.rpartition("#")[2]
        start_key = {**user_key(user_uuid), **user_gsi(cursor.rpartition("#")[0], user_uuid)}

    found: list[dict[str, Any]] = []
    while True:
        response = table().query(
            pk="USERS",
            index_name="GSI1",
            scan_forward=False,
            limit=200 if needle else limit + 1 - len(found),
            exclusive_start_key=start_key,
        )
        for user in response.get("Items", []):
            haystack = f"{user.get('email')} {user.get('username')}".lower()
            if needle and needle not in haystack:
                continue
            if len(found) == limit:
                return found, str(found[-1]["gsi1sk"])
            found.append(user)
        start_key = response.get("LastEvaluatedKey")
        if not start_key:
            return found, None


def list_all_users() -> list[dict[str, Any]]:
    return table().query_all(pk="USERS", index_name="GSI1")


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
