"""Tracked files must not leak a real home directory (R1, public repo).

Data files use /home/user, text uses ~. Paths like .dev/<inst>/home/data are fine.
"""
import os
import re
import subprocess
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HOME_RE = re.compile(rb"(?<![A-Za-z0-9_./-])/home/(?!user/)[a-z_][a-z0-9_-]*/")
TEXT_EXT = {".md", ".py", ".js", ".mjs", ".json", ".sh", ".txt", ".yml", ".yaml", ".html", ".css", ".toml", ""}


def tracked_files():
    out = subprocess.run(["git", "-C", ROOT, "ls-files", "-z"], capture_output=True, check=True).stdout
    return [p.decode() for p in out.split(b"\0") if p]


class PrivacyTest(unittest.TestCase):
    def test_no_real_home_paths(self):
        hits = []
        for rel in tracked_files():
            if os.path.splitext(rel)[1].lower() not in TEXT_EXT:
                continue
            path = os.path.join(ROOT, rel)
            if not os.path.isfile(path):
                continue
            with open(path, "rb") as f:
                for n, line in enumerate(f, 1):
                    if HOME_RE.search(line):
                        hits.append(f"{rel}:{n}")
        self.assertEqual(hits, [], "real home paths (use ~ or /home/user): " + ", ".join(hits[:20]))


if __name__ == "__main__":
    unittest.main()
