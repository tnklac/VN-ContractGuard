"""Rebuild the local PDF inputs from the public source documents."""

import hashlib
import io
import json
from pathlib import Path
from urllib.request import urlopen

from pypdf import PdfReader, PdfWriter

ROOT = Path(__file__).resolve().parent


def main() -> None:
    records = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
    raw = ROOT / "raw"
    raw.mkdir(mode=0o700, exist_ok=True)
    sources = {}
    for row in records:
        target = raw / f"{row['id']}.pdf"
        if target.exists():
            print(f"Skipping existing {target.name}")
            continue
        url = row["source_url"].split("#")[0]
        if url not in sources:
            with urlopen(url, timeout=60) as response:
                data = response.read()
            if hashlib.sha256(data).hexdigest() != row["source_sha256"]:
                raise ValueError(f"Source changed for {row['id']}. Verify page ranges first.")
            sources[url] = PdfReader(io.BytesIO(data))
        writer = PdfWriter()
        for index in range(row["source_start"] - 1, row["source_end"]):
            writer.add_page(sources[url].pages[index])
        with target.open("xb") as output:
            writer.write(output)
        print(f"Created {target.name}")


if __name__ == "__main__":
    main()
