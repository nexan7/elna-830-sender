"""Graditelj za nativnu macOS aplikaciju Elna 830 Sender.app.

Radi i lokalno na MacBook-u (kopira u /Applications i pokreće), i u cloudu
na GitHub Actions macOS runner-u (uz --output-dir --no-open --skip-venv),
gde se automatski pravi gotov .pkg instaler i .zip arhiva aplikacije.
"""

from __future__ import annotations

import argparse
import os
import pathlib
import platform
import plistlib
import shutil
import subprocess
import sys
import tempfile

APP_NAME = "Elna 830 Sender"
BUNDLE_ID = "rs.obas.elna830sender"
VERSION = "2.1.0"

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
BUILD_VENV = pathlib.Path.home() / "Library" / "Caches" / "Elna830Sender_build_venv"


def run(cmd: list[str], env: dict | None = None) -> None:
    subprocess.run(cmd, check=True, env=env)


def find_brew() -> str | None:
    for cand in (shutil.which("brew"), "/opt/homebrew/bin/brew", "/usr/local/bin/brew"):
        if cand and pathlib.Path(cand).exists():
            return cand
    return None


def find_libusb(brew: str | None) -> pathlib.Path | None:
    candidates: list[pathlib.Path] = []
    if brew:
        try:
            prefix = subprocess.check_output(
                [brew, "--prefix", "libusb"], text=True, stderr=subprocess.DEVNULL
            ).strip()
            candidates.append(pathlib.Path(prefix) / "lib" / "libusb-1.0.dylib")
        except Exception:  # noqa: BLE001
            pass

    for p in (
        "/opt/homebrew/opt/libusb/lib/libusb-1.0.dylib",
        "/opt/homebrew/lib/libusb-1.0.dylib",
        "/usr/local/opt/libusb/lib/libusb-1.0.dylib",
        "/usr/local/lib/libusb-1.0.dylib",
    ):
        candidates.append(pathlib.Path(p))

    for path in candidates:
        if path.exists():
            return path.resolve()
    return None


