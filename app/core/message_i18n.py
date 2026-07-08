"""
app/core/i18n.py — Centralized response message translations.

Usage:
    from app.core.i18n import t

    message = t("basins.list_success")   # returns the message in the configured locale

The locale is read from the APP_LOCALE environment variable.
Falls back to "en" if the variable is not set or the locale is unsupported.
"""
import os

# ---------------------------------------------------------------------------
# Message catalogue
# ---------------------------------------------------------------------------
_messages: dict[str, dict[str, str]] = {
    "en": {
        # Basins
        "basins.list_success":   "Basins retrieved successfully.",
        "basins.detail_success": "Basin details retrieved successfully.",
        "basins.created":        "Basin created successfully.",
        "basins.updated":        "Basin updated successfully.",
        "basins.deleted":        "Basin deleted successfully.",
        "basins.not_found":      "Basin not found.",

        # Projects
        "projects.list_success":   "Projects retrieved successfully.",
        "projects.detail_success": "Project details retrieved successfully.",
        "projects.created":        "Project created successfully.",
        "projects.updated":        "Project updated successfully.",
        "projects.deleted":        "Project deleted successfully.",
        "projects.not_found":      "Project not found.",

        # Calibration
        "projects.calibration.created": "Calibration created successfully.",
        "projects.calibration.list":    "Calibrations retrieved successfully.",

        # Datasets
        "datasets.list_success":   "Datasets retrieved successfully.",
        "datasets.detail_success": "Dataset details retrieved successfully.",
        "datasets.created":        "Dataset created successfully.",
        "datasets.updated":        "Dataset updated successfully.",
        "datasets.deleted":        "Dataset deleted successfully.",
        "datasets.not_found":      "Dataset not found.",

        # Generic / shared
        "general.success":       "Operation completed successfully.",
        "general.not_found":     "The requested resource was not found.",
        "general.forbidden":     "You do not have permission to perform this action.",
        "general.unauthorized":  "Authentication is required.",
        "general.bad_request":   "Invalid request. Please check your input.",
        "general.server_error":  "An unexpected error occurred. Please try again later.",
        "general.validation":    "Validation failed. Please check your request parameters.",
    },
    "id": {
        # Basins
        "basins.list_success":   "Data basin berhasil diambil.",
        "basins.detail_success": "Detail basin berhasil diambil.",
        "basins.created":        "Basin berhasil dibuat.",
        "basins.updated":        "Basin berhasil diperbarui.",
        "basins.deleted":        "Basin berhasil dihapus.",
        "basins.not_found":      "Basin tidak ditemukan.",

        # Projects
        "projects.list_success":   "Project berhasil diambil.",
        "projects.detail_success": "Detail project berhasil diambil.",
        "projects.created":        "Project berhasil dibuat.",
        "projects.updated":        "Project berhasil diperbarui.",
        "projects.deleted":        "Project berhasil dihapus.",
        "projects.not_found":      "Project tidak ditemukan.",

        # Calibration
        "projects.calibration.created": "Kalibrasi berhasil dibuat.",
        "projects.calibration.list":    "Kalibrasi berhasil diambil.",

        # Datasets
        "datasets.list_success":   "Dataset berhasil diambil.",
        "datasets.detail_success": "Detail dataset berhasil diambil.",
        "datasets.created":        "Dataset berhasil dibuat.",
        "datasets.updated":        "Dataset berhasil diperbarui.",
        "datasets.deleted":        "Dataset berhasil dihapus.",
        "datasets.not_found":      "Dataset tidak ditemukan.",

        # Generic / shared
        "general.success":       "Operasi berhasil diselesaikan.",
        "general.not_found":     "Sumber daya yang diminta tidak ditemukan.",
        "general.forbidden":     "Anda tidak memiliki izin untuk melakukan tindakan ini.",
        "general.unauthorized":  "Autentikasi diperlukan.",
        "general.bad_request":   "Permintaan tidak valid. Silakan periksa input Anda.",
        "general.server_error":  "Terjadi kesalahan yang tidak terduga. Silakan coba lagi nanti.",
        "general.validation":    "Validasi gagal. Silakan periksa parameter permintaan Anda.",
    },
}

# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

# Supported locales — validated at startup to fail fast on misconfiguration
_SUPPORTED_LOCALES = set(_messages.keys())
_DEFAULT_LOCALE = "en"

def _resolve_locale() -> str:
    """Read APP_LOCALE from the environment and fall back to the default."""
    locale = os.getenv("APP_LOCALE", _DEFAULT_LOCALE).strip().lower()
    if locale not in _SUPPORTED_LOCALES:
        return _DEFAULT_LOCALE
    return locale

# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def message(key: str) -> str:
    """
    Translate a message key into the configured locale.

    Args:
        key: A dot-separated message key, e.g. "basins.list_success".

    Returns:
        The translated string. Falls back to the English value if the key is
        missing in the current locale, then to the key itself as a last resort.
    """
    locale = _resolve_locale()
    locale_messages = _messages.get(locale, {})

    # Primary lookup in the resolved locale
    if key in locale_messages:
        return locale_messages[key]

    # Fallback: try English if we're not already using it
    if locale != _DEFAULT_LOCALE and key in _messages[_DEFAULT_LOCALE]:
        return _messages[_DEFAULT_LOCALE][key]

    # Last resort: return the raw key so missing translations are obvious
    return key
