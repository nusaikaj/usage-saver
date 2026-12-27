#!/usr/bin/env python3
"""Search lecture notes and print only the pages that matter.

  notes.py outline FILE...                 list the pages and their titles
  notes.py find "search terms" FILE...     print the best matching pages
  notes.py read FILE --pages 3-5,9         print exact pages

Reads PDF, PPTX, DOCX, TXT and MD, and ZIP files holding any of these.
Nothing is extracted to disk or sent anywhere.
"""
import argparse, io, math, os, re, sys, zipfile
from collections import Counter
from xml.etree import ElementTree as ET

KINDS = (".pdf", ".pptx", ".docx", ".txt", ".md")
MAX_BYTES = 200 * 1024 * 1024
# Tamil and Sinhala vowel signs are not matched by \w, so add their blocks.
WORD = re.compile(r"[\w\u0B80-\u0BFF\u0D80-\u0DFF\u200d]+")
STOP = set("a an and are as at be by do does for from how i in is it of on or "
           "that the this to was what when which why with you".split())


def stem(w):
    if w.isascii() and len(w) > 4:
        for end in ("ization", "ing", "ies", "ed", "es", "s"):
            if w.endswith(end) and len(w) - len(end) >= 4:
                return w[:-len(end)]
    return w


def words(text):
    return [stem(w) for w in WORD.findall(text.lower()) if w not in STOP]


def chunks(text, size=1500):
    out, cur = [], ""
    for para in re.split(r"\n\s*\n", text):
        while len(para) > size:
            if cur:
                out.append(cur)
                cur = ""
            cut = para.rfind(" ", 0, size)
            cut = cut if cut > 0 else size
            out.append(para[:cut])
            para = para[cut:].lstrip()
        if cur and len(cur) + len(para) > size:
            out.append(cur)
            cur = ""
        cur = f"{cur}\n\n{para}" if cur else para
    return out + [cur] if cur.strip() else out


def xml_lines(data):
    lines = []
    for p in ET.fromstring(data).iter():
        if p.tag.endswith("}p"):
            t = "".join(x.text or "" for x in p.iter() if x.tag.endswith("}t"))
            if t.strip():
                lines.append(t.strip())
    return lines


def parse(name, data):
    ext = os.path.splitext(name)[1].lower()
    if ext == ".pdf":
        try:
            from pypdf import PdfReader
        except ImportError:
            raise RuntimeError("PDF support needs pypdf: pip install pypdf")
        return [(p.extract_text() or "").strip() for p in PdfReader(io.BytesIO(data)).pages]
    if ext == ".pptx":
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            slides = [n for n in z.namelist() if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)]
            slides.sort(key=lambda n: int(re.search(r"\d+", n).group()))
            return ["\n".join(xml_lines(z.read(n))) for n in slides]
    if ext == ".docx":
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            return chunks("\n\n".join(xml_lines(z.read("word/document.xml"))))
    return chunks(data.decode("utf-8", "replace"))


def load(paths):
    """Return [(file name, page number, text)]."""
    pages, total = [], 0

    def add(name, data):
        try:
            found = parse(name, data)
        except Exception as e:
            print(f"! Could not read {name}: {e}", file=sys.stderr)
            return
        pages.extend((name, i, t) for i, t in enumerate(found, 1))

    for path in paths:
        if path.lower().endswith(".zip"):
            with zipfile.ZipFile(path) as z:
                for info in z.infolist():
                    base = os.path.basename(info.filename)
                    if (not base or base.startswith(".") or "__MACOSX" in info.filename
                            or not base.lower().endswith(KINDS)):
                        continue
                    total += info.file_size
                    if total > MAX_BYTES:
                        sys.exit("The ZIP is over 200 MB unpacked. Split it up.")
                    add(info.filename, z.read(info))
        elif path.lower().endswith(KINDS):
            with open(path, "rb") as f:
                add(os.path.basename(path), f.read())
        else:
            print(f"! Skipped {path}: unsupported type", file=sys.stderr)
    if not pages:
        sys.exit("No readable notes found.")
    return pages


