import json, os, subprocess, sys, tempfile, unittest, zipfile

SCRIPT = os.path.join(os.path.dirname(__file__), "..", "skills", "usage-saver", "scripts", "project.py")
FILES = {
    "app/auth.py": "import jwt\n\nAPI_KEY = \"abcd1234efgh5678\"\n\n\ndef verify_token(token):\n    return jwt.decode(token)\n\n\ndef hash_password(raw):\n    return raw[::-1]\n",
    "app/chat.js": "export function sendMessage(room, text) {\n  socket.emit('message', { room, text });\n}\n\n\n\nconst joinRoom = (id) => {\n  socket.join(id);\n};\n",
    "work.ipynb": json.dumps({"cells": [{"cell_type": "code", "source": ["model.fit(X)\n"], "outputs": [{"text": "HUGEOUTPUT"}]}]}),
    ".env": "SECRET=topsecretvalue",
    "node_modules/x/index.js": "function verifyToken() {}",
    "package-lock.json": "{}",
}


def run(*args):
    return subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, text=True)


class Project(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.zip = os.path.join(d.name, "p.zip")
        with zipfile.ZipFile(self.zip, "w") as z:
            for name, text in FILES.items():
                z.writestr("demo/" + name, text)
        self.dir = os.path.join(d.name, "src")
        with zipfile.ZipFile(self.zip) as z:
            z.extractall(self.dir)

    def test_find_in_zip_and_folder(self):
        for src in (self.zip, self.dir):
            out = run("find", "verify token", src, "-k", "1").stdout
            self.assertIn("app/auth.py, lines 6-", out)
            self.assertNotIn("hash_password", out)

    def test_camel_case(self):
        self.assertIn("chat.js", run("find", "send message", self.zip, "-k", "1").stdout)

    def test_map_skips_and_names(self):
        out = run("map", self.zip).stdout
        self.assertIn("verify_token, hash_password", out)
        self.assertIn("joinRoom", out)
        for hidden in (".env", "node_modules", "package-lock"):
            self.assertNotIn(hidden, out)

    def test_secrets_and_outputs_hidden(self):
        self.assertIn('API_KEY = "[hidden]"', run("read", self.zip, "--file", "auth.py").stdout)
        nb = run("read", self.zip, "--file", "work.ipynb").stdout
        self.assertIn("model.fit(X)", nb)
        self.assertNotIn("HUGEOUTPUT", nb)
        self.assertIn("not found or was skipped", run("read", self.zip, "--file", ".env").stderr)

    def test_read_lines(self):
        out = run("read", self.zip, "--file", "app/auth.py", "--lines", "6-7").stdout
        self.assertIn("def verify_token", out)
        self.assertNotIn("import jwt", out)


if __name__ == "__main__":
    unittest.main()
