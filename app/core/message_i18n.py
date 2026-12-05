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
        "basins.summary_success": "Basin summary retrieved successfully.",
        "basins.created":        "Basin created successfully.",
        "basins.updated":        "Basin updated successfully.",
        "basins.deleted":        "Basin deleted successfully.",
        "basins.not_found":      "Basin not found.",

        # Projects
        "projects.list_success":   "Projects retrieved successfully.",
        "projects.detail_success": "Project details retrieved successfully.",
        "projects.summary_success": "Project summary retrieved successfully.",
        "projects.created":        "Project created successfully.",
        "projects.updated":        "Project updated successfully.",
        "projects.deleted":        "Project deleted successfully.",
        "projects.not_found":      "Project not found.",
        "projects.parent_not_found":       "Parent project not found.",
        "projects.dataset_basin_mismatch": "Dataset does not belong to the selected basin.",
        "projects.dataset_resolution_mismatch": "A monthly dataset has no biweekly data; use a daily or biweekly dataset for a biweekly project.",
        "projects.edit_locked":             "Project can only be edited while it is draft, waiting for its dataset or failed.",
        "projects.delete_locked":           "Project cannot be deleted while it or one of its scenarios is running.",
        "projects.parent_cycle":            "A project cannot be its own parent or the parent of one of its parents.",
        "projects.scenario_parent_required": "A scenario project needs a parent project.",
        "projects.soil_moisture_above_capacity": "initialSoilMoisture must be less than or equal to soilMoistureCapacity.",

        # Calibration
        "projects.calibration.created": "Calibration created successfully.",
        "projects.calibration.list":    "Calibrations retrieved successfully.",
        "projects.calibration.not_found":     "Calibration not found.",
        "projects.calibration.no_change":     "At least one parameter must differ from the current project parameters.",
        "projects.calibration.not_completed": "Calibration simulation is not completed yet.",

        # Reports
        "reports.list_success":   "Reports retrieved successfully.",
        "reports.created":        "Report generated successfully.",
        "reports.deleted":        "Report deleted successfully.",
        "reports.not_found":      "Report not found.",
        "reports.expired":        "Report has expired. Generate it again.",

        # Simulations
        "simulations.enqueued":    "Simulation process enqueued successfully.",
        "simulations.not_found":         "Simulation not found.",
        "simulations.no_baseline":       "Project has no completed baseline simulation yet.",
        "simulations.discharge_success": "Simulation discharges retrieved successfully.",
        "simulations.comparison_success":  "Simulation comparison retrieved successfully.",
        "simulations.no_calibration":      "Calibration has no completed simulation for this project.",
        "simulations.not_completed":       "Only completed simulations can be compared.",
        "simulations.resolution_mismatch": "Simulations with different resolutions cannot be compared.",
        "simulations.project_basin_mismatch":   "Compared projects must use the same basin.",
        "simulations.basin_mismatch":           "Compared simulations must use the same basin.",
        "simulations.dataset_mismatch":         "Compared simulations must use the same dataset.",
        "simulations.single_method":        "Project only has 1 method, nothing to compare.",
        "simulations.no_method_simulation": "Project has no completed simulation for method",

        # Datasets
        "datasets.list_success":   "Datasets retrieved successfully.",
        "datasets.detail_success": "Dataset details retrieved successfully.",
        "datasets.summary_success": "Dataset summary retrieved successfully.",
        "datasets.created":        "Dataset created successfully.",
        "datasets.updated":        "Dataset updated successfully.",
        "datasets.deleted":        "Dataset deleted successfully.",
        "datasets.not_found":      "Dataset not found.",
        "datasets.timeseries_not_found": "Timeseries row not found.",
        "datasets.timeseries_deleted": "Timeseries row deleted successfully.",
        "datasets.duplicated": "Dataset duplicated successfully.",
        "datasets.validated": "Dataset validated successfully; it is now valid.",
        "datasets.validated_queued": "Dataset validated successfully; it is queued for normalization.",
        "datasets.normalize_automatic": "Automatic-mode datasets are normalized by the scheduler; validate the dataset to queue it.",
        "datasets.normalize_not_valid": "Dataset must be valid to normalize; current status: {status}.",
        "datasets.validate_incomplete": "Dataset is incomplete: {missing} missing and {invalid} invalid periods.",
        "datasets.validate_locked": "Dataset cannot be validated while it is queued for, running or finished normalization.",
        "datasets.timeseries_locked": "Timeseries cannot be changed while the dataset is queued for, running or finished normalization.",
        "datasets.edit_locked": "Dataset cannot be edited while it is queued for, running or finished normalization.",
        "datasets.delete_normalizing": "Dataset cannot be deleted while it is queued for or running normalization.",
        "datasets.delete_in_use": "Dataset cannot be deleted while it is used by a project.",
        "datasets.start_date_not_year_start": "startDate must be 1 January; a dataset covers whole calendar years.",
        "datasets.end_date_not_year_end": "endDate must be 31 December; a dataset covers whole calendar years.",
        "datasets.date_range_years": "A dataset covers 1 to {max} full calendar years; endDate must be in the same year as startDate or a later year, at most {max} years in total (e.g. 2001-01-01 to 2010-12-31).",
        "datasets.validate_not_whole_years": "Dataset must cover 1 to {max} whole calendar years (1 January to 31 December); current range: {start} to {end}.",

        # Soil Types
        "soil_types.list_success":   "Soil types retrieved successfully.",
        "soil_types.detail_success": "Soil type details retrieved successfully.",
        "soil_types.created":        "Soil type created successfully.",
        "soil_types.updated":        "Soil type updated successfully.",
        "soil_types.deleted":        "Soil type deleted successfully.",
        "soil_types.not_found":      "Soil type not found.",
        "soil_types.in_use":         "Soil type is still used by a basin and can not be deleted.",

        # Land Usages
        "land_usages.list_success":   "Land usages retrieved successfully.",
        "land_usages.detail_success": "Land usage details retrieved successfully.",
        "land_usages.created":        "Land usage created successfully.",
        "land_usages.updated":        "Land usage updated successfully.",
        "land_usages.deleted":        "Land usage deleted successfully.",
        "land_usages.not_found":      "Land usage not found.",
        "land_usages.in_use":         "Land usage is still used by a basin and can not be deleted.",

        # Settings
        "settings.list_success":   "Settings retrieved successfully.",
        "settings.detail_success": "Setting details retrieved successfully.",
        "settings.updated":        "Settings updated successfully.",
        "settings.not_found":      "Setting not found.",
        "settings.infiltration_coefficients.list_success": "Infiltration coefficients retrieved successfully.",
        "settings.infiltration_coefficients.updated":      "Infiltration coefficients updated successfully.",

        # Generic / shared
        # Auth / organizations / roles / users
        "auth.login_success": "Logged in successfully.",
        "auth.switch_success": "Organization switched successfully.",
        "auth.profile_updated": "Profile updated successfully.",
        "auth.picture_updated": "Profile picture updated successfully.",
        "auth.picture_removed": "Profile picture removed.",
        "auth.invalid_credentials": "Invalid username/email or password.",
        "auth.refresh_success": "Token refreshed successfully.",
        "auth.logout_success": "Logged out successfully.",
        # Token errors, keyed by app.core.security.TokenError
        "auth.token_not_found": "Authentication is required.",
        "auth.token_no_longer_valid": "Session is no longer valid. Please log in again.",
        "auth.token_expired": "Token has expired.",
        "auth.token_before_valid": "Token is not valid yet.",
        "auth.token_invalid_signature": "Token signature is invalid.",
        "auth.token_unexpected_value": "Token is malformed.",
        "auth.token_domain_invalid": "Token was not issued for this application.",
        "auth.invalid_token_type": "Wrong token type for this request.",
        "auth.organization_access_revoked": "You no longer have access to this organization.",
        "auth.organization_required": "Select an organization first.",
        "auth.not_a_member": "You are not a member of this organization.",
        "auth.wrong_password": "Password is incorrect.",
        "auth.password_changed": "Password changed successfully.",
        "auth.password_reset_requested": "If an account exists for this email, a link to reset the password has been sent.",
        "auth.password_reset_success": "Password reset successfully. Please log in with your new password.",
        "auth.reset_token_invalid": "This reset link is invalid, has expired or was already used.",

        # Emails
        "mail.password_reset_subject": "Reset your Hydro Simulation password",
        "mail.password_reset_greeting": "Hello {name},",
        "mail.password_reset_intro": "We received a request to reset your password. The link below is valid for {minutes} minutes and can be used once.",
        "mail.password_reset_action": "Reset password",
        "mail.password_reset_ignore": "If you didn't request this, you can ignore this email: your password stays the same.",
        "mail.link_fallback": "If the button doesn't work, copy this link into your browser:",
        "mail.footer": "This email was sent automatically by {app}. Please don't reply to it.",
        "mail.account_created_subject": "Your {app} account",
        "mail.account_created_greeting": "Hello {name},",
        "mail.account_created_intro": "An account has been created for you in {app}. These are your login details:",
        "mail.account_created_full_name": "Name",
        "mail.account_created_username": "Username",
        "mail.account_created_email": "Email",
        "mail.account_created_organization": "Organization",
        "mail.account_created_role": "Role",
        "mail.account_created_password": "Temporary password",
        "mail.account_created_login_hint": "You can log in with your username or your email.",
        "mail.account_created_action": "Log in",
        "mail.account_created_warning": "This password was set by your administrator and sent by email. Change it from your profile right after your first login, and don't share it with anyone.",
        "mail.account_created_ignore": "If you weren't expecting this account, contact the administrator of your organization.",
        "organizations.list_success": "Organizations retrieved successfully.",
        "organizations.created": "Organization created successfully.",
        "organizations.updated": "Organization updated successfully.",
        "organizations.deleted": "Organization deleted successfully.",
        "organizations.not_found": "Organization not found.",
        "organizations.name_taken": "An organization with this name already exists.",
        "organizations.has_data": "Organization still owns basins, datasets or projects; delete or move them first.",
        "roles.list_success": "Roles retrieved successfully.",
        "roles.created": "Role created successfully.",
        "roles.updated": "Role updated successfully.",
        "roles.deleted": "Role deleted successfully.",
        "roles.not_found": "Role not found.",
        "roles.name_taken": "A role with this name already exists in the organization.",
        "roles.unknown_permission": "One or more permissions do not exist.",
        "roles.cannot_grant": "You can only grant or revoke permissions you hold yourself.",
        "roles.system_rename": "Default roles cannot be renamed.",
        "roles.system_delete": "Default roles can only be deleted by a superadmin.",
        "roles.in_use": "Role is still assigned to members; change their role first.",
        "users.list_success": "Users retrieved successfully.",
        "users.created": "User created successfully.",
        "users.updated": "User updated successfully.",
        "users.removed": "User removed from the organization.",
        "users.deleted": "User deleted successfully.",
        "users.assigned": "User assigned to the organization.",
        "users.not_found": "User not found.",
        "users.already_taken": "Already used by another account.",
        "users.cannot_change_self": "You cannot change your own role, membership or account this way.",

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
        "basins.summary_success": "Ringkasan basin berhasil diambil.",
        "basins.created":        "Basin berhasil dibuat.",
        "basins.updated":        "Basin berhasil diperbarui.",
        "basins.deleted":        "Basin berhasil dihapus.",
        "basins.not_found":      "Basin tidak ditemukan.",

        # Projects
        "projects.list_success":   "Project berhasil diambil.",
        "projects.detail_success": "Detail project berhasil diambil.",
        "projects.summary_success": "Ringkasan project berhasil diambil.",
        "projects.created":        "Project berhasil dibuat.",
        "projects.updated":        "Project berhasil diperbarui.",
        "projects.deleted":        "Project berhasil dihapus.",
        "projects.not_found":      "Project tidak ditemukan.",
        "projects.parent_not_found":       "Parent project tidak ditemukan.",
        "projects.dataset_basin_mismatch": "Dataset bukan milik basin yang dipilih.",
        "projects.dataset_resolution_mismatch": "Dataset bulanan tidak memiliki data dua mingguan; gunakan dataset harian atau dua mingguan untuk project dua mingguan.",
        "projects.edit_locked":             "Project hanya dapat diubah saat berstatus draft, menunggu dataset, atau gagal.",
        "projects.delete_locked":           "Project tidak dapat dihapus saat project ini atau salah satu skenarionya sedang berjalan.",
        "projects.parent_cycle":            "Project tidak dapat menjadi parent dirinya sendiri atau parent dari salah satu parent-nya.",
        "projects.scenario_parent_required": "Project skenario membutuhkan parent project.",
        "projects.soil_moisture_above_capacity": "initialSoilMoisture harus kurang dari atau sama dengan soilMoistureCapacity.",

        # Calibration
        "projects.calibration.created": "Kalibrasi berhasil dibuat.",
        "projects.calibration.list":    "Kalibrasi berhasil diambil.",
        "projects.calibration.not_found":     "Kalibrasi tidak ditemukan.",
        "projects.calibration.no_change":     "Minimal satu parameter harus berbeda dari parameter project saat ini.",
        "projects.calibration.not_completed": "Simulasi kalibrasi belum berstatus completed.",

        # Reports
        "reports.list_success":   "Laporan berhasil diambil.",
        "reports.created":        "Laporan berhasil dibuat.",
        "reports.deleted":        "Laporan berhasil dihapus.",
        "reports.not_found":      "Laporan tidak ditemukan.",
        "reports.expired":        "Laporan sudah kedaluwarsa. Buat ulang laporan.",

        # Simulations
        "simulations.enqueued":    "Proses simulasi berhasil dimasukkan ke antrean.",
        "simulations.not_found":         "Simulasi tidak ditemukan.",
        "simulations.no_baseline":       "Project belum memiliki simulasi baseline berstatus completed.",
        "simulations.discharge_success": "Data debit simulasi berhasil diambil.",
        "simulations.comparison_success":  "Perbandingan simulasi berhasil diambil.",
        "simulations.no_calibration":      "Kalibrasi belum memiliki simulasi berstatus completed untuk project ini.",
        "simulations.not_completed":       "Hanya simulasi berstatus completed yang dapat dibandingkan.",
        "simulations.resolution_mismatch": "Simulasi dengan resolusi berbeda tidak dapat dibandingkan.",
        "simulations.project_basin_mismatch":   "Project yang dibandingkan harus menggunakan basin yang sama.",
        "simulations.basin_mismatch":           "Simulasi yang dibandingkan harus menggunakan basin yang sama.",
        "simulations.dataset_mismatch":         "Simulasi yang dibandingkan harus menggunakan dataset yang sama.",
        "simulations.single_method":        "Project hanya memiliki 1 metode, tidak ada yang dapat dibandingkan.",
        "simulations.no_method_simulation": "Project belum memiliki simulasi berstatus completed untuk metode",

        # Datasets
        "datasets.list_success":   "Dataset berhasil diambil.",
        "datasets.detail_success": "Detail dataset berhasil diambil.",
        "datasets.summary_success": "Ringkasan dataset berhasil diambil.",
        "datasets.created":        "Dataset berhasil dibuat.",
        "datasets.updated":        "Dataset berhasil diperbarui.",
        "datasets.deleted":        "Dataset berhasil dihapus.",
        "datasets.not_found":      "Dataset tidak ditemukan.",
        "datasets.timeseries_not_found": "Baris timeseries tidak ditemukan.",
        "datasets.timeseries_deleted": "Baris timeseries berhasil dihapus.",
        "datasets.duplicated": "Dataset berhasil diduplikasi.",
        "datasets.validated": "Dataset berhasil divalidasi dan kini valid.",
        "datasets.validated_queued": "Dataset berhasil divalidasi dan masuk antrean normalisasi.",
        "datasets.normalize_automatic": "Dataset mode otomatis dinormalisasi oleh scheduler; validasi dataset untuk memasukkannya ke antrean.",
        "datasets.normalize_not_valid": "Dataset harus valid untuk dinormalisasi; status saat ini: {status}.",
        "datasets.validate_incomplete": "Dataset belum lengkap: {missing} periode kosong dan {invalid} periode tidak valid.",
        "datasets.validate_locked": "Dataset tidak dapat divalidasi saat sedang dalam antrean, berjalan, atau selesai normalisasi.",
        "datasets.timeseries_locked": "Timeseries tidak dapat diubah saat dataset sedang dalam antrean, berjalan, atau selesai normalisasi.",
        "datasets.edit_locked": "Dataset tidak dapat diubah saat sedang dalam antrean, berjalan, atau selesai normalisasi.",
        "datasets.delete_normalizing": "Dataset tidak dapat dihapus saat sedang dalam antrean atau berjalan normalisasi.",
        "datasets.delete_in_use": "Dataset tidak dapat dihapus karena sedang digunakan oleh project.",
        "datasets.start_date_not_year_start": "startDate harus 1 Januari; dataset mencakup tahun kalender penuh.",
        "datasets.end_date_not_year_end": "endDate harus 31 Desember; dataset mencakup tahun kalender penuh.",
        "datasets.date_range_years": "Dataset mencakup 1 sampai {max} tahun kalender penuh; endDate harus pada tahun yang sama dengan startDate atau tahun sesudahnya, paling banyak {max} tahun (mis. 2001-01-01 sampai 2010-12-31).",
        "datasets.validate_not_whole_years": "Dataset harus mencakup 1 sampai {max} tahun kalender penuh (1 Januari sampai 31 Desember); rentang saat ini: {start} sampai {end}.",

        # Soil Types
        "soil_types.list_success":   "Jenis tanah berhasil diambil.",
        "soil_types.detail_success": "Detail jenis tanah berhasil diambil.",
        "soil_types.created":        "Jenis tanah berhasil dibuat.",
        "soil_types.updated":        "Jenis tanah berhasil diperbarui.",
        "soil_types.deleted":        "Jenis tanah berhasil dihapus.",
        "soil_types.not_found":      "Jenis tanah tidak ditemukan.",
        "soil_types.in_use":         "Jenis tanah masih digunakan oleh basin dan tidak dapat dihapus.",

        # Land Usages
        "land_usages.list_success":   "Penggunaan lahan berhasil diambil.",
        "land_usages.detail_success": "Detail penggunaan lahan berhasil diambil.",
        "land_usages.created":        "Penggunaan lahan berhasil dibuat.",
        "land_usages.updated":        "Penggunaan lahan berhasil diperbarui.",
        "land_usages.deleted":        "Penggunaan lahan berhasil dihapus.",
        "land_usages.not_found":      "Penggunaan lahan tidak ditemukan.",
        "land_usages.in_use":         "Penggunaan lahan masih digunakan oleh basin dan tidak dapat dihapus.",

        # Settings
        "settings.list_success":   "Pengaturan berhasil diambil.",
        "settings.detail_success": "Detail pengaturan berhasil diambil.",
        "settings.updated":        "Pengaturan berhasil diperbarui.",
        "settings.not_found":      "Pengaturan tidak ditemukan.",
        "settings.infiltration_coefficients.list_success": "Koefisien infiltrasi berhasil diambil.",
        "settings.infiltration_coefficients.updated":      "Koefisien infiltrasi berhasil diperbarui.",

        # Generic / shared
        # Auth / organisasi / peran / pengguna
        "auth.login_success": "Berhasil masuk.",
        "auth.switch_success": "Organisasi berhasil diganti.",
        "auth.profile_updated": "Profil berhasil diperbarui.",
        "auth.picture_updated": "Foto profil berhasil diperbarui.",
        "auth.picture_removed": "Foto profil berhasil dihapus.",
        "auth.invalid_credentials": "Username/email atau kata sandi salah.",
        "auth.refresh_success": "Token berhasil diperbarui.",
        "auth.logout_success": "Berhasil keluar.",
        # Token errors, keyed by app.core.security.TokenError
        "auth.token_not_found": "Autentikasi diperlukan.",
        "auth.token_no_longer_valid": "Sesi sudah tidak berlaku. Silakan masuk kembali.",
        "auth.token_expired": "Token telah kedaluwarsa.",
        "auth.token_before_valid": "Token belum berlaku.",
        "auth.token_invalid_signature": "Tanda tangan token tidak valid.",
        "auth.token_unexpected_value": "Format token tidak valid.",
        "auth.token_domain_invalid": "Token tidak diterbitkan untuk aplikasi ini.",
        "auth.invalid_token_type": "Jenis token salah untuk permintaan ini.",
        "auth.organization_access_revoked": "Anda tidak lagi memiliki akses ke organisasi ini.",
        "auth.organization_required": "Pilih organisasi terlebih dahulu.",
        "auth.not_a_member": "Anda bukan anggota organisasi ini.",
        "auth.wrong_password": "Kata sandi salah.",
        "auth.password_changed": "Kata sandi berhasil diubah.",
        "auth.password_reset_requested": "Jika ada akun dengan email ini, tautan untuk mengatur ulang kata sandi telah dikirim.",
        "auth.password_reset_success": "Kata sandi berhasil diatur ulang. Silakan masuk dengan kata sandi baru.",
        "auth.reset_token_invalid": "Tautan atur ulang ini tidak valid, sudah kedaluwarsa, atau sudah digunakan.",

        # Emails
        "mail.password_reset_subject": "Atur ulang kata sandi Hydro Simulation Anda",
        "mail.password_reset_greeting": "Halo {name},",
        "mail.password_reset_intro": "Kami menerima permintaan untuk mengatur ulang kata sandi Anda. Tautan di bawah berlaku selama {minutes} menit dan hanya dapat digunakan sekali.",
        "mail.password_reset_action": "Atur ulang kata sandi",
        "mail.password_reset_ignore": "Jika Anda tidak memintanya, abaikan email ini: kata sandi Anda tidak berubah.",
        "mail.link_fallback": "Jika tombol tidak berfungsi, salin tautan ini ke browser Anda:",
        "mail.footer": "Email ini dikirim otomatis oleh {app}. Mohon tidak membalas email ini.",
        "mail.account_created_subject": "Akun {app} Anda",
        "mail.account_created_greeting": "Halo {name},",
        "mail.account_created_intro": "Akun telah dibuatkan untuk Anda di {app}. Berikut detail login Anda:",
        "mail.account_created_full_name": "Nama",
        "mail.account_created_username": "Nama pengguna",
        "mail.account_created_email": "Email",
        "mail.account_created_organization": "Organisasi",
        "mail.account_created_role": "Peran",
        "mail.account_created_password": "Kata sandi sementara",
        "mail.account_created_login_hint": "Anda dapat masuk dengan nama pengguna atau email Anda.",
        "mail.account_created_action": "Masuk",
        "mail.account_created_warning": "Kata sandi ini diatur oleh administrator Anda dan dikirim melalui email. Segera ubah melalui profil Anda setelah login pertama, dan jangan bagikan kepada siapa pun.",
        "mail.account_created_ignore": "Jika Anda tidak mengharapkan akun ini, hubungi administrator organisasi Anda.",
        "organizations.list_success": "Data organisasi berhasil diambil.",
        "organizations.created": "Organisasi berhasil dibuat.",
        "organizations.updated": "Organisasi berhasil diperbarui.",
        "organizations.deleted": "Organisasi berhasil dihapus.",
        "organizations.not_found": "Organisasi tidak ditemukan.",
        "organizations.name_taken": "Organisasi dengan nama ini sudah ada.",
        "organizations.has_data": "Organisasi masih memiliki DAS, dataset, atau proyek; hapus atau pindahkan terlebih dahulu.",
        "roles.list_success": "Data peran berhasil diambil.",
        "roles.created": "Peran berhasil dibuat.",
        "roles.updated": "Peran berhasil diperbarui.",
        "roles.deleted": "Peran berhasil dihapus.",
        "roles.not_found": "Peran tidak ditemukan.",
        "roles.name_taken": "Peran dengan nama ini sudah ada di organisasi.",
        "roles.unknown_permission": "Satu atau lebih izin tidak ditemukan.",
        "roles.cannot_grant": "Anda hanya dapat memberikan atau mencabut izin yang Anda miliki sendiri.",
        "roles.system_rename": "Peran bawaan tidak dapat diganti namanya.",
        "roles.system_delete": "Peran bawaan hanya dapat dihapus oleh superadmin.",
        "roles.in_use": "Peran masih digunakan oleh anggota; ubah peran mereka terlebih dahulu.",
        "users.list_success": "Data pengguna berhasil diambil.",
        "users.created": "Pengguna berhasil dibuat.",
        "users.updated": "Pengguna berhasil diperbarui.",
        "users.removed": "Pengguna dikeluarkan dari organisasi.",
        "users.deleted": "Pengguna berhasil dihapus.",
        "users.assigned": "Pengguna ditambahkan ke organisasi.",
        "users.not_found": "Pengguna tidak ditemukan.",
        "users.already_taken": "Sudah digunakan oleh akun lain.",
        "users.cannot_change_self": "Anda tidak dapat mengubah peran, keanggotaan, atau akun Anda sendiri dengan cara ini.",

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

def current_locale() -> str:
    """The configured locale, e.g. for the lang attribute of an email."""
    return _resolve_locale()


def message(key: str, default: str | None = None) -> str:
    """
    Translate a message key into the configured locale.

    Args:
        key: A dot-separated message key, e.g. "basins.list_success".
        default: Fallback string if key is not found in messages.

    Returns:
        The translated string. Falls back to the English value if the key is
        missing in the current locale, then to the default or key itself as a last resort.
    """
    locale = _resolve_locale()
    locale_messages = _messages.get(locale, {})

    # Primary lookup in the resolved locale
    if key in locale_messages:
        return locale_messages[key]

    # Fallback: try English if we're not already using it
    if locale != _DEFAULT_LOCALE and key in _messages[_DEFAULT_LOCALE]:
        return _messages[_DEFAULT_LOCALE][key]

    # Last resort: return default if given, or the raw key
    return default if default is not None else key
