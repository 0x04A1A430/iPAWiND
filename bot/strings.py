"""Localized bot strings (en/ru).

`get(key, user_id=None, **kwargs)` picks the user's language via db.get_lang,
falls back to English, formats kwargs and returns the key itself if missing.
Templates are trusted HTML; values passed by handlers must be escaped with ui.h().
"""

from __future__ import annotations

import logging
from typing import Any

from bot import db

log = logging.getLogger(__name__)

DEFAULT_LANG = "en"
LANGS = ("en", "ru")

STRINGS: dict[str, dict[str, str]] = {
    "en": {
        # Menu / common
        "menu_title": "iPAWiND — iOS Signer",
        "menu_subtitle": "Sign and install iOS apps with your own certificate.",
        "help_title": "How it works",
        "help_body": (
            "1. Add a certificate (.p12 + .mobileprovision)\n"
            "2. Sign an .ipa\n"
            "3. Tap Install on the result card"
        ),
        "btn_sign": "Sign IPA",
        "btn_add_cert": "Add Certificate",
        "btn_check_cert": "Check Certificate",
        "btn_my_certs": "My Certificates",
        "btn_language": "Language",
        "btn_info": "Info",
        "btn_menu": "Menu",
        "btn_back": "Back",
        "btn_cancel": "Cancel",
        "btn_delete": "Delete",
        "btn_skip": "Skip",
        "btn_random": "Random",
        "btn_sign_ipa": "Sign IPA",
        "btn_change_bundle": "Change Bundle ID",
        "btn_install": "Install",
        "flow_expired": "This button has expired. Open the menu again.",
        "error_generic": "{e_cross} Something went wrong. Try again.",
        # Language
        "lang_title": "Choose language",
        "lang_en": "English",
        "lang_ru": "Русский",
        "lang_changed": "Language updated",
        "lang_bad": "Unknown language",
        # Add certificate
        "add_title": "Add Certificate",
        "add_step": "Step {n} of 3",
        "add_p12_ask": "Send your <b>.p12</b> certificate file.",
        "add_bad_p12": "{e_cross} File must be a <b>.p12</b> certificate. Try again.",
        "add_downloading": "⏳ Downloading certificate…",
        "add_password_ask": (
            "Send the certificate <b>password</b>, or press <i>Skip</i> if there is none."
        ),
        "add_checking": "Checking certificate…",
        "add_cert_invalid": (
            "{e_cross} Certificate check failed: {message}\n"
            "Send another password or press Skip."
        ),
        "add_cert_invalid_default": "invalid password or certificate",
        "add_prov_ask": "Now send your <b>.mobileprovision</b> file.",
        "add_bad_prov": (
            "{e_cross} File must be a <b>.mobileprovision</b> profile. Try again."
        ),
        "add_downloading_prov": "Downloading profile…",
        "add_done_title": "Certificate added",
        "add_done_body": "<b>Name:</b> {name}\n<b>ID:</b> <code>{cert_id}</code>",
        "add_failed": "{e_cross} Failed to add certificate: {error}",
        "download_failed": "{e_cross} Download failed: {error}",
        # My certificates
        "certs_title": "My Certificates",
        "certs_empty": "You have no certificates yet.",
        "certs_count": "Saved certificates: {count}",
        "cert_unnamed": "Unnamed",
        "certs_not_found": "Certificate not found",
        "certs_deleted": "Certificate deleted",
        "certs_delete_failed": "Failed to delete certificate",
        "cert_view_title": "Certificate",
        "cert_view_body": (
            "<b>Name:</b> {name}\n<b>ID:</b> <code>{cert_id}</code>\n"
            "<b>Password:</b> {password_state}"
        ),
        "password_set": "set",
        "password_none": "not set",
        # Check certificate
        "check_title": "Check Certificate",
        "check_step": "Step {n} of 2",
        "check_p12_ask": "Send the <b>.p12</b> file to check.",
        "check_bad_p12": "{e_cross} File must be a <b>.p12</b> certificate. Try again.",
        "check_password_ask": (
            "Send the certificate <b>password</b>, or press <i>Skip</i>."
        ),
        "check_downloading": "⏳ Downloading certificate…",
        "check_running": "Checking certificate…",
        "check_ok_title": "Certificate is valid",
        "check_fail_title": "Certificate check failed",
        "check_result_body": (
            "<b>Name:</b> {name}\n<b>Status:</b> {status}\n"
            "<b>Expiration:</b> {expiration}\n"
            "<b>Password:</b> <tg-spoiler>{password}</tg-spoiler>"
        ),
        "check_message_line": "\n<b>Details:</b> {message}",
        "check_empty": "—",
        "cert_status_active": "valid",
        "cert_status_valid": "valid",
        "cert_status_expired": "expired",
        "cert_status_revoked": "revoked",
        "cert_status_invalid": "invalid",
        "cert_status_unknown": "unknown",
        # Sign
        "sign_title": "Sign IPA",
        "sign_no_certs": "You have no certificates. Add one first.",
        "sign_pick_title": "Select a certificate:",
        "sign_options_title": "Signing options",
        "sign_options_body": (
            "<b>Certificate:</b> {cert_name}\n<b>Bundle ID:</b> {bundle_mode}"
        ),
        "bundle_default": "from .ipa",
        "bundle_custom": "custom — <code>{bundle_id}</code>",
        "bundle_random": "random",
        "sign_bundle_ask": (
            "Send a new Bundle ID (letters, digits, <code>. _ -</code>), "
            "or press <i>Random</i>."
        ),
        "sign_bundle_bad": (
            "{e_cross} Invalid Bundle ID. Use only letters, digits and <code>. _ -</code>."
        ),
        "sign_bundle_random_set": "Random Bundle ID selected",
        "sign_ipa_ask": "Send your <b>.ipa</b> file to sign.",
        "sign_bad_ipa": "{e_cross} File must be an <b>.ipa</b>. Try again.",
        "sign_ipa_too_large": "{e_cross} File is too large: {size} (limit {limit}).",
        "sign_downloading": "Downloading…",
        "sign_signing": "Signing…",
        "sign_publishing": "Publishing…",
        "sign_done_title": "Signed successfully",
        "sign_done_body": (
            "<b>App:</b> {app_name}\n<b>Bundle ID:</b> <code>{bundle_id}</code>\n"
            "<b>Version:</b> {version}\n<b>Status:</b> {e_check} Signed"
        ),
        "sign_failed_title": "Signing failed",
        "sign_download_failed_title": "Download failed",
        "sign_failed_body": "{e_cross} {error}",
    },
    "ru": {
        # Menu / common
        "menu_title": "iPAWiND — подпись iOS",
        "menu_subtitle": "Подписывайте и устанавливайте iOS-приложения своим сертификатом.",
        "help_title": "Как это работает",
        "help_body": (
            "1. Добавьте сертификат (.p12 + .mobileprovision)\n"
            "2. Подпишите .ipa\n"
            "3. Нажмите «Установить» в карточке результата"
        ),
        "btn_sign": "Подписать IPA",
        "btn_add_cert": "Добавить сертификат",
        "btn_check_cert": "Проверить сертификат",
        "btn_my_certs": "Мои сертификаты",
        "btn_language": "Язык",
        "btn_info": "Инфо",
        "btn_menu": "Меню",
        "btn_back": "Назад",
        "btn_cancel": "Отмена",
        "btn_delete": "Удалить",
        "btn_skip": "Пропустить",
        "btn_random": "Случайный",
        "btn_sign_ipa": "Подписать IPA",
        "btn_change_bundle": "Изменить Bundle ID",
        "btn_install": "Установить",
        "flow_expired": "Кнопка устарела. Откройте меню заново.",
        "error_generic": "{e_cross} Что-то пошло не так. Попробуйте ещё раз.",
        # Language
        "lang_title": "Выберите язык",
        "lang_en": "English",
        "lang_ru": "Русский",
        "lang_changed": "Язык изменён",
        "lang_bad": "Неизвестный язык",
        # Add certificate
        "add_title": "Добавление сертификата",
        "add_step": "Шаг {n} из 3",
        "add_p12_ask": "Отправьте файл сертификата <b>.p12</b>.",
        "add_bad_p12": "{e_cross} Нужен файл сертификата <b>.p12</b>. Попробуйте ещё раз.",
        "add_downloading": "⏳ Загружаем сертификат…",
        "add_password_ask": (
            "Отправьте <b>пароль</b> сертификата или нажмите <i>Пропустить</i>, если его нет."
        ),
        "add_checking": "Проверяем сертификат…",
        "add_cert_invalid": (
            "{e_cross} Проверка сертификата не прошла: {message}\n"
            "Отправьте другой пароль или нажмите «Пропустить»."
        ),
        "add_cert_invalid_default": "неверный пароль или сертификат",
        "add_prov_ask": "Теперь отправьте файл <b>.mobileprovision</b>.",
        "add_bad_prov": (
            "{e_cross} Нужен файл профиля <b>.mobileprovision</b>. Попробуйте ещё раз."
        ),
        "add_downloading_prov": "Загружаем профиль…",
        "add_done_title": "Сертификат добавлен",
        "add_done_body": "<b>Название:</b> {name}\n<b>ID:</b> <code>{cert_id}</code>",
        "add_failed": "{e_cross} Не удалось добавить сертификат: {error}",
        "download_failed": "{e_cross} Не удалось скачать файл: {error}",
        # My certificates
        "certs_title": "Мои сертификаты",
        "certs_empty": "У вас пока нет сертификатов.",
        "certs_count": "Сохранённых сертификатов: {count}",
        "cert_unnamed": "Без имени",
        "certs_not_found": "Сертификат не найден",
        "certs_deleted": "Сертификат удалён",
        "certs_delete_failed": "Не удалось удалить сертификат",
        "cert_view_title": "Сертификат",
        "cert_view_body": (
            "<b>Название:</b> {name}\n<b>ID:</b> <code>{cert_id}</code>\n"
            "<b>Пароль:</b> {password_state}"
        ),
        "password_set": "задан",
        "password_none": "не задан",
        # Check certificate
        "check_title": "Проверка сертификата",
        "check_step": "Шаг {n} из 2",
        "check_p12_ask": "Отправьте файл <b>.p12</b> для проверки.",
        "check_bad_p12": "{e_cross} Нужен файл сертификата <b>.p12</b>. Попробуйте ещё раз.",
        "check_password_ask": (
            "Отправьте <b>пароль</b> сертификата или нажмите <i>Пропустить</i>."
        ),
        "check_downloading": "⏳ Загружаем сертификат…",
        "check_running": "Проверяем сертификат…",
        "check_ok_title": "Сертификат действителен",
        "check_fail_title": "Проверка сертификата не пройдена",
        "check_result_body": (
            "<b>Название:</b> {name}\n<b>Статус:</b> {status}\n"
            "<b>Действует до:</b> {expiration}\n"
            "<b>Пароль:</b> <tg-spoiler>{password}</tg-spoiler>"
        ),
        "check_message_line": "\n<b>Подробности:</b> {message}",
        "check_empty": "—",
        "cert_status_active": "действителен",
        "cert_status_valid": "действителен",
        "cert_status_expired": "истёк",
        "cert_status_revoked": "отозван",
        "cert_status_invalid": "недействителен",
        "cert_status_unknown": "неизвестно",
        # Sign
        "sign_title": "Подпись IPA",
        "sign_no_certs": "У вас нет сертификатов. Сначала добавьте сертификат.",
        "sign_pick_title": "Выберите сертификат:",
        "sign_options_title": "Параметры подписи",
        "sign_options_body": (
            "<b>Сертификат:</b> {cert_name}\n<b>Bundle ID:</b> {bundle_mode}"
        ),
        "bundle_default": "из .ipa",
        "bundle_custom": "свой — <code>{bundle_id}</code>",
        "bundle_random": "случайный",
        "sign_bundle_ask": (
            "Отправьте новый Bundle ID (буквы, цифры, <code>. _ -</code>) "
            "или нажмите <i>Случайный</i>."
        ),
        "sign_bundle_bad": (
            "{e_cross} Некорректный Bundle ID. Только буквы, цифры и <code>. _ -</code>."
        ),
        "sign_bundle_random_set": "Выбран случайный Bundle ID",
        "sign_ipa_ask": "Отправьте файл <b>.ipa</b> для подписи.",
        "sign_bad_ipa": "{e_cross} Нужен файл <b>.ipa</b>. Попробуйте ещё раз.",
        "sign_ipa_too_large": "{e_cross} Файл слишком большой: {size} (лимит {limit}).",
        "sign_downloading": "Загружаем…",
        "sign_signing": "Подписываем…",
        "sign_publishing": "Публикуем…",
        "sign_done_title": "Успешно подписано",
        "sign_done_body": (
            "<b>Приложение:</b> {app_name}\n<b>Bundle ID:</b> <code>{bundle_id}</code>\n"
            "<b>Версия:</b> {version}\n<b>Статус:</b> {e_check} Подписано"
        ),
        "sign_failed_title": "Ошибка подписи",
        "sign_download_failed_title": "Ошибка загрузки",
        "sign_failed_body": "{e_cross} {error}",
    },
}


