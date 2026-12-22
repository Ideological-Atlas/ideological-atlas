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
    "username_taken": {
        "es": "Ese nombre de usuario ya está en uso.",
        "en": "That username is already taken.",
    },
    "username_invalid": {
        "es": "Usa entre 1 y 150 letras, números, puntos, guiones o signos +.",
        "en": "Use 1 to 150 letters, numbers, dots, hyphens, underscores or + signs.",
    },
    "current_password_required": {
        "es": "Indica tu contraseña actual.",
        "en": "Enter your current password.",
    },
    "current_password_wrong": {
        "es": "La contraseña no es correcta.",
        "en": "The password is not correct.",
    },
    "confirm_username": {
        "es": "Escribe tu nombre de usuario para confirmar.",
        "en": "Type your username to confirm.",
    },
    "superuser_protected": {
        "es": "Las cuentas de administración no se pueden borrar ni desactivar desde aquí.",
        "en": "Administrator accounts cannot be deleted or disabled from here.",
    },
    "audit_not_revertible": {
        "es": "Ese cambio no guarda el estado anterior y no se puede revertir.",
        "en": "That change has no previous state and cannot be reverted.",
    },
    "export_too_large": {
        "es": "El catálogo es demasiado grande para descargarlo. Usa «make export-production».",
        "en": "The catalogue is too large to download. Use `make export-production`.",
    },
    "audit_changed_later": {
        "es": "Ese contenido ha cambiado después. Deshaz antes el cambio más reciente.",
        "en": "That content has changed since. Undo the most recent change first.",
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
