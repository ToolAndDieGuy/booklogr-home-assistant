"""BookLogr's license asks that changed files say so, and that the notice goes along with the add-on."""

from pathlib import Path

ROOT = Path(__file__).parent.parent


def test_every_changed_file_says_so() -> None:
    files = (ROOT / "booklogr/patches/home-assistant.patch").read_text().split("diff --git ")[1:]
    assert files
    for file in files:
        says = [line for line in file.splitlines() if line.startswith("+") and "2026 by ToolAndDieGuy for BookLogr for Home Assistant" in line]
        assert says, file.splitlines()[0]


def test_the_notice_goes_along() -> None:
    assert (ROOT / "booklogr/NOTICE").read_text() == (ROOT / "NOTICE").read_text()
    assert "COPY NOTICE" in (ROOT / "booklogr/Dockerfile").read_text()
