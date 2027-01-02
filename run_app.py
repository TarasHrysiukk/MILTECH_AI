"""Точка входу для однофайлової збірки MILTECH_AI.exe."""
import os
import shutil
import sys
from pathlib import Path

from streamlit.web import cli

# Ці файли створюються один раз: далі в них ваші дані та налаштування
KEEP = ("database/", "config/ai_providers.json", "config/search.json")
ENV_TEMPLATE = ("GEMINI_API_KEY=\nGROQ_API_KEY=\nMISTRAL_API_KEY=\n"
                "OPENROUTER_API_KEY=\nTAVILY_API_KEY=\n")


def unpack(bundle, data):
    """Копіює програму в постійну папку поруч з exe."""
    for source in bundle.rglob("*"):
        if source.is_dir():
            continue
        relative = source.relative_to(bundle)
        target = data / relative
        if target.exists() and relative.as_posix().startswith(KEEP):
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    env = data / ".env"
    if not env.exists():
        env.write_text(ENV_TEMPLATE, encoding="utf-8")


def main():
    data = Path(sys.executable).resolve().parent / "MILTECH_data"
    unpack(Path(sys._MEIPASS) / "app", data)
    os.chdir(data)
    sys.path.insert(0, str(data))
    print(f"MILTECH AI. Дані тут: {data}")
    print("Щоб зупинити програму, закрийте це вікно.")
    sys.argv = ["streamlit", "run", str(data / "main.py"),
                "--global.developmentMode=false",
                "--server.showEmailPrompt=false",
                "--browser.gatherUsageStats=false"]
    sys.exit(cli.main())


if __name__ == "__main__":
    main()
