import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_the_policy_is_enforced_and_no_page_relies_on_inline_handlers() -> None:
    headers = json.loads((ROOT / "vercel.json").read_text())["headers"][0]["headers"]
    values = {header["key"]: header["value"] for header in headers}

    assert "Content-Security-Policy-Report-Only" not in values
    assert "default-src 'self'" in values["Content-Security-Policy"]
    for page in [ROOT / "frontend/index.html", *(ROOT / "frontend/public").glob("*.html")]:
        assert not re.search(r"\son[a-z]+\s*=", page.read_text()), page.name
