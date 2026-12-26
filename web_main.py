"""Entrada de Integralia para ejecución en navegador (Pyodide + pygame-ce)."""
from __future__ import annotations

import asyncio
import time
import traceback

import pygame

from integralia import config as C
from integralia.app import App


async def main() -> None:
    try:
        # En el navegador el lienzo lógico siempre es 1280x800 y el CSS lo escala.
        App._fit_window_size = staticmethod(lambda: (C.WIDTH, C.HEIGHT))
        app = App(headless=True)
        # El navegador gestiona la pantalla completa (F11); desactivamos F11 interno.
        app.toggle_fullscreen = lambda: None

        last = time.perf_counter()
        while app.running:
            now = time.perf_counter()
            dt = min(0.05, max(0.0, now - last))
            last = now
            pygame.event.pump()
            for event in pygame.event.get():
                app.handle_event(event)
            app.update(dt)
            app.draw()
            await asyncio.sleep(1.0 / C.FPS)
        pygame.quit()
    except Exception:
        tb = traceback.format_exc()
        print(tb)
        try:
            from js import window

            window.integraliaError(tb)
        except Exception:
            pass
        raise


asyncio.create_task(main())
