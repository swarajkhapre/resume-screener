import sys
from pathlib import Path

import pytest

from app import parse

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
from accuracy import score  # noqa: E402

SAMPLES = Path(__file__).parent.parent / "app/data/samples"


def test_every_hand_written_fact_is_read():
    tally, wrong = score()
    assert wrong == [] and sum(n for _, n in tally.values()) == 219


@pytest.mark.parametrize(
    "name, data, says",
    [
        ("scan.pdf", (SAMPLES / "scanned_resume.pdf").read_bytes(), "scan"),
        ("empty.pdf", b"", "empty"),
        ("broken.pdf", b"%PDF-1.7 nothing here", "damaged"),
        ("fake.docx", b"PK\x03\x04 not a zip", "Word"),
        ("old.doc", b"\xd0\xcf\x11\xe0", ".doc"),
        ("page.html", b"<html>", "Only PDF"),
        ("big.txt", b"a" * (parse.MAX_BYTES + 1), "5 MB"),
    ],
)
def test_unreadable_files_say_why(name, data, says):
    with pytest.raises(parse.Unreadable, match=says):
        parse.read_file(name, data)
