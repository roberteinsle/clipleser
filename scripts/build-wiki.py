"""Build the GitHub wiki from handbuch/ and fail on links that lead nowhere.

Usage: python3 scripts/build-wiki.py <target folder>
"""

import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "handbuch"
REPO_URL = "https://github.com/roberteinsle/clipleser"
# Link or image, target without a title.
LINK = re.compile(r"(!?)\[([^\]]*)\]\(([^)\s]+)\)")


def convert(page: Path, errors: list[str]) -> str:
    """Wiki pages have no file ending, and files of the repository need a full address."""

    def replace(match: re.Match[str]) -> str:
        image, text, target = match.groups()
        if target.startswith(("https://", "#")):
            return match[0]
        path, _, anchor = target.partition("#")
        file = (page.parent / path).resolve()
        if not file.exists() or not file.is_relative_to(ROOT):
            errors.append(f"{page.name}: {target}")
            return match[0]
        if path.startswith("../"):
            path = f"{REPO_URL}/blob/main/{file.relative_to(ROOT)}"
        elif not image:
            path = path.removesuffix(".md")
        return f"{image}[{text}]({path}{'#' + anchor if anchor else ''})"

    return LINK.sub(replace, page.read_text(encoding="utf-8"))


def build(target: Path) -> list[str]:
    errors: list[str] = []
    target.mkdir(parents=True, exist_ok=True)
    pages = sorted(SOURCE.glob("*.md"))
    sidebar = (SOURCE / "_Sidebar.md").read_text(encoding="utf-8")
    for page in pages:
        if not page.name.startswith("_") and f"({page.name})" not in sidebar:
            errors.append(f"_Sidebar.md: {page.name} is missing")
        (target / page.name).write_text(convert(page, errors), encoding="utf-8")
    shutil.copytree(SOURCE / "bilder", target / "bilder", dirs_exist_ok=True)
    return errors


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    if problems := build(Path(sys.argv[1])):
        sys.exit("Broken links:\n" + "\n".join(problems))
