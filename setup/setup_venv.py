"""
Create the .venv at the repo root and install requirements.txt into it.
Run from the repo root: python setup/setup_venv.py
"""
import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VENV = ROOT / ".venv"
REQUIREMENTS = ROOT / "requirements.txt"


def venv_python() -> Path:
    """Path to the venv's own Python, which differs between Windows and Mac/Linux."""
    if sys.platform == "win32":
        return VENV / "Scripts" / "python.exe"
    return VENV / "bin" / "python"


def main():
    """Make the venv if missing, then install or update the requirements."""
    # 1) Create the venv once; re-running only updates packages
    if not venv_python().exists():
        print(f"Creating {VENV}", flush=True)
        venv.create(VENV, with_pip=True)

    # 2) Install requirements with the venv's pip, not the system one
    subprocess.run([str(venv_python()), "-m", "pip", "install", "-r", str(REQUIREMENTS)], check=True)

    # 3) Tell the user how to switch to it
    if sys.platform == "win32":
        print("Done. Activate with: .venv\\Scripts\\activate")
    else:
        print("Done. Activate with: source .venv/bin/activate")


if __name__ == "__main__":
    main()
