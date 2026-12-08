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
            print(f"\nGUI gagal start: {e}")
            import traceback; traceback.print_exc()
            _pause_if_needed()
            sys.exit(1)


if __name__ == "__main__":
    main()
