import json
import os
import time
from pathlib import Path

from dotenv import load_dotenv
from openai import (
    APIConnectionError,
    APIStatusError,
    OpenAI,
)

BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "config" / "ai_providers.json"
ENV_PATH = BASE_DIR / ".env"


class AIError(Exception):
    """Помилка роботи з AI. Текст призначений для користувача."""

    temporary = False


# ---------- Налаштування ----------

def load_config():
    if not CONFIG_PATH.exists():
        raise AIError("Не знайдено файл config/ai_providers.json.")
    try:
        return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise AIError(f"Файл config/ai_providers.json пошкоджено: {error}")


def save_config(config):
    CONFIG_PATH.write_text(
        json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def _read_key(provider):
    # override=True: зміни в .env підхоплюються без перезапуску програми
    load_dotenv(ENV_PATH, override=True)
    return os.getenv(provider["api_key_env"], "").strip()


def has_key(provider):
    return bool(_read_key(provider))


def set_active(name):
    config = load_config()
    if name not in config["providers"]:
        raise AIError(f"Провайдера «{name}» немає в налаштуваннях.")
    config["active"] = name
    save_config(config)


def set_model(name, model):
    config = load_config()
    config["providers"][name]["model"] = model.strip()
    save_config(config)


def _get_provider(name=None):
    config = load_config()
    name = name or config.get("active")
    provider = config["providers"].get(name)
    if provider is None:
        raise AIError(f"Провайдера «{name}» немає в налаштуваннях.")
    api_key = _read_key(provider)
    if not api_key:
        raise AIError(
            f"У файлі .env не знайдено ключ {provider['api_key_env']}."
        )
    return name, provider, api_key


def _make_client(provider, api_key):
    # max_retries=0: повторні спроби ми контролюємо самі
    return OpenAI(
        api_key=api_key,
        base_url=provider["base_url"],
        timeout=180,
        max_retries=0,
    )


# ---------- Переклад помилок зрозумілою мовою ----------

def _explain(error):
    # Таймаут є різновидом помилки з'єднання, тому перевіряємо його першим
    if type(error).__name__ == "APITimeoutError":
        return ("AI не встиг відповісти за 3 хвилини. Спробуйте ще раз "
                "або оберіть швидшу модель.")
    if isinstance(error, APIConnectionError):
        return ("Немає зв'язку із сервером AI. Перевірте інтернет. "
                "Робота з локальною базою при цьому не заблокована.")
    if isinstance(error, APIStatusError):
        code = error.status_code
        if code in (401, 403):
            return ("Ключ недійсний або не має доступу до цієї моделі. "
                    "Перевірте ключ у файлі .env.")
        if code == 404:
           return (f"Модель не знайдено ({error.message}). Оберіть іншу "
                    "в розділі «Налаштування та резервне копіювання».")
        if code == 429:
            return ("Перевищено ліміт безкоштовного тарифу. Зачекайте "
                    "хвилину-дві або оберіть іншу модель чи провайдера.")
        if code == 400:
            return f"Сервер відхилив запит: {error.message}"
        return f"Помилка сервера AI (код {code})."
    return f"Непередбачена помилка: {error}"


# ---------- Робота з AI ----------

def _fail(error):
    """AIError з позначкою, чи варто спробувати іншу модель."""
    result = AIError(_explain(error))
    code = getattr(error, "status_code", None)
    result.temporary = (code in (404, 429, 500, 502, 503, 504)
                        or type(error).__name__ == "APITimeoutError")
    return result


def set_working(name, models):
    config = load_config()
    config["providers"][name]["working"] = models
    save_config(config)


def list_models(provider_name=None):
    """Список моделей, доступних для ключа."""
    name, provider, api_key = _get_provider(provider_name)
    client = _make_client(provider, api_key)
    try:
        ids = [m.id for m in client.models.list()]
    except Exception as error:
        raise AIError(_explain(error)) from error
    # Gemini повертає назви виду «models/gemini-...», префікс прибираємо
    return sorted({i.removeprefix("models/") for i in ids})


def chat(system, user, provider_name=None, **options):
    """Запит до AI. Якщо активний провайдер не відповів, пробує наступні.

    Коли провайдера вказано явно (перевірка в налаштуваннях), не перемикає.
    """
    if provider_name:
        return _chat_one(system, user, provider_name, **options)

    config = load_config()
    providers = config["providers"]
    active = config.get("active")
    # Спершу активний, далі інші з ключем у порядку, як у файлі
    names = [active] + [n for n in providers
                        if n != active and has_key(providers[n])]
    errors = []
    for name in names:
        try:
            return _chat_one(system, user, name, **options)
        except AIError as error:
            label = providers.get(name, {}).get("label", name)
            errors.append(f"{label}: {error}")
    raise AIError("Жоден провайдер AI не відповів. " + " | ".join(errors))


def _chat_one(system, user, provider_name=None, temperature=None,
         json_mode=False, model_override=None, attempts=3, timeout=None):
    """Один запит до AI. Повертає текст відповіді."""
    name, provider, api_key = _get_provider(provider_name)
    model = (model_override or provider.get("model") or "").strip()
    if not model:
        raise AIError("Не вказано модель. Оберіть її в налаштуваннях.")

    kwargs = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    }
    # Для частини моделей Google радить не змінювати температуру,
    # тому за замовчуванням її не передаємо
    if temperature is not None:
        kwargs["temperature"] = temperature
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}

    client = _make_client(provider, api_key)
    if timeout:
        client = client.with_options(timeout=timeout)

    # Обрана модель, а за збою ще дві з перевірених робочих
    queue = [model]
    if not model_override:
        queue += [m for m in provider.get("working", []) if m != model][:2]
    for number, candidate in enumerate(queue):
        kwargs["model"] = candidate
        try:
            return _send(client, kwargs, attempts)
        except AIError as error:
            if not error.temporary or number == len(queue) - 1:
                raise


def _send(client, kwargs, attempts):
    for attempt in range(attempts):
        try:
            response = client.chat.completions.create(**kwargs)
            break
        except APIStatusError as error:
            # Тимчасові помилки сервера: пробуємо ще раз із паузою
            if (error.status_code in (500, 502, 503, 504)
                    and attempt < attempts - 1):
                time.sleep(2 * (attempt + 1))
                continue
            raise _fail(error) from error
        except Exception as error:
            raise _fail(error) from error

    text = response.choices[0].message.content
    if not text:
        error = AIError("Модель повернула порожню відповідь.")
        error.temporary = True
        raise error
    return text.strip()