def titles(pages):
    """First line of each page that is not a repeated header or a page number."""
    def key(line):  # "3 Year 03" and "4 Year 03" are the same header
        return " ".join(re.sub(r"\d+", " ", line).split())

    seen, count = Counter(), Counter(f for f, _, _ in pages)
    for f, _, t in pages:
        seen.update({(f, key(l)) for l in t.splitlines()})
    out = []
    for f, _, t in pages:
        lines = [l.strip() for l in t.splitlines() if re.search(r"[^\W\d]", l)]
        own = [l for l in lines if count[f] < 4 or seen[f, key(l)] <= count[f] / 2]
        out.append((own or lines or ["(no text: scanned page or picture)"])[0][:80])
    return out


def rank(query, pages, heads, split=words):
    """BM25, with words in the page title counted three times."""
    docs = [Counter(split(t) + split(h) * 2) for (_, _, t), h in zip(pages, heads)]
    sizes = [sum(d.values()) for d in docs]
    avg = sum(sizes) / len(docs) or 1
    terms, scores = set(split(query)), []
    df = {q: sum(q in d for d in docs) for q in terms}
    for d, n in zip(docs, sizes):
        s = 0.0
        for q in terms:
            if d[q]:
                idf = math.log(1 + (len(docs) - df[q] + .5) / (df[q] + .5))
                s += idf * d[q] * 2.5 / (d[q] + 1.5 * (.25 + .75 * n / avg))
        scores.append(s)
    order = sorted(range(len(pages)), key=lambda i: -scores[i])
    return [i for i in order if scores[i] > 0 and scores[i] >= .3 * scores[order[0]]]


def show(chosen, pages, limit):
    used = 0
    for i in chosen:
        f, n, t = pages[i]
        part = t[:limit - used]
        if not part and t:
            print(f"\n(Length limit reached. Not shown: {f}, page {n})")
            continue
        used += len(part)
        print(f"\n=== {f}, page {n} ===\n{part or '(no text on this page)'}")
        if len(part) < len(t):
            print("(page cut here)")
    total = sum(len(t) for _, _, t in pages) or 1
    print(f"\n[Read {used:,} of {total:,} characters, {100 * used / total:.0f}% of these notes]")


def main():
    ap = argparse.ArgumentParser(description="Search lecture notes.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    o = sub.add_parser("outline"); o.add_argument("files", nargs="+")
    f = sub.add_parser("find"); f.add_argument("query"); f.add_argument("files", nargs="+")
    f.add_argument("-k", type=int, default=4, help="pages to show (default 4)")
    r = sub.add_parser("read"); r.add_argument("files", nargs="+")
    r.add_argument("--pages", required=True); r.add_argument("--file", default="", help="part of a file name in a ZIP")
    for p in (f, r):
        p.add_argument("--max-chars", type=int, default=8000)
    a = ap.parse_args()
    pages = load(a.files)

    if a.cmd == "outline":
        last = None
        for (name, n, _), h in zip(pages, titles(pages)):
            if name != last:
                print(f"\n{name}")
                last = name
            print(f"  {n}. {h}")
    elif a.cmd == "find":
        hits = rank(a.query, pages, titles(pages))[:a.k]
        if not hits:
            print("No matching page. Try other words, or run outline.")
        else:
            show(hits, pages, a.max_chars)
    else:
        want = set()
        for bit in a.pages.split(","):
            if not re.fullmatch(r"\s*\d+(-\d+)?\s*", bit):
                sys.exit("Write pages like 3-5,9")
            lo, _, hi = bit.partition("-")
            want |= set(range(int(lo), min(int(hi or lo), 100000) + 1))
        pick = [i for i, (name, n, _) in enumerate(pages) if n in want and a.file.lower() in name.lower()]
        if pick:
            show(pick, pages, a.max_chars)
        else:
            print("Those pages are not in these notes.")
    blank = sum(not t for _, _, t in pages)
    if blank:
        print(f"[{blank} of {len(pages)} pages have no text. They may be scans or pictures.]")


if __name__ == "__main__":
    main()