def python_version_of(exe: str) -> tuple[int, int] | None:
    try:
        out = subprocess.check_output(
            [exe, "-c", "import sys; print(sys.version_info[0], sys.version_info[1])"],
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
        maj, mn = map(int, out.split())
        return (maj, mn)
    except Exception:  # noqa: BLE001
        return None


def pick_python() -> str:
    candidates = [
        "/opt/homebrew/bin/python3.13",
        "/opt/homebrew/bin/python3.12",
        "/opt/homebrew/bin/python3.11",
        "/opt/homebrew/bin/python3.10",
        "/usr/local/bin/python3.13",
        "/usr/local/bin/python3.12",
        "/usr/local/bin/python3.11",
        "/usr/local/bin/python3.10",
        shutil.which("python3.12") or "",
        shutil.which("python3.11") or "",
        "/opt/homebrew/bin/python3",
        "/usr/local/bin/python3",
        sys.executable,
    ]
    for cand in candidates:
        if not cand:
            continue
        p = pathlib.Path(cand)
        if not p.exists():
            continue
        ver = python_version_of(str(p))
        if ver and ver[0] == 3 and 10 <= ver[1] <= 13:
            return str(p)
    ver = python_version_of(sys.executable)
    if ver and ver[0] == 3 and ver[1] < 10:
        sys.exit(
            f"GREŠKA: Pronađen je samo stari Python {ver[0]}.{ver[1]} ({sys.executable}).\n"
            "PySide6 zahteva Python 3.10–3.13 (npr. preko Homebrew: brew install python@3.12),\n"
            "ili napravi gotov .pkg preko GitHub Actions (pogledaj UPUTSTVO.txt)."
        )
    return sys.executable


def patch_info_plist(app_path: pathlib.Path) -> None:
    plist_file = app_path / "Contents" / "Info.plist"
    with plist_file.open("rb") as f:
        data = plistlib.load(f)

    data["CFBundleName"] = APP_NAME
    data["CFBundleDisplayName"] = APP_NAME
    data["CFBundleIdentifier"] = BUNDLE_ID
    data["CFBundleShortVersionString"] = VERSION
    data["CFBundleVersion"] = "3"
    data["NSHighResolutionCapable"] = True
    data["LSApplicationCategoryType"] = "public.app-category.utilities"
    data["NSPrincipalClass"] = "NSApplication"
    data.pop("LSBackgroundOnly", None)
    data["CFBundleDocumentTypes"] = [
        {
            "CFBundleTypeName": "Elna/Janome Embroidery Design",
            "CFBundleTypeExtensions": ["jef", "jef+", "JEF", "JEF+"],
            "CFBundleTypeRole": "Viewer",
            "LSHandlerRank": "Alternate",
        }
    ]

    with plist_file.open("wb") as f:
        plistlib.dump(data, f)


def main() -> None:
    parser = argparse.ArgumentParser(description="Pravi samostalnu Elna 830 Sender.app za macOS.")
    parser.add_argument(
        "--output-dir",
        help="Folder u koji se kopira gotov .app (podrazumevano: /Applications ili ~/Applications).",
    )
    parser.add_argument("--no-open", action="store_true", help="Ne otvaraj aplikaciju posle gradnje.")
    parser.add_argument(
        "--skip-venv",
        action="store_true",
        help="Koristi trenutni Python (korisno u GitHub Actions CI okruženju).",
    )
    args = parser.parse_args()

    if platform.system() != "Darwin":
        sys.exit("GREŠKA: Ovaj graditelj je namenjen isključivo za macOS.")

    required = ["elna_desktop.py", "elna_protocol.py", "app_icon.icns", "app_icon.png"]
    for name in required:
        if not (SCRIPT_DIR / name).exists():
            sys.exit(f"GREŠKA: Nedostaje fajl {name} u folderu {SCRIPT_DIR}")

    print("[1/5] Proveravam libusb...")
    brew = find_brew()
    libusb_path = find_libusb(brew)
    if libusb_path is None:
        if brew:
            print("Instaliram libusb preko Homebrew...")
            run([brew, "install", "libusb"])
            libusb_path = find_libusb(brew)
        if libusb_path is None:
            sys.exit(
                "GREŠKA: libusb nije pronađen.\n"
                "Instaliraj Homebrew sa https://brew.sh pa pokreni: brew install libusb\n"
                "Zatim ponovo pokreni ovu skriptu."
            )
    print(f"      libusb: {libusb_path}")

    if args.skip_venv:
        build_py = sys.executable
        print(f"[2/5] Koristim postojeći Python: {build_py}")
    else:
        print("[2/5] Pripremam izolovano okruženje (PySide6 + pyusb + PyInstaller)...")
        py_base = pick_python()
        print(f"      Python: {py_base}")
        venv_py = BUILD_VENV / "bin" / "python"
        if not venv_py.exists():
            BUILD_VENV.parent.mkdir(parents=True, exist_ok=True)
            run([py_base, "-m", "venv", str(BUILD_VENV)])
        build_py = str(venv_py)
        run([build_py, "-m", "pip", "install", "--upgrade", "pip"])
        run([build_py, "-m", "pip", "install", "--upgrade", "pyusb", "PySide6-Essentials", "pyinstaller"])

    print("[3/5] Pravim samostalnu aplikaciju Elna 830 Sender.app...")
    with tempfile.TemporaryDirectory(prefix="elna830_build_") as tmp:
        tmp_path = pathlib.Path(tmp)
        dist_dir = tmp_path / "dist"
        work_dir = tmp_path / "work"

        # Always stage libusb under the canonical filename libusb-1.0.dylib
        # (Homebrew symlink resolves to libusb-1.0.0.dylib, which can confuse lookup).
        staged_libusb = tmp_path / "libusb-1.0.dylib"
        shutil.copy2(libusb_path, staged_libusb)

        cmd = [
            build_py,
            "-m", "PyInstaller",
            "--noconfirm",
            "--clean",
            "--windowed",
            "--onedir",
            "--name", APP_NAME,
            "--icon", str(SCRIPT_DIR / "app_icon.icns"),
            "--add-data", f"{SCRIPT_DIR / 'app_icon.png'}:.",
            "--add-binary", f"{staged_libusb}:.",
            "--paths", str(SCRIPT_DIR),
            "--hidden-import", "usb.backend.libusb1",
            "--collect-submodules", "usb",
            "--exclude-module", "PySide6.QtNetwork",
            "--exclude-module", "PySide6.QtSql",
            "--exclude-module", "PySide6.QtQml",
            "--exclude-module", "PySide6.QtQuick",
            "--exclude-module", "PySide6.QtPdf",
            "--exclude-module", "PySide6.QtSvg",
            "--exclude-module", "tkinter",
            "--exclude-module", "matplotlib",
            "--exclude-module", "numpy",
            "--exclude-module", "scipy",
            "--distpath", str(dist_dir),
            "--workpath", str(work_dir),
            "--specpath", str(tmp_path),
            str(SCRIPT_DIR / "elna_desktop.py"),
        ]
        run(cmd)

        built_app = dist_dir / f"{APP_NAME}.app"
        if not built_app.exists():
            sys.exit(f"GREŠKA: PyInstaller nije napravio {built_app}")

        patch_info_plist(built_app)

        print("[4/5] Kopiram paket i lokalno potpisujem...")
        if args.output_dir:
            target_dir = pathlib.Path(args.output_dir).resolve()
            target_dir.mkdir(parents=True, exist_ok=True)
        else:
            target_dir = pathlib.Path("/Applications")
            if not os.access(target_dir, os.W_OK):
                target_dir = pathlib.Path.home() / "Applications"
                target_dir.mkdir(parents=True, exist_ok=True)

        dest_app = target_dir / f"{APP_NAME}.app"
        if dest_app.exists():
            shutil.rmtree(dest_app)

        run(["/usr/bin/ditto", str(built_app), str(dest_app)])
        subprocess.run(["/usr/bin/xattr", "-cr", str(dest_app)], check=False)
        run(["/usr/bin/codesign", "--force", "--deep", "--sign", "-", str(dest_app)])

    print(f"[5/5] Gotovo! Aplikacija je spremna u: {dest_app}")
    if not args.no_open:
        subprocess.run(["/usr/bin/open", "-a", str(dest_app)], check=False)


if __name__ == "__main__":
    main()