def lang_of(user_id: int | None) -> str:
    if user_id is None:
        return DEFAULT_LANG
    try:
        lang = db.get_lang(int(user_id))
    except Exception as exc:  # db not ready / no row: fall back to English
        log.debug("get_lang failed for %s: %s", user_id, exc)
        return DEFAULT_LANG
    return lang if lang in STRINGS else DEFAULT_LANG


def get(key: str, user_id: int | None = None, **kwargs: Any) -> str:
    lang = lang_of(user_id)
    table = STRINGS.get(lang, STRINGS[DEFAULT_LANG])
    text = table.get(key)
    if text is None:
        text = STRINGS[DEFAULT_LANG].get(key)
    if text is None:
        log.warning("missing string key: %s", key)
        return key
    text = text.lower()
    if kwargs:
        try:
            text = text.format(**kwargs)
        except (KeyError, IndexError, ValueError) as exc:
            log.warning("cannot format string %s: %s", key, exc)
    return text


def cert_status(status: Any, user_id: int | None = None) -> str:
    """Human-readable certificate status (falls back to the raw value)."""
    raw = str(status or "").strip()
    if not raw:
        return get("cert_status_unknown", user_id)
    key = "cert_status_" + raw.lower()
    table = STRINGS.get(lang_of(user_id), STRINGS[DEFAULT_LANG])
    if key in STRINGS[DEFAULT_LANG] or key in table:
        return get(key, user_id)
    return raw
