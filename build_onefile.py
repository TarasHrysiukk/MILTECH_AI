"""Збирає dist/MILTECH_AI.exe: python build_onefile.py"""
import ast
import os
import shutil
import sqlite3
import sys
from pathlib import Path

import PyInstaller.__main__

ROOT = Path(__file__).resolve().parent
STAGE = ROOT / "build" / "app"
SKIP = {"run_app.py", "build_onefile.py"}


def main():
    shutil.rmtree(STAGE, ignore_errors=True)
    STAGE.mkdir(parents=True)
    code = [p for p in ROOT.glob("*.py") if p.name not in SKIP]
    code += list((ROOT / "pages_ui").glob("*.py"))
    for path in code + [p for p in (ROOT / "config").rglob("*") if p.is_file()]:
        target = STAGE / path.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)

    database = ROOT / "database" / "miltech.db"
    if database.exists():  # кладемо поточну базу всередину exe
        (STAGE / "database").mkdir()
        source = sqlite3.connect(database)
        copy = sqlite3.connect(STAGE / "database" / "miltech.db")
        source.backup(copy)
        source.close()
        copy.close()

    # PyInstaller не бачить імпортів коду, що лежить як дані, тому називаємо їх
    local = {p.stem for p in code} | {"pages_ui"}
    modules = set()
    for path in code:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8-sig"))):
            if isinstance(node, ast.Import):
                modules.update(a.name for a in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                modules.add(node.module)
    modules = sorted(m for m in modules if m.split(".")[0] not in local)

    args = ["run_app.py", "--onefile", "--console", "--noconfirm", "--clean",
            "--name", "MILTECH_AI", "--collect-all", "streamlit",
            f"--add-data={STAGE}{os.pathsep}app"]
    args += [f"--hidden-import={m}" for m in modules]
    PyInstaller.__main__.run(args)


if __name__ == "__main__":
    os.chdir(ROOT)
    main()
