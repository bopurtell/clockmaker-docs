"""Assemble version-pinned public documentation and build the portal."""
import argparse
from html import escape
from pathlib import Path
import posixpath
import re
import shutil
import subprocess
import tempfile
from urllib.parse import urlsplit

import yaml

ROOT = Path(__file__).resolve().parents[1]
LINK = re.compile(r'(!?\[[^\]]*\]\()([^\s)]+)([^)\n]*\))')


def git(directory, *args):
    return subprocess.check_output(["git", "-C", str(directory), *args])


def snapshot(project, version, revision, checkout, destination):
    repository = project["repository"]
    base = f"https://github.com/bopurtell/{repository}"
    files = set(git(checkout, "ls-tree", "-r", "--name-only", revision).decode().splitlines())
    version_sections = project.get("version_sections", {}).get(version, project["sections"])
    sections = {name: list(paths) for name, paths in version_sections.items()}
    for name, paths in project.get("extra_sections", {}).get(version, {}).items():
        sections.setdefault(name, []).extend(paths)
    selected = {path for paths in sections.values() for path in paths}
    missing = selected - files
    if missing:
        raise ValueError(f"{repository}/{version}: missing {sorted(missing)}")
    mapped = {path: path for path in selected}
    mapped["README.md"] = "index.md"
    mapped["docs/README.md"] = "guide-index.md"
    archive_note = project.get("archived_versions", {}).get(version)

    def archive_notice(page):
        if not archive_note:
            return ""
        current = destination.parent / project.get("latest", "dev") / "index.md"
        link = posixpath.relpath(current, page.parent)
        return (
            "---\nsearch:\n  exclude: true\n---\n\n"
            f"> **Archived documentation.** {archive_note} "
            f"[Current {project['title']} documentation]({link}).\n\n"
        )
    # Keep original paths for other pages so source links remain easy to trace.
    def rewrite(text, source):
        def replace(match):
            prefix, target, suffix = match.groups()
            url = urlsplit(target)
            if url.scheme or url.netloc or not url.path or url.path.startswith("/"):
                return match.group(0)
            resolved = posixpath.normpath(posixpath.join(posixpath.dirname(source), url.path))
            fragment = ("#" + url.fragment) if url.fragment else ""
            if resolved in mapped:
                target = posixpath.relpath(mapped[resolved], posixpath.dirname(mapped[source]) or ".") + fragment
            elif prefix.startswith("!") and resolved in files:
                asset = destination / resolved
                asset.parent.mkdir(parents=True, exist_ok=True)
                asset.write_bytes(git(checkout, "show", f"{revision}:{resolved}"))
                target = posixpath.relpath(resolved, posixpath.dirname(mapped[source]) or ".") + fragment
            else:
                kind = "blob" if resolved in files else "tree"
                target = f"{base}/{kind}/{revision}/{resolved}{fragment}"
            return prefix + target + suffix
        return LINK.sub(replace, text)

    titles = {}
    for path in sorted(selected):
        content = git(checkout, "show", f"{revision}:{path}").decode()
        title = next((line[2:] for line in content.splitlines() if line.startswith("# ")), Path(path).stem)
        titles[path] = title
        output = destination / mapped[path]
        output.parent.mkdir(parents=True, exist_ok=True)
        if path == "README.md":
            content = f"**Documentation version:** `{version}` · [Source revision]({base}/tree/{revision})\n\n" + content
            if archive_note:
                titles[path] = "Historical release overview"
        output.write_text(archive_notice(output) + rewrite(content, path))
    index = ["# Guide index"]
    for section, paths in sections.items():
        index.extend(["", f"## {section}", ""])
        index.extend(f"- [{titles[path]}]({mapped[path]})" for path in paths)
    guide_index = destination / "guide-index.md"
    guide_index.write_text(archive_notice(guide_index) + "\n".join(index) + "\n")
    relative = destination.relative_to(ROOT / ".generated/docs")
    return [{"Guide index": str(relative / "guide-index.md")}] + [
        {section: [{titles[path]: str(relative / mapped[path])} for path in paths]}
        for section, paths in sections.items()
    ]


