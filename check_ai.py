"""Перевіряє, які моделі Gemini відповідають і наскільки швидко."""
import time

import ai_client

_, provider, key = ai_client._get_provider()
client = ai_client.OpenAI(api_key=key, base_url=provider["base_url"],
                          timeout=40, max_retries=0)
skip = ("image", "tts", "audio", "live", "embedding", "robotics")
models = [m for m in ai_client.list_models()
          if "flash" in m and not any(word in m for word in skip)]
print(f"Моделей для перевірки: {len(models)}. Кожна до 40 секунд.\n")

for model in models:
    start = time.time()
    try:
        client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": "Відповідай одним словом: ок"}],
        )
        result = "ПРАЦЮЄ"
    except Exception as error:
        result = ai_client._explain(error)[:70]
    print(f"{model:40} {time.time() - start:5.1f} с  {result}")
