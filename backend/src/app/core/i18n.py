from dataclasses import dataclass

DEFAULT_LANGUAGE = "es"
SUPPORTED_LANGUAGES = ("es", "en")

MESSAGES: dict[str, dict[str, str]] = {
    "invalid_credentials": {
        "es": "No se pudo iniciar sesión con las credenciales proporcionadas.",
        "en": "No active account found with the given credentials.",
    },
    "account_disabled": {
        "es": "La cuenta de usuario está deshabilitada.",
        "en": "User account is disabled.",
    },
    "account_locked": {
        "es": "Demasiados intentos fallidos. Vuelve a intentarlo más tarde.",
        "en": "Too many failed attempts. Try again later.",
    },
    "user_already_verified": {
        "es": "El usuario ya está verificado.",
        "en": "User already verified.",
    },
    "not_found": {"es": "No encontrado.", "en": "Not found."},
    "axis_not_found": {"es": "Eje no encontrado.", "en": "Axis not found."},
    "conditioner_not_found": {
        "es": "Condicionador no encontrado.",
        "en": "Conditioner not found.",
    },
    "ideology_not_found": {
        "es": "Ideología no encontrada.",
        "en": "Ideology not found.",
    },
    "completed_answer_not_found": {
        "es": "Respuesta completada no encontrada.",
        "en": "Completed answer not found.",
    },
    "verification_sent": {
        "es": "Si el correo existe, se ha enviado un enlace de restablecimiento.",
        "en": "If the email exists, a password reset link has been sent.",
    },
    "password_reset_done": {
        "es": "La contraseña se ha restablecido correctamente.",
        "en": "Password has been reset successfully.",
    },
    "anonymous_source_required": {
        "es": "Los usuarios anónimos deben indicar 'source_answer_uuid' o iniciar sesión.",
        "en": (
            "Anonymous users must provide 'source_answer_uuid' "
            "or be logged in to calculate affinity."
        ),
    },
    "anonymous_answers_required": {
        "es": "Los usuarios anónimos deben enviar los datos de 'axis' y 'conditioners'.",
        "en": "Anonymous users must provide 'axis' and 'conditioners' data.",
    },
    "source_answer_not_found": {
        "es": "Respuesta de origen no encontrada.",
        "en": "Source Completed Answer not found.",
    },
    "token_invalid": {
        "es": "El token no es válido o ha caducado.",
        "en": "Token is invalid or expired.",
    },
    "token_not_valid": {
        "es": "El token no es válido o ha caducado.",
        "en": "Given token not valid for any token type.",
    },
    "not_authenticated": {
        "es": "Las credenciales de autenticación no se han proporcionado.",
        "en": "Authentication credentials were not provided.",
    },
    "verify_required": {
        "es": "Debes verificar tu cuenta para continuar.",
        "en": "You must verify your account to continue.",
    },
    "email_exists": {
        "es": "Ya existe un usuario con ese correo.",
        "en": "A user with that email already exists.",
    },
    "forbidden": {"es": "No tienes permiso.", "en": "You do not have permission."},
    "invalid_google_token": {
        "es": "Token de Google no válido.",
        "en": "Invalid Google Token.",
    },
    "password_unset": {
        "es": "El usuario no tiene contraseña establecida.",
        "en": "User has no password set.",
    },
}


@dataclass(frozen=True)
class Language:
    code: str

    def text(self, key: str) -> str:
        entry = MESSAGES.get(key)
        if not entry:
            return key
        return entry.get(self.code) or entry[DEFAULT_LANGUAGE]


def resolve_language(accept_language: str | None) -> Language:
    if not accept_language:
        return Language(DEFAULT_LANGUAGE)

    for chunk in accept_language.split(","):
        tag = chunk.split(";")[0].strip().lower()
        if not tag:
            continue
        base = tag.split("-")[0]
        if base in SUPPORTED_LANGUAGES:
            return Language(base)

    return Language(DEFAULT_LANGUAGE)
