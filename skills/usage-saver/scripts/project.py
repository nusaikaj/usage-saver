#!/usr/bin/env python3
"""Search a code project and print only the parts that matter.

  project.py map PROJECT                          list files, sizes and main names
  project.py find "login error token" PROJECT     print the best matching code
  project.py read PROJECT --file app.py --lines 10-40

PROJECT is a folder or a ZIP. Nothing is extracted, run or sent anywhere.
Dependencies, build output, lock files, binaries and secret files are skipped.
Notebook outputs are dropped, and values that look like keys are hidden.
"""
import argparse, ast, json, os, re, sys, zipfile
from notes import rank, stem

SKIP_DIRS = set("node_modules .git .hg .svn venv .venv env __pycache__ dist build out target .next .nuxt "
                ".idea .vscode vendor coverage .cache .pytest_cache .mypy_cache .ipynb_checkpoints "
                "site-packages Pods .gradle .dart_tool __MACOSX".split())
SKIP_FILES = set("package-lock.json yarn.lock pnpm-lock.yaml poetry.lock pipfile.lock composer.lock "
                 "cargo.lock uv.lock credentials.json secrets.json id_rsa id_ed25519 .ds_store .npmrc .netrc".split())
SECRET = re.compile(r"^\.env(\.|$)|\.(pem|key|p12|pfx|jks|keystore)$|service[-_]?account.*\.json$", re.I)
CODE = set(".py .ipynb .js .jsx .ts .tsx .mjs .cjs .vue .svelte .html .css .scss .java .kt .c .h .cpp .hpp .cc "
           ".cs .go .rs .rb .php .swift .dart .r .sql .sh .ps1 .md .txt .json .yml .yaml .toml .ini .cfg .xml "
           ".gradle .prisma .graphql".split())
NAMES = {"dockerfile", "makefile", "procfile"}
MAX_FILE, MAX_TOTAL = 400_000, 100_000_000
KEYS = re.compile(r"\b(sk-[\w-]{16,}|gh[pousr]_\w{20,}|github_pat_\w{20,}|AKIA[0-9A-Z]{16}|AIza[\w-]{30,}|xox[abp]-[\w-]{10,})")
ASSIGN = re.compile(r"""((?:api_?key|secret|passwd|password|token)\w*["']?\s*[:=]\s*)(["'])[^"'\s]{8,}\2""", re.I)
DEF = re.compile(r"^\s{0,4}(?:export\s+|default\s+|public\s+|private\s+|protected\s+|static\s+|async\s+|final\s+|abstract\s+)*"
                 r"(?:function\*?|class|interface|enum|struct|trait|impl|func|fn|def|type|module)\s+([A-Za-z_$][\w$]*)"
                 r"|^(?:export\s+)?(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s*)?(?:\(|function|\w+\s*=>)"
                 r"|^\s*(?:app|router)\.(?:get|post|put|patch|delete|use)\(\s*[\"'`]([^\"'`]+)"
                 r"|^#{1,3}\s+(.+)")


def code_words(text):
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text.replace("_", " "))
    return [stem(w) for w in re.findall(r"\w{2,}", text.lower())]


def wanted(path, size):
    parts = path.replace("\\", "/").split("/")
    name = parts[-1].lower()
    if set(parts[:-1]) & SKIP_DIRS or name in SKIP_FILES or SECRET.search(name):
        return False
    if name.endswith((".min.js", ".min.css", ".map")) or not name:
        return False
    if os.path.splitext(name)[1] not in CODE and name not in NAMES:
        return False
    return size <= MAX_FILE or name.endswith(".ipynb")


def clean(path, data):
    text = data.decode("utf-8", "replace").replace("\r\n", "\n")
    if path.endswith(".ipynb"):
        try:
            cells = json.loads(text)["cells"]
        except (ValueError, KeyError, TypeError):
            return ""
        out = []
        for i, c in enumerate(cells, 1):
            src = c.get("source", "")
            out.append(f"# --- cell {i} ({c.get('cell_type')}) ---\n" + (src if isinstance(src, str) else "".join(src)))
        text = "\n".join(out)
    return ASSIGN.sub(r"\1\2[hidden]\2", KEYS.sub("[hidden]", text))


def load(root):
    files, skipped, total = {}, 0, 0
    if os.path.isdir(root):
        def items():
            for d, ds, fs in os.walk(root):
                ds[:] = sorted(x for x in ds if x not in SKIP_DIRS)
                for f in sorted(fs):
                    p = os.path.join(d, f)
                    if not os.path.islink(p):
                        yield os.path.relpath(p, root), os.path.getsize(p), lambda p=p: open(p, "rb").read()
        entries, z = items(), None
    elif zipfile.is_zipfile(root):
        z = zipfile.ZipFile(root)
        entries = ((i.filename, i.file_size, lambda i=i: z.read(i)) for i in z.infolist() if not i.is_dir())
    else:
        sys.exit("Give a project folder or a ZIP file.")
    for path, size, read in entries:
        if not wanted(path, size):
            skipped += 1
            continue
        total += size
        if total > MAX_TOTAL:
            sys.exit("The project is over 100 MB of text. Zip only the part you need.")
        text = clean(path, read())
        if text.strip():
            files[path.replace("\\", "/")] = text
    if not files:
        sys.exit("No code files found.")
    return files, skipped


