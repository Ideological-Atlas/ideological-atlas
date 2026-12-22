import hashlib
import re
import uuid as uuid_module

HEX_PATTERN = re.compile(r"^[0-9a-fA-F]{32}$")

CONTENT_VERSION_PK = "CONTENT"
CONTENT_VERSION_SK = "VERSION"


def normalize_uuid(value: str | None) -> str | None:
    if not value:
        return None
    candidate = str(value).strip().lower()
    if HEX_PATTERN.match(candidate):
        return candidate
    try:
        return uuid_module.UUID(candidate).hex
    except (ValueError, AttributeError, TypeError):
        return None


def new_uuid() -> str:
    return uuid_module.uuid4().hex


def content_version_key() -> dict[str, str]:
    return {"pk": CONTENT_VERSION_PK, "sk": CONTENT_VERSION_SK}


def complexity_key(complexity_uuid: str) -> dict[str, str]:
    return {"pk": f"COMPLEXITY#{complexity_uuid}", "sk": "META"}


def section_key(section_uuid: str) -> dict[str, str]:
    return {"pk": f"SECTION#{section_uuid}", "sk": "META"}


def axis_key(axis_uuid: str) -> dict[str, str]:
    return {"pk": f"AXIS#{axis_uuid}", "sk": "META"}


def conditioner_key(conditioner_uuid: str) -> dict[str, str]:
    return {"pk": f"CONDITIONER#{conditioner_uuid}", "sk": "META"}


def conditioner_rule_key(conditioner_uuid: str, rule_uuid: str) -> dict[str, str]:
    return {"pk": f"CONDITIONER#{conditioner_uuid}", "sk": f"RULE#{rule_uuid}"}


def ideology_key(ideology_uuid: str) -> dict[str, str]:
    return {"pk": f"IDEOLOGY#{ideology_uuid}", "sk": "META"}


def ideology_axis_definition_key(ideology_uuid: str, axis_uuid: str) -> dict[str, str]:
    return {"pk": f"IDEOLOGY#{ideology_uuid}", "sk": f"AXISDEF#{axis_uuid}"}


def ideology_conditioner_definition_key(
    ideology_uuid: str, conditioner_uuid: str
) -> dict[str, str]:
    return {"pk": f"IDEOLOGY#{ideology_uuid}", "sk": f"CONDDEF#{conditioner_uuid}"}


def ideology_association_key(ideology_uuid: str, association_uuid: str) -> dict[str, str]:
    return {"pk": f"IDEOLOGY#{ideology_uuid}", "sk": f"ASSOC#{association_uuid}"}


def entity_relation_key(relation_uuid: str) -> dict[str, str]:
    return {"pk": "CONTENT#RELATION", "sk": f"RELATION#{relation_uuid}"}


def justification_key(profile_uuid: str, section_uuid: str) -> dict[str, str]:
    """Detailed position justifications live outside the profile item.

    A full profile with long bilingual texts does not fit in DynamoDB's 400 KB
    item limit, so each section is stored as its own item and read on demand.
    """
    return {
        "pk": f"JUSTIFICATION#{profile_uuid}",
        "sk": f"SECTION#{section_uuid}",
    }


def tag_key(tag_uuid: str) -> dict[str, str]:
    return {"pk": f"TAG#{tag_uuid}", "sk": "META"}


def religion_key(religion_uuid: str) -> dict[str, str]:
    return {"pk": f"RELIGION#{religion_uuid}", "sk": "META"}


def country_key(country_id: int) -> dict[str, str]:
    return {"pk": f"COUNTRY#{country_id}", "sk": "META"}


def region_key(region_id: int) -> dict[str, str]:
    return {"pk": f"REGION#{region_id}", "sk": "META"}


def user_key(user_uuid: str) -> dict[str, str]:
    return {"pk": f"USER#{user_uuid}", "sk": "META"}


def axis_answer_key(user_uuid: str, axis_uuid: str) -> dict[str, str]:
    return {"pk": f"USER#{user_uuid}", "sk": f"AXISANSWER#{axis_uuid}"}


def conditioner_answer_key(user_uuid: str, conditioner_uuid: str) -> dict[str, str]:
    return {"pk": f"USER#{user_uuid}", "sk": f"CONDANSWER#{conditioner_uuid}"}


def completed_answer_key(answer_uuid: str) -> dict[str, str]:
    return {"pk": f"ANSWER#{answer_uuid}", "sk": "META"}


def email_lookup_key(email: str) -> dict[str, str]:
    return {"pk": f"LOOKUP#EMAIL#{email.strip().lower()}", "sk": "USER"}


def username_lookup_key(username: str) -> dict[str, str]:
    return {"pk": f"LOOKUP#USERNAME#{username.strip().lower()}", "sk": "USER"}


def verification_lookup_key(token: str) -> dict[str, str]:
    return {"pk": f"LOOKUP#VERIFY#{token}", "sk": "USER"}


def reset_lookup_key(token: str) -> dict[str, str]:
    return {"pk": f"LOOKUP#RESET#{token}", "sk": "USER"}


def answer_hash_lookup_key(answer_hash: str) -> dict[str, str]:
    return {"pk": f"LOOKUP#ANSWERHASH#{answer_hash}", "sk": "ANSWER"}


def unverified_status_key(created: str, user_uuid: str) -> dict[str, str]:
    return {"pk": "STATUS#UNVERIFIED", "sk": f"{created}#{user_uuid}"}


def user_gsi(created: str, user_uuid: str) -> dict[str, str]:
    """Index entry that lets the admin list users by date without scanning the table."""
    return gsi1("USERS", f"{created}#{user_uuid}")


def event_key(day: str, name: str) -> dict[str, str]:
    return {"pk": "EVENTS", "sk": f"{day}#{name}"}


def lockout_key(identifier: str) -> dict[str, str]:
    digest = hashlib.sha256(identifier.strip().lower().encode("utf-8")).hexdigest()
    return {"pk": f"LOCKOUT#{digest}", "sk": "META"}


def audit_key(timestamp: str, entity: str, entity_uuid: str) -> dict[str, str]:
    return {"pk": "AUDIT#LOG", "sk": f"{timestamp}#{entity}#{entity_uuid}"}


def gsi1(pk: str, sk: str) -> dict[str, str]:
    return {"gsi1pk": pk, "gsi1sk": sk}


def content_gsi(entity: str, order: str) -> dict[str, str]:
    return gsi1(f"CONTENT#{entity}", order)
