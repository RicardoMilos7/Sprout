"""Publish real game API/search output and editable tutorials at one URL per release.

Build a version from its own checkout and compiler pin. Assemble the independently
built versions without changing an older release's URLs. No engine needed by the reader.
"""
import argparse
from html import escape
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import quote, urlsplit

from toolchain import ROOT, compiler

GUIDE = Path("docs/guide")
SOURCE = "https://github.com/RicardoMilos7/Sprout/blob/"
RELEASE = re.compile(r"v?(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)(?:[-+][0-9A-Za-z][0-9A-Za-z.+-]*)?")
COMMIT = re.compile(r"[a-f0-9]{40}")
STYLE = """
:root{color-scheme:light dark;--bg:#fcfcf7;--fg:#202720;--muted:#46564b;--tile:#edf2e8;--accent:#286338}
@media(prefers-color-scheme:dark){:root{--bg:#101511;--fg:#e1eadc;--muted:#aec0b0;--tile:#202922;--accent:#9adfa6}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:17px/1.65 system-ui,sans-serif}
header,footer{border-block-end:1px solid var(--muted);padding:1rem max(1.2rem,calc((100vw - 72ch)/2))}
header a,nav a{display:inline-block;margin:.15rem 1rem .15rem 0}main{max-width:76ch;padding:1.6rem 1.2rem 4rem;margin:auto}
h1,h2{line-height:1.15;letter-spacing:-.03em}h1{font-size:clamp(2rem,7vw,3.8rem)}h2{margin-top:2rem}
a{color:var(--accent);text-underline-offset:.18em}a:focus-visible{outline:3px solid currentColor;outline-offset:3px}
code,pre{font: .92em/1.5 ui-monospace,monospace;background:var(--tile);border-radius:4px}pre{padding:1rem;overflow:auto}
code{overflow-wrap:anywhere}pre code{overflow-wrap:normal}table{border-collapse:collapse;display:block;overflow:auto}
th,td{padding:.4rem .8rem;text-align:left;border-bottom:1px solid var(--muted)}
 small,footer{color:var(--muted)}.skip:not(:focus){position:absolute;left:-10000px}
"""


def git(root, *args):
    return subprocess.check_output(["git", "-C", root, *args], text=True).strip()


def valid_version(name):
    if name != "dev" and not RELEASE.fullmatch(name):
        raise ValueError(f"expected a release version like v1.2.3 or dev: {name!r}")
    return name


def discover(root, releases):
    """Read published release tags from GitHub, not similarly named branches or draft tags."""
    entries = [{"version": "dev", "commit": git(root, "rev-parse", "HEAD")}]
    seen = {"dev"}
    for record in releases:
        if record["draft"]:
            continue
        name = valid_version(record["tag_name"])
        if name in seen:
            raise ValueError(f"duplicate release URL: {name}")
        seen.add(name)
        commit = git(root, "rev-parse", "--verify", f"refs/tags/{name}^{{commit}}")
        if not COMMIT.fullmatch(commit):
            raise ValueError(f"invalid commit for {name}")
        entries.append({"version": name, "commit": commit})
    return entries


def page(title, nav, body, footer):
    return (f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" '
            f'content="width=device-width, initial-scale=1"><title>{escape(title)} · Sprout</title>'
            f'<style>{STYLE}</style><body><a class="skip" href="#content">Skip to content</a>'
            f'<header><nav aria-label="Game guide">{nav}</nav></header><main id="content">{body}'
            f'</main><footer>{footer}</footer></body></html>')


def page_name(md):
    return "index.html" if md.name == "README.md" else md.stem + ".html"


def rewrite(doc, root, source_md, commit):
    """Keep guide pages offline, point other source links to the exact release, never to main."""
    if isinstance(doc, list):
        for item in doc:
            rewrite(item, root, source_md, commit)
    elif isinstance(doc, dict):
        if doc.get("t") == "Link":
            target = doc["c"][2]
            url = urlsplit(target[0])
            if url.scheme:
                if url.scheme not in {"https", "http"} or not url.netloc:
                    raise ValueError(f"unsupported documentation link: {target[0]}")
                return
            if url.netloc or url.query or url.path.startswith("/"):
                raise ValueError(f"expected a relative documentation link: {target[0]}")
            if url.path:
                dest = (source_md.parent / url.path).resolve()
                if not dest.is_relative_to(root) or not dest.is_file():
                    raise ValueError(f"missing documentation target in {source_md}: {target[0]}")
                target[0] = (page_name(dest) if dest.parent == root / GUIDE and dest.suffix == ".md"
                             else SOURCE + commit + "/" + quote(dest.relative_to(root).as_posix()))
                if url.fragment:
                    target[0] += "#" + url.fragment
        else:
            for item in doc.values():
                rewrite(item, root, source_md, commit)


