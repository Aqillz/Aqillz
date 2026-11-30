"""Update the README demo list from public GitHub repository websites.

Edit projects.json to set display names, descriptions, featured order, or exclusions.
Public owner repositories with an HTTPS website or GitHub Pages are discovered
automatically. Run this script from any working directory with Python 3.
"""

import html
import json
import os
import re
from itertools import count
from pathlib import Path
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen

OWNER = "Aqillz"
ROOT = Path(__file__).resolve().parent.parent
START = "<!-- demos:start -->"
END = "<!-- demos:end -->"
GROUPS = ("Apps and systems", "Machine learning and data", "More demos")


def public_repositories():
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "Aqillz-profile-demo-sync",
    }
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"

    for page in count(1):
        url = f"https://api.github.com/users/{OWNER}/repos?type=owner&per_page=100&page={page}"
        with urlopen(Request(url, headers=headers), timeout=20) as response:
            repositories = json.load(response)
        if not isinstance(repositories, list):
            raise ValueError("Expected a list of public repositories from GitHub")
        yield from repositories
        if len(repositories) < 100:
            return


def demo_url(repository):
    homepage = (repository.get("homepage") or "").strip()
    try:
        url = urlsplit(homepage)
        if (
            url.scheme == "https"
            and url.hostname
            and "." in url.hostname
            and not url.username
            and not url.password
        ):
            return quote(homepage, safe=":/?#[]@!$&'*+,;=%~")
    except ValueError:
        pass
    if repository["has_pages"]:
        return f"https://{OWNER.lower()}.github.io/{quote(repository['name'])}/"
    return None


def markdown_text(text):
    return re.sub(r"([\\{}\[\]*_\x60])", r"\\\1", html.escape(" ".join(text.split()), quote=False))


def project_list(repositories, config):
    excluded = {OWNER.lower(), *(name.lower() for name in config["excluded"])}
    projects = {}
    for repository in repositories:
        name = repository["name"]
        key = name.lower()
        if key in excluded or repository["private"] or repository["fork"] or repository["archived"]:
            continue
        demo = demo_url(repository)
        if not demo:
            continue

        notes = config["projects"].get(key, {})
        title = notes.get("title") or name.replace("-", " ").replace("_", " ").title()
        source = f"https://github.com/{OWNER}/{quote(name)}"
        row = f"- **[{markdown_text(title)}]({demo})** · [Source code]({source})"
        if notes.get("summary"):
            row += f"\\\n  {markdown_text(notes['summary'])}"

        group = notes.get("group", "More demos")
        if group not in GROUPS:
            raise ValueError(f"Unknown project group for {name}: {group}")
        projects[key] = (title.casefold(), group, row)

    featured = [projects.pop(name.lower()) for name in config["featured"] if name.lower() in projects]
    blocks = ["### Start here\n\n" + "\n\n".join(project[2] for project in featured)] if featured else []
    for group in GROUPS:
        rows = [row for _, category, row in sorted(projects.values()) if category == group]
        if rows:
            label = f"{len(rows)} demo" + ("s" if len(rows) != 1 else "")
            summary = f"<summary><strong>{group}</strong> · {label}</summary>"
            blocks.append(f"<details>\n{summary}\n\n" + "\n\n".join(rows) + "\n\n</details>")
    return "\n\n".join(blocks) or "No public demos are listed yet."


def update_readme(readme, demos):
    if readme.count(START) != 1 or readme.count(END) != 1 or readme.index(START) > readme.index(END):
        raise ValueError("README needs one ordered pair of demo markers")
    before, _, remainder = readme.partition(START)
    _, _, after = remainder.partition(END)
    return f"{before}{START}\n\n{demos}\n\n{END}{after}"


def main():
    config = json.loads((ROOT / ".github" / "projects.json").read_text(encoding="utf-8"))
    path = ROOT / "README.md"
    original = path.read_text(encoding="utf-8")
    updated = update_readme(original, project_list(public_repositories(), config))
    if updated != original:
        path.write_text(updated, encoding="utf-8", newline="\n")
        print("Updated demo links in README.md")
    else:
        print("Demo list is up to date")


if __name__ == "__main__":
    main()