def latest_redirects(projects):
    """Keep stable release URLs without duplicating indexed documentation."""
    for slug, project in projects.items():
        latest = project.get("latest") or project.get("legacy_latest")
        if not latest:
            continue
        directory = ROOT / "site" / slug
        aliases = ["latest"]
        if project.get("legacy_dev") and "dev" not in project["versions"]:
            aliases.append("dev")
        for alias in aliases:
            for source in (directory / latest).rglob("index.html"):
                target = directory / alias / source.relative_to(directory / latest)
                target.parent.mkdir(parents=True, exist_ok=True)
                url = escape(posixpath.relpath(source.parent, target.parent) + "/", quote=True)
                target.write_text(
                    '<!doctype html><html lang="en"><meta charset="utf-8">'
                    f'<title>Latest documentation</title><link rel="canonical" href="{url}">'
                    f'<meta http-equiv="refresh" content="0; url={url}">'
                    f'<p><a href="{url}">Open the latest release documentation</a></p></html>\n'
                )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", type=Path, help="Read pinned commits from sibling checkouts instead of cloning public repositories")
    parser.add_argument("--serve", action="store_true")
    args = parser.parse_args()
    generated = ROOT / ".generated"
    if generated.exists():
        shutil.rmtree(generated)
    shutil.copytree(ROOT / "docs", generated / "docs")
    config = yaml.safe_load((ROOT / "mkdocs.yml").read_text())
    projects = yaml.safe_load((ROOT / "sources.yml").read_text())
    nav = [{"Home": "index.md"}]
    with tempfile.TemporaryDirectory() as temporary:
        for slug, project in projects.items():
            repository = project["repository"]
            checkout = Path(temporary) / repository
            if args.local:
                workspace = args.local.resolve()
                checkout = workspace / repository
                if not checkout.exists() and repository == "cobalt":
                    checkout = workspace.parent / repository
            else:
                subprocess.run(["git", "clone", "--quiet", "--bare", "--filter=blob:none", f"https://github.com/bopurtell/{repository}.git", str(checkout)], check=True)
            project_dir = generated / "docs" / slug
            project_dir.mkdir()
            landing = [f"# {project['title']}", "", f"[Source repository](https://github.com/bopurtell/{repository})", "", "## Documentation versions", ""]
            branches = [{"Versions": f"{slug}/index.md"}]
            for version, revision in project["versions"].items():
                archive_note = project.get("archived_versions", {}).get(version)
                label = "Current documentation (development preview)" if version == "dev" else version
                if archive_note:
                    label = f"Archived release ({version})"
                landing.append(f"- [{label}]({version}/index.md)")
                if archive_note:
                    landing.append(f"  — {archive_note}")
                branches.append({label: snapshot(project, version, revision, checkout, project_dir / version)})
            if latest := project.get("latest"):
                landing.insert(4, f"[Latest release documentation](latest/index.md)")
                alias = project_dir / "latest"
                alias.mkdir()
                (alias / "index.md").write_text(f"# Latest release: {latest}\n\n[Open {project['title']} {latest} documentation](../{latest}/index.md).\n")
                branches.insert(1, {"Latest release": f"{slug}/latest/index.md"})
            else:
                landing.append("\nNo current tagged release documentation is available yet.")
            (project_dir / "index.md").write_text("\n".join(landing) + "\n")
            nav.append({project["title"]: branches})
    config["nav"] = nav
    config["docs_dir"] = str(generated / "docs")
    config["site_dir"] = str(ROOT / "site")
    output = generated / "mkdocs.yml"
    output.write_text(yaml.safe_dump(config, sort_keys=False))
    subprocess.run(["mkdocs", "serve" if args.serve else "build", "--strict", "-f", str(output)], check=True)
    if not args.serve:
        latest_redirects(projects)


if __name__ == "__main__":
    main()
