'''
Created on Dec 13, 2026

@author: jgnoss
'''
import argparse
import sys
from PySide6.QtWidgets import QApplication
from eds_studio.ui.main_window import MainWindow

def main():
    parser = argparse.ArgumentParser(description="Open EDS Studio - CANopen EDS & DCF Editor")
    parser.add_argument(
        "env_pos",
        nargs="?",
        choices=["dev", "prod", "test"],
        help="Optional positional environment profile (dev or prod)",
    )
    parser.add_argument(
        "--env",
        dest="env_flag",
        choices=["dev", "prod", "test"],
        default=None,
        help="Environment profile to load from config.yaml (default: prod)",
    )
    args, qt_args = parser.parse_known_args()
    workenv = args.env_flag or args.env_pos or "prod"

    app = QApplication([sys.argv[0]] + qt_args)
    app.setApplicationName("Open EDS Studio")
    win = MainWindow(workenv=workenv)
    win.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()

