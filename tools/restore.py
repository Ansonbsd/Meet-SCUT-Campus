"""Restore the local dependencies missing from a v2.0.0 source checkout."""
import argparse
import hashlib
from pathlib import Path, PurePosixPath
import shutil
import zipfile

SHA256 = "5f0317e7cc133df66995be6fa275c4845a76cacf7d33622c573d378a1d451fcb"
ROOT = Path(__file__).resolve().parents[1]
PREFIXES = ("runtime/", "voice/lib/", "brain/lib/", "web/frames/", "narration/")


def restore(archive: Path, root: Path = ROOT) -> int:
    count = 0
    with archive.open("rb") as source:
        if hashlib.file_digest(source, "sha256").hexdigest() != SHA256:
            raise SystemExit("Checksum mismatch. Download MeetSCUT2.zip from release v2.0.0.")
        source.seek(0)
        with zipfile.ZipFile(source) as bundle:
            for entry in bundle.infolist():
                path = PurePosixPath(entry.filename).relative_to("MeetSCUT2")
                if entry.is_dir() or not (
                    path.as_posix().startswith(PREFIXES)
                    or path.suffix in {".onnx", ".pt", ".gguf"}
                ):
                    continue
                target = (root / path).resolve()
                if not target.is_relative_to(root):
                    raise SystemExit("Destination outside project directory.")
                if target.exists():
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                with bundle.open(entry) as src, target.open("xb") as dst:
                    shutil.copyfileobj(src, dst, 1024 * 1024)
                count += 1
    return count


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="Path to MeetSCUT2.zip")
    print("Restored", restore(parser.parse_args().archive), "files.")