def guide_html(root, md, commit):
    # Pandoc parses real Markdown (nested links, tables and code fences); do not
    # expand raw HTML, filters or includes supplied by documentation content.
    tree = subprocess.check_output(["pandoc", "--sandbox", "-f", "gfm-raw_html", "-t", "json"],
                                   input=md.read_bytes())
    doc = json.loads(tree)
    rewrite(doc, root, md, commit)
    return subprocess.check_output(["pandoc", "--sandbox", "-f", "json", "-t", "html5", "--wrap=none"],
                                   input=json.dumps(doc).encode()).decode()


def check_search(api):
    source = (api / "search-index.js").read_text(encoding="utf-8").strip()
    prefix = "window.CARROT_DOC_INDEX = "
    if not source.startswith(prefix) or not source.endswith(";"):
        raise ValueError("the compiler's search index was not generated as expected")
    entries = json.loads(source[len(prefix):-1])
    missing = {"Query", "Commands", "Transform"} - {row["n"] for row in entries}
    if missing:
        raise ValueError(f"missing public API in generated search index: {missing}")
    for row in entries:
        target = urlsplit(row["u"])
        path = (api / target.path).resolve()
        if target.scheme or target.netloc or not path.is_relative_to(api) or not path.is_file():
            raise ValueError(f"unresolvable API search result: {row['u']}")
    return len(entries)


def build(root, version, out, carrot):
    valid_version(version)
    commit = git(root, "rev-parse", "HEAD")
    if version != "dev" and git(root, "rev-parse", "--verify", f"refs/tags/{version}^{{commit}}") != commit:
        raise ValueError("release tag does not point to this checkout")
    if version != "dev" and git(root, "status", "--porcelain", "--untracked-files=normal", "--",
                                "docs/guide", "packages", "toolchain/carrot.json", "carrot.toml", "carrot.lock"):
        raise ValueError("release documentation must be built from unmodified package and guide sources")
    out.mkdir(parents=True, exist_ok=False)
    exe, receipt = compiler(carrot)
    api = out / "api"
    subprocess.run([exe, "doc", "packages/game", "-o", api], cwd=root, check=True)
    count = check_search(api)
    nav = ('<strong>Sprout</strong> · <a href="index.html">Game guide</a>'
           '<a href="api/index.html">Search game API</a><a href="../index.html">All versions</a>')
    footer = f'{escape(version)} · <a href="https://github.com/RicardoMilos7/Sprout/commit/{commit}">{commit[:12]}</a> · generated from this source'
    for md in sorted((root / GUIDE).glob("*.md")):
        title = md.read_text(encoding="utf-8").splitlines()[0].removeprefix("# ")
        (out / page_name(md)).write_text(page(title, nav, guide_html(root, md, commit), footer), encoding="utf-8")
    (out / "version.json").write_text(json.dumps({"version": version, "commit": commit, "compiler": receipt,
                                                 "search_entries": count}, indent=2) + "\n", encoding="utf-8")
    print(f"{version} {commit}: {count} searchable symbols, {len(list(out.glob('*.html')))} guide pages")


def index(site, versions):
    """Do not publish an incomplete version tree if an older build or artifact is missing."""
    rows = []
    for item in versions:
        name, commit = valid_version(item["version"]), item["commit"]
        doc = site / name
        actual = json.loads((doc / "version.json").read_text(encoding="utf-8"))
        if (not COMMIT.fullmatch(commit) or actual["version"] != name or actual["commit"] != commit
                or not (doc / "index.html").is_file() or not (doc / "api/index.html").is_file()):
            raise ValueError(f"versioned site does not match the requested release: {name}")
        title = "Development (main)" if name == "dev" else escape(name)
        rows.append(f'<li><a href="{name}/index.html">{title}</a> · '
                    f'<a href="{name}/api/index.html">Search API</a> <small>{commit[:12]}</small></li>')
    body = ('<h1>Build a game with Sprout</h1><p>Choose the engine version you use. Its tutorials and '
            'searchable Carrot API come from the same commit.</p><ul>' + ''.join(rows) + '</ul>')
    (site / "index.html").write_text(page("Game guides", '<strong>Sprout · documentation</strong>', body,
                                         'Offline-friendly · no account or external scripts required.'), encoding="utf-8")
    (site / ".nojekyll").touch()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="action", required=True)
    select = subs.add_parser("versions")
    select.add_argument("releases", type=Path, help="published GitHub releases as a JSON array")
    build_cmd = subs.add_parser("build")
    build_cmd.add_argument("version")
    build_cmd.add_argument("destination", type=Path, help="new directory for this one version")
    build_cmd.add_argument("--compiler")
    landing = subs.add_parser("index")
    landing.add_argument("site", type=Path)
    landing.add_argument("versions", type=Path)
    args = parser.parse_args()
    if args.action == "versions":
        print(json.dumps(discover(ROOT, json.loads(args.releases.read_text(encoding="utf-8")))))
    elif args.action == "build":
        build(ROOT, args.version, args.destination.resolve(), args.compiler)
    elif args.action == "index":
        index(args.site.resolve(), json.loads(args.versions.read_text(encoding="utf-8")))
