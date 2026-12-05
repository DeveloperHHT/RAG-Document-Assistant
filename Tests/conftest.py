from dataclasses import replace
from pathlib import Path

import pytest

from Backend.Rag.config import Config
from Backend.Rag.runtime import Runtime, build_runtime


@pytest.fixture()
def config(tmp_path: Path) -> Config:
    return replace(Config(), storage_dir=tmp_path / "Storage")


@pytest.fixture()
def runtime(config: Config) -> Runtime:
    """A library in memory with the six sample documents."""
    rt = build_runtime(config, Path(":memory:"))
    rt.load_samples()
    yield rt
    rt.library.close()


@pytest.fixture()
def empty_runtime(config: Config) -> Runtime:
    rt = build_runtime(config, Path(":memory:"))
    yield rt
    rt.library.close()


def make_pdf(pages) -> bytes:
    """A small valid PDF with one line of text per page (built by hand so no extra package is needed)."""
    objects = []
    kids = " ".join(f"{3 + 2 * i} 0 R" for i in range(len(pages)))
    objects.append("<< /Type /Catalog /Pages 2 0 R >>")
    objects.append(f"<< /Type /Pages /Kids [{kids}] /Count {len(pages)} >>")
    font = 3 + 2 * len(pages)
    for i, text in enumerate(pages):
        content = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET"
        objects.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents {4 + 2 * i} 0 R /Resources << /Font << /F1 {font} 0 R >> >> >>")
        objects.append(f"<< /Length {len(content)} >>\nstream\n{content}\nendstream")
    objects.append("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    out = b"%PDF-1.4\n"
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n{body}\nendobj\n".encode("latin-1")
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    for offset in offsets:
        out += f"{offset:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode()
    return out