def marks(path, text):
    """[(line number, name)] where functions, classes, routes, headings and cells start."""
    if path.endswith(".py"):
        try:
            found = []
            for n in ast.parse(text).body:
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    found.append((min([n.lineno] + [d.lineno for d in n.decorator_list]), n.name))
                    if isinstance(n, ast.ClassDef):
                        found += [(min([m.lineno] + [d.lineno for d in m.decorator_list]), f"{n.name}.{m.name}")
                                  for m in n.body if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))]
            return found
        except (SyntaxError, ValueError):
            pass
    found = []
    for i, line in enumerate(text.split("\n"), 1):
        cell = re.match(r"# --- (cell \d+)", line) if path.endswith(".ipynb") else None
        if cell:
            found.append((i, cell.group(1)))
        elif not path.endswith((".ipynb", ".json", ".txt", ".yml", ".yaml", ".css")):
            m = DEF.match(line)
            if m:
                found.append((i, next(g for g in m.groups() if g).strip()[:60]))
    return found


def blocks(files, most=80):
    """Split files at definitions, then into pieces of at most `most` lines."""
    out = []
    for path, text in files.items():
        lines = text.split("\n")
        starts = [(1, "")] + [m for m in marks(path, text) if m[0] > 1]
        first = [m for m in marks(path, text) if m[0] == 1]
        if first:
            starts[0] = first[0]
        merged = []
        for start, name in starts:  # join very small pieces to the one before
            if merged and start - merged[-1][0] < 4:
                merged[-1][1].append(name)
            else:
                merged.append([start, [name] if name else []])
        for (start, names), nxt in zip(merged, merged[1:] + [[len(lines) + 1, []]]):
            for a in range(start, nxt[0], most):
                b = min(a + most, nxt[0]) - 1
                body = "\n".join(lines[a - 1:b]).rstrip()
                if body.strip():
                    out.append((path, (a, b), body, ", ".join(names)))
    return out


def main():
    ap = argparse.ArgumentParser(description="Search a code project.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("map"); m.add_argument("project"); m.add_argument("--file", default="")
    f = sub.add_parser("find"); f.add_argument("query"); f.add_argument("project")
    f.add_argument("-k", type=int, default=5, help="pieces to show (default 5)")
    r = sub.add_parser("read"); r.add_argument("project"); r.add_argument("--file", required=True); r.add_argument("--lines", default="")
    for p in (m, f, r):
        p.add_argument("--max-chars", type=int, default=9000)
    a = ap.parse_args()
    files, skipped = load(a.project)
    total, used = sum(map(len, files.values())), 0

    def emit(head, body):
        nonlocal used
        part = body[:max(0, a.max_chars - used)]
        used += len(part)
        print(f"\n=== {head} ===\n{part}" if part else f"\n(Length limit reached. Not shown: {head})")
        if part and len(part) < len(body):
            print("(cut here)")

    if a.cmd == "map":
        size = 0
        shown = [p for p in files if a.file in p]
        for n, p in enumerate(shown):
            names = [x for _, x in marks(p, files[p]) if "." not in x or not p.endswith(".py")]
            row = f"{p} ({files[p].count(chr(10)) + 1} lines)" + (": " + ", ".join(names[:12]) if names else "")
            row += f" +{len(names) - 12} more" if len(names) > 12 else ""
            size += len(row) + 1
            if size > a.max_chars:
                print(f"... {len(shown) - n} more files. Narrow it with --file FOLDER.")
                break
            print(row)
        print(f"\n[{len(files)} files, {total:,} characters. Skipped {skipped} other files.]")
        return
    if a.cmd == "find":
        parts = blocks(files)
        pages = [(p, w, t) for p, w, t, _ in parts]
        heads = [f"{p} {names}" for p, _, _, names in parts]
        hits = rank(a.query, pages, heads, code_words)[:a.k]
        if not hits:
            print("No matching code. Try other words, or run map.")
            return
        for i in hits:
            p, (x, y), t = pages[i]
            emit(f"{p}, lines {x}-{y}", t)
    else:
        match = [p for p in files if p == a.file] or [p for p in files if p.endswith("/" + a.file)] or [p for p in files if a.file in p]
        if len(match) != 1:
            sys.exit("Several files match: " + ", ".join(match[:10]) if match else "That file was not found or was skipped.")
        lines = files[match[0]].split("\n")
        if a.lines and not re.fullmatch(r"\d+(-\d+)?", a.lines):
            sys.exit("Write lines like 10-40")
        x, _, y = (a.lines or f"1-{len(lines)}").partition("-")
        x, y = max(1, int(x)), min(int(y or x), len(lines))
        emit(f"{match[0]}, lines {x}-{y}", "\n".join(lines[x - 1:y]))
    print(f"\n[Read {used:,} of {total:,} characters, {100 * used / total:.1f}% of this project's code]")


if __name__ == "__main__":
    main()
