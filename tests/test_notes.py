import io, os, subprocess, sys, tempfile, unittest, zipfile

SCRIPT = os.path.join(os.path.dirname(__file__), "..", "skills", "usage-saver", "scripts", "notes.py")
SAMPLE = os.path.join(os.path.dirname(__file__), "..", "examples", "sample-notes.pdf")


def run(*args):
    return subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, text=True, encoding="utf-8",
                          env={**os.environ, "PYTHONIOENCODING": "utf-8"})


class Notes(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def path(self, name, data):
        p = os.path.join(self.dir.name, name)
        with open(p, "wb") as f:
            f.write(data)
        return p

    def pptx(self, slides):
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as z:
            for i, t in enumerate(slides, 1):
                z.writestr(f"ppt/slides/slide{i}.xml",
                           f'<s xmlns:a="u"><a:p><a:r><a:t>{t}</a:t></a:r></a:p></s>')
        return b.getvalue()

    def first(self, out):
        return next(l for l in out.splitlines() if l.startswith("==="))

    def test_sample_questions(self):
        for query, page in (("overfitting prevent", 5), ("precision recall F1", 7),
                            ("random forest bagging", 9), ("k-means choose k", 11)):
            with self.subTest(query):
                self.assertIn(f"page {page} ", self.first(run("find", query, SAMPLE).stdout))

    def test_slides_keep_number_order(self):
        p = self.path("a.pptx", self.pptx([f"Topic{i}" for i in range(1, 13)]))
        self.assertIn("page 10 ", self.first(run("find", "topic10", p).stdout))

    def test_zip_and_file_filter(self):
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as z:
            z.writestr("../week1.txt", "Entropy measures disorder.")
            z.writestr("week2.pptx", self.pptx(["Hashing"]))
            z.writestr("photo.jpg", "x")
        p = self.path("n.zip", b.getvalue())
        self.assertIn("week2.pptx", self.first(run("find", "hashing", p).stdout))
        self.assertIn("Entropy", run("read", p, "--file", "week1", "--pages", "1").stdout)
        self.assertEqual(os.listdir(self.dir.name), ["n.zip"])

    def test_outline_skips_numbered_headers(self):
        slides = [f"{i} Year 03 Semester 02</a:t></a:r></a:p><a:p><a:r><a:t>{t}"
                  for i, t in enumerate(["Scaling", "Encoding", "Binning", "Selection", "Leakage"], 1)]
        out = run("outline", self.path("h.pptx", self.pptx(slides))).stdout
        self.assertIn("2. Encoding", out)
        self.assertNotIn("Year 03", out)

    def test_tamil(self):
        p = self.path("t.txt", ("மழை பற்றிய பாடம். " * 90 + "\n\n" + "நரம்பியல் வலை " * 100).encode())
        self.assertIn("நரம்பியல்", run("find", "நரம்பியல்", p).stdout)

    def test_no_match_bad_file_and_limit(self):
        p = self.path("a.txt", b"apple " * 200)
        bad = self.path("bad.pdf", b"not a pdf")
        self.assertIn("No matching page", run("find", "zebra", p).stdout)
        r = run("find", "apple", p, bad, "--max-chars", "100")
        self.assertIn("Could not read bad.pdf", r.stderr)
        self.assertIn("Read 100 of", r.stdout)


if __name__ == "__main__":
    unittest.main()
