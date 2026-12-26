#!/usr/bin/env python3
"""Punto de entrada de Integralia.

Uso:
    python3 main.py
    python3 main.py --db /ruta/a/mi_base.json
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="integralia",
        description="Integralia · el tablero del cálculo integral.",
    )
    parser.add_argument(
        "--db",
        metavar="RUTA",
        help="Ruta alternativa para la base de datos documental JSON.",
    )
    parser.add_argument(
        "--reset-audio",
        action="store_true",
        help="Regenera los efectos de sonido y la música de ambiente.",
    )
    parser.add_argument(
        "--version",
        action="store_true",
        help="Muestra la versión y termina.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    from integralia import __version__

    if args.version:
        print(f"Integralia {__version__}")
        return 0

    # Importar pygame solo después de gestionar --version.
    import pygame

    from integralia.app import App

    if args.reset_audio:
        from integralia.audio import ensure_audio_assets

        ensure_audio_assets(force=True)

    db_path = Path(args.db).expanduser().resolve() if args.db else None
    app = App(db_path=db_path)
    try:
        app.run()
    except KeyboardInterrupt:
        app.quit()
        pygame.quit()
        print("\nPartida pausada. ¡Hasta la próxima integral!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
