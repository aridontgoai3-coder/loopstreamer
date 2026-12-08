#!/usr/bin/env python3
"""
loopstreamer_launcher.py — Entry point tunggal.

Dobel-klik (.exe tanpa argumen)  → buka GUI
Argumen CLI (check/probe/run...)  → jalankan CLI + pause biar console nol nutup
"""
from __future__ import annotations
import sys, os, platform


def _pause_if_needed():
    """Di Windows, kalau dijalankan dobel-klik, tahan console sampai Enter."""
    if platform.system() == "Windows":
        import ctypes
        try:
            # kalau proses punya console tapi user dobel-klik, tahan
            if ctypes.windll.kernel32.GetConsoleWindow():
                # heuristik: kalau nol stdin interaktif, tahan
                import msvcrt
                print("\n[tekan Enter untuk keluar...]", end="", flush=True)
                try:
                    msvcrt.getch()
                except Exception:
                    pass
        except Exception:
            pass


def main():
    has_args = len(sys.argv) > 1
    if has_args:
        # ---- CLI mode ----
        try:
            from loopstreamer import main as cli_main
            cli_main()
        except SystemExit as e:
            # argparse/exit normal → tetap pause biar kelihatan error
            _pause_if_needed()
            raise
        except Exception as e:
            print(f"\nERROR: {e}")
            import traceback; traceback.print_exc()
            _pause_if_needed()
            sys.exit(1)
        else:
            _pause_if_needed()
    else:
        # ---- GUI mode ----
        try:
            from loopstreamer_gui import App
            app = App()
            app.mainloop()
        except Exception as e:
            import traceback
            tb = traceback.format_exc()
            print(f"\nGUI gagal start: {e}")
            print(tb)
            # Windowed exe nol punya console → tampilkan dialog biar user lihat errornya
            try:
                import tkinter as _tk
                from tkinter import messagebox as _mb
                _r = _tk.Tk(); _r.withdraw()
                _mb.showerror("Loop Streamer — GUI gagal start",
                              f"{e}\n\n{tb[-800:]}")
                _r.destroy()
            except Exception:
                pass
            # tulis juga ke file log sebelah exe
            try:
                import pathlib
                base = pathlib.Path(sys.executable).parent if getattr(sys, "frozen", False) else pathlib.Path(__file__).parent
                (base / "loopstreamer-error.log").write_text(tb, encoding="utf-8")
            except Exception:
                pass
            _pause_if_needed()
            sys.exit(1)


if __name__ == "__main__":
    main()
