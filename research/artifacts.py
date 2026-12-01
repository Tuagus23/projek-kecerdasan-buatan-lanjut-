"""Export all experiment files, including long TensorBoard paths on Windows."""

import os
from pathlib import Path
import zipfile


class ExperimentArchive:
    def __init__(self, directory):
        self.directory = Path(directory).resolve()
        native = str(self.directory)
        if os.name == "nt" and not native.startswith("\\\\?\\"):
            native = "\\\\?\\" + native
        self.native_directory = Path(native)

    def inventory(self):
        return [
            {
                "file": path.relative_to(self.native_directory).as_posix(),
                "bytes": path.stat().st_size,
            }
            for path in sorted(self.native_directory.rglob("*"))
            if path.is_file()
        ]

    def write(self):
        destination = self.directory.with_suffix(".zip")
        entries = self.inventory()
        with zipfile.ZipFile(
            destination, "w", compression=zipfile.ZIP_DEFLATED
        ) as archive:
            for entry in entries:
                archive.write(
                    self.native_directory / entry["file"], arcname=entry["file"]
                )
        with zipfile.ZipFile(destination) as archive:
            if archive.testzip() is not None or len(archive.namelist()) != len(entries):
                raise ValueError("Arsip hasil tidak lengkap atau rusak.")
        return destination
