"""Genera web/integralia_web.zip para publicar Integralia en GitHub Pages."""
from __future__ import annotations

import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "web" / "integralia_web.zip"

INCLUDE_DIRS = ["integralia", "assets"]
INCLUDE_FILES = [
    "main.py",
    "README.md",
    "requirements.txt",
    "ACA_Integralia_Calculo_Integral.docx",
    "Resumen_Integralia.pdf",
]
EXCLUDE_PARTS = {"__pycache__", ".venv", ".pytest_cache", ".git", "data"}


def is_excluded(path: Path) -> bool:
    rel = path.relative_to(ROOT)
    if any(part in EXCLUDE_PARTS for part in rel.parts):
        return True
    if path.suffix.lower() in {".pyc", ".pyo", ".tmp", ".corrupt.json"}:
        return True
    return False


def main() -> None:
    files: list[Path] = []
    for d in INCLUDE_DIRS:
        files.extend(p for p in (ROOT / d).rglob("*") if p.is_file())
    files.extend(ROOT / name for name in INCLUDE_FILES if (ROOT / name).is_file())
    files = sorted({p for p in files if not is_excluded(p)})

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for path in files:
            zf.write(path, path.relative_to(ROOT).as_posix())
    print(f"Web ZIP listo: {OUT} ({len(files)} archivos, {OUT.stat().st_size/1024/1024:.2f} MB)")


if __name__ == "__main__":
    main()
