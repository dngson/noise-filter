import re
import tomllib
from pathlib import Path

import noise_filter
from noise_filter.ui import texts

ROOT = Path(__file__).resolve().parent.parent


def test_version_is_major_minor_patch():
    assert re.fullmatch(r"\d+\.\d+\.\d+", noise_filter.__version__)


def test_pyproject_reads_version_from_package():
    data = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert "version" not in data["project"]
    assert "version" in data["project"]["dynamic"]
    assert data["tool"]["setuptools"]["dynamic"]["version"] == {"attr": "noise_filter.__version__"}


def test_title_shows_version():
    assert texts.APP_TITLE == f"{texts.APP_NAME} {noise_filter.__version__}"


def test_changelog_has_current_version():
    assert f"## [{noise_filter.__version__}]" in (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")


def test_version_tuple_matches_string():
    from noise_filter.version_info import file_version
    major, minor, patch = (int(x) for x in noise_filter.__version__.split("."))
    assert file_version() == (major, minor, patch, 0)
