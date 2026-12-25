"""Build the portable, offline PlanCheck release for Windows x64."""

import argparse
from base64 import b64decode
from hashlib import file_digest, sha512
import os
from pathlib import Path, PurePosixPath
import shutil
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import tomllib
from urllib.request import urlopen
from zipfile import ZIP_DEFLATED, ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
VERSION = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
PYTHON = "3.13.17"
PYTHON_DIGEST = "DmZ5KLtPGVc8bNiPZRM7LgeyQ6XHFvM1tWqma7nsb4IyglbSLDop4joCdqxcam14YhH+q1JIkK0eVmKRlsaynA=="
PYTHON_URL = f"https://api.nuget.org/v3-flatcontainer/python/{PYTHON}/python.{PYTHON}.nupkg"
NAME = f"PlanCheck-{VERSION}-windows-x64-portabel"
ICON = ROOT / "src/plancheck/gui/assets/plancheck.ico"


def install_runtime(source, target):
    with source.open("rb") as stream:
        if file_digest(stream, sha512).digest() != b64decode(PYTHON_DIGEST):
            raise ValueError("SHA-512 der Python-Distribution stimmt nicht überein")
    with ZipFile(source) as package:
        for item in package.infolist():
            relative = PurePosixPath(item.filename)
            if item.is_dir() or relative.parts[0] != "tools":
                continue
            parts = relative.parts[1:]
            if ".." in parts or not parts:
                raise ValueError(f"Ungültiger Pfad im Laufzeitarchiv: {item.filename}")
            if parts[:2] == ("Lib", "site-packages"):
                continue
            output = target.joinpath(*parts)
            output.parent.mkdir(parents=True, exist_ok=True)
            with package.open(item) as source_stream, output.open("wb") as target_stream:
                shutil.copyfileobj(source_stream, target_stream)
    (target / "python313._pth").write_text(".\nDLLs\nLib\nLib/site-packages\nimport site\n", encoding="ascii")


def pip(*args, **kwargs):
    subprocess.run([sys.executable, "-m", "pip", *args], check=True, **kwargs)


def install_packages(target, work, wheelhouse):
    flags = ("--platform", "win_amd64", "--implementation", "cp", "--python-version", "3.13",
             "--only-binary=:all:", "--no-deps")
    if wheelhouse is None:
        wheelhouse = work / "wheels"
        pip("download", *flags, "-r", str(HERE / "requirements-win-x64.txt"),
            "--require-hashes", "-d", str(wheelhouse))

    target.mkdir(parents=True, exist_ok=True)
    pip("install", *flags, "--no-index", "--find-links", str(wheelhouse),
        "--target", str(target), "--no-compile", "--require-hashes",
        "-r", str(HERE / "requirements-win-x64.txt"))
    wheel_dist = work / "plancheck-wheel"
    pip("wheel", "--no-deps", "-w", str(wheel_dist), str(ROOT))
    wheel, = wheel_dist.glob("plancheck-*.whl")
    with ZipFile(wheel) as package:
        package.extractall(target)
    # PlanCheck uses Qt Widgets. QML resources include deep development paths
    # that leave too little room for the extraction directory in Explorer.
    for path in (target / "bin", target / "Scripts", target / "PySide6/qml"):
        if path.is_dir():
            shutil.rmtree(path)


def build_launcher(zig, work, directory):
    for name in ("launcher.c", "launcher.rc"):
        shutil.copy2(HERE / name, work / name)
    shutil.copy2(ICON, work / "plancheck.ico")
    env = os.environ | {
        "ZIG_GLOBAL_CACHE_DIR": str(work / "zig-cache"),
        "ZIG_LOCAL_CACHE_DIR": str(work / "zig-local"),
    }
    subprocess.run([zig, "rc", "/fo", "launcher.res", "launcher.rc"], cwd=work, env=env, check=True)
    subprocess.run([
        zig, "cc", "-target", "x86_64-windows-gnu", "-Os", "-s", "-municode",
        "-Wl,--subsystem,windows", "-o", str(directory / "PlanCheck.exe"), "launcher.c", "launcher.res",
    ], cwd=work, env=env, check=True)


def pe_fields(path):
    with path.open("rb") as stream:
        if stream.read(2) != b"MZ":
            raise ValueError(f"Keine Windows PE-Datei: {path}")
        stream.seek(60)
        offset, = struct.unpack("<I", stream.read(4))
        stream.seek(offset)
        if stream.read(4) != b"PE\0\0":
            raise ValueError(f"Ungültige PE-Signatur: {path}")
        machine, = struct.unpack("<H", stream.read(2))
        stream.seek(offset + 24 + 68)
        subsystem, = struct.unpack("<H", stream.read(2))
        return machine, subsystem


