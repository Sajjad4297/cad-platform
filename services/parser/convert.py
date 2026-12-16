"""Convert DWG inside the parser process. DXF passes through unchanged."""
import subprocess
import sys
from pathlib import Path

def convert(source: Path, folder: Path) -> Path:
    if source.suffix == ".dxf":
        return source
    with source.open("rb") as stream:
        signature = stream.read(6)
    if not (signature.startswith(b"AC") and signature[2:].isdigit()):
        raise ValueError("Invalid DWG header")
    target = folder / "drawing.dxf"
    subprocess.run(["dwg2dxf", "-o", target, source], check=True,
                   stdout=sys.stderr, timeout=120)
    return target
