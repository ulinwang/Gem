"""Create the source + prebuilt UI ZIP after running the web build."""

import hashlib
from pathlib import Path
from stat import S_IFREG
import subprocess
from tempfile import TemporaryDirectory
import tomllib
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "output"
DIST = Path("web/dist")
LAUNCHERS = {"Start Gem.command", "start_server.sh"}


def release_files() -> list[str]:
    raw = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
    files = set(raw.decode("utf-8").split("\0")) - {""}
    if missing := LAUNCHERS - files:
        raise SystemExit(f"Launchers missing from Git: {sorted(missing)}")

    # Include the Vite build and tracked public assets only. Other local files,
    # including credentials, test workspaces and source maps, stay out of the ZIP.
    dist = ROOT / DIST
    assets = [
        path.relative_to(ROOT).as_posix()
        for path in (dist / "assets").glob("*")
        if path.suffix in {".js", ".css"} and not path.name.startswith(".")
    ]
    if not (dist / "index.html").is_file() or not any(name.endswith(".js") for name in assets):
        raise SystemExit("Build web/dist first: cd web && npx --yes pnpm@10.15.1 run build")
    files.update({"web/dist/index.html", "web/dist/THIRD-PARTY.md"})
    files.update(assets)
    public = {f.replace("web/public/", "web/dist/", 1) for f in files if f.startswith("web/public/")}
    return sorted(files | public)


def main():
    version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    name = f"Gem-{version}"
    files = release_files()
    OUTPUT.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=OUTPUT) as tmp:
        archive = Path(tmp) / f"{name}.zip"
        with ZipFile(archive, "w", compression=ZIP_DEFLATED, compresslevel=9) as bundle:
            for rel in files:
                path = ROOT / rel
                if path.resolve() != path or not path.is_file():
                    raise SystemExit(f"Missing file or symbolic link: {rel}")
                # Fixed timestamps, file order and Unix modes for reproducible archives.
                info = ZipInfo(f"{name}/{rel}")
                info.create_system = 3
                info.external_attr = (S_IFREG | (0o755 if rel in LAUNCHERS else 0o644)) << 16
                bundle.writestr(info, path.read_bytes(), compress_type=ZIP_DEFLATED, compresslevel=9)
        with archive.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        sums = Path(tmp) / "SHA256SUMS"
        sums.write_text(f"{digest}  {archive.name}\n", encoding="ascii")
        archive.replace(OUTPUT / archive.name)
        sums.replace(OUTPUT / sums.name)
    print(f"{OUTPUT / archive.name}  ({len(files)} files)")
    print(f"{digest}  {archive.name}")


if __name__ == "__main__":
    main()