def verify(directory):
    for path in directory.rglob("*"):
        entry = str(path.relative_to(directory.parent))
        if len(entry.encode("utf-16-le")) // 2 > 160:
            raise ValueError(f"Pfad im Windows-Paket ist länger als 160 Zeichen: {entry}")
    launcher = directory / "PlanCheck.exe"
    if pe_fields(launcher) != (0x8664, 2):
        raise ValueError("Der PlanCheck-Launcher ist keine Windows-x64-GUI-Anwendung")
    for extension in ("exe", "pyd", "dll"):
        for path in (directory / "runtime").rglob(f"*.{extension}"):
            if pe_fields(path)[0] != 0x8664:
                raise ValueError(f"Datei ist nicht für Windows x64 gebaut: {path}")
    packages = directory / "runtime/Lib/site-packages"
    for name in ("PySide6/plugins/platforms/qwindows.dll", "pypdfium2_raw/pdfium.dll"):
        if not (packages / name).is_file():
            raise ValueError(f"Fehlende Kernbibliothek: {name}")
    if (packages / "plancheck/gui/assets/plancheck.ico").read_bytes() != ICON.read_bytes():
        raise ValueError("PlanCheck-Icon fehlt oder weicht von der Vorlage ab")


def build(out, zig, python_package, wheelhouse, unpacked, stage_only):
    out.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="plancheck-windows-", dir=out) as temp:
        work = Path(temp)
        if python_package is None:
            python_package = work / "python.nupkg"
            with urlopen(PYTHON_URL, timeout=60) as request, python_package.open("wb") as file:
                shutil.copyfileobj(request, file)
        directory = work / NAME
        runtime = directory / "runtime"
        install_runtime(python_package, runtime)
        install_packages(runtime / "Lib/site-packages", work, wheelhouse)
        build_launcher(zig, work, directory)
        native = runtime / "Lib/site-packages/plancheck/plancheck_native.dll"
        subprocess.run([zig, "cc", "-target", "x86_64-windows-gnu", "-shared",
                        "-O2", "-ffp-contract=off", "-s", "-o", str(native),
                        str(ROOT / "tools/performance/p48/probe.c")], cwd=work, check=True)
        with native.open("rb") as stream:
            native.with_name("_native.sha256").write_text(
                file_digest(stream, "sha256").hexdigest(), encoding="ascii")
        for name in ("launch.py", "Diagnose.cmd", "START-HIER.txt", "DRITTANBIETER.txt"):
            shutil.copy2(HERE / name, directory / name)
        examples = directory / "Beispiele"
        examples.mkdir()
        for revision in ("alt", "neu"):
            path = ROOT / f"examples/pdf-export/form-instanz-{revision}.pdf"
            shutil.copy2(path, examples / f"Plan-{revision}.pdf")
        verify(directory)
        if stage_only:
            directory.rename(out / NAME)
            return
        if unpacked:
            shutil.copytree(directory, unpacked)
        target = out / f"{NAME}.zip"
        temporary = work / target.name
        with ZipFile(temporary, "w", compression=ZIP_DEFLATED, compresslevel=6) as archive:
            for path in sorted(directory.rglob("*")):
                if path.is_file():
                    archive.write(path, path.relative_to(work))
        os.replace(temporary, target)
        with target.open("rb") as stream:
            digest = file_digest(stream, "sha256").hexdigest()
        target.with_suffix(".zip.sha256").write_text(f"{digest}  {target.name}\n", encoding="ascii")
        print(target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "dist")
    parser.add_argument("--zig", default="zig", help="Path to Zig 0.15.2")
    parser.add_argument("--python-package", type=Path, help="Cached NuGet Python distribution")
    parser.add_argument("--wheelhouse", type=Path, help="Cache of the locked Windows wheels")
    parser.add_argument("--unpacked", type=Path, help="Optional path for an additional unpacked copy")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--stage-only", action="store_true", help="Build without creating a release ZIP")
    modes.add_argument("--package-name", action="store_true", help="Print the versioned package name")
    args = parser.parse_args()
    if args.package_name:
        print(NAME)
        sys.exit(0)
    build(args.out.resolve(), args.zig, args.python_package, args.wheelhouse, args.unpacked, args.stage_only)
