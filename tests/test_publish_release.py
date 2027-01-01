"""scripts/publish-release.sh against a made-up `gh`, whose uploads fail as GitHub's did on 2026-12-31: the old file is gone, the new one is not there."""
import hashlib, os, pathlib, subprocess, tempfile, textwrap, unittest

SCRIPT = pathlib.Path(__file__).resolve().parent.parent / "scripts/publish-release.sh"
GH = textwrap.dedent('''\
    #!/usr/bin/env python3
    import hashlib, os, pathlib, shutil, sys
    state = pathlib.Path(os.environ["GH_STATE"]); release = state / "release"; a = sys.argv[1:]
    with open(state / "calls", "a") as f: f.write(" ".join(a[1:]) + "\\n")
    def fails(what):
        f = state / ("fail-" + what)
        n = int(f.read_text()) if f.exists() else 0
        if n > 0: f.write_text(str(n - 1))
        return n > 0
    if a[1] == "view":
        for p in sorted(release.iterdir()): print(p.name + "\\tsha256:" + hashlib.sha256(p.read_bytes()).hexdigest())
    elif a[1] == "download":
        to = pathlib.Path(a[a.index("-D") + 1])
        for p in sorted(release.iterdir()):
            if fails("download"): sys.exit(1)
            shutil.copy(p, to)
    elif a[1] == "upload":
        p = pathlib.Path(a[3]); (release / p.name).unlink(missing_ok=True)
        if fails("upload"): sys.exit("HTTP 500")
        shutil.copy(p, release)
    elif a[1] == "delete-asset":
        if fails("delete"): sys.exit("HTTP 500")
        if not (release / a[3]).exists(): sys.exit("asset not found")
        (release / a[3]).unlink()
        if fails("after-delete"): sys.exit("HTTP 500")
    ''')


class PublishRelease(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root = pathlib.Path(self.tmp.name)
        for d in ("bin", "release", "repo"): (self.root / d).mkdir()
        (self.root / "bin/gh").write_text(GH); (self.root / "bin/gh").chmod(0o755)

    def put(self, where, **files):
        for name, text in files.items(): (self.root / where / name.replace("__", ".")).write_text(text)

    def run_script(self, mode, attempts=3):
        env = dict(os.environ, PATH=f"{self.root}/bin:{os.environ['PATH']}", GH_STATE=str(self.root), RELEASE_TAG="repo", REPO_NAME="r", PUBLISH_ATTEMPTS=str(attempts), PUBLISH_PAUSE="0")
        return subprocess.run([str(SCRIPT), mode, str(self.root / "repo")], env=env, capture_output=True, text=True)

    def files(self, where): return {p.name: p.read_text() for p in (self.root / where).iterdir()}

    def uploads(self): return [l.split("/")[-1].split(" ")[0] for l in (self.root / "calls").read_text().splitlines() if l.startswith("upload")]

    def test_only_what_changed_and_the_database_last(self):
        self.put("release", big__zst="same", old__zst="1", r__db="old")
        self.put("repo", big__zst="same", a__zst="new", z__zst="new", r__db="new", **{"x-info__env": "f"})
        self.assertEqual(self.run_script("upload").returncode, 0)
        self.assertEqual(self.uploads(), ["a.zst", "z.zst", "r.db", "x-info.env"])
        self.assertEqual(self.files("release"), self.files("repo"))

    def test_an_error_is_tried_again(self):
        self.put("release", a__zst="1", r__db="1"); self.put("repo", a__zst="2", r__db="2")
        (self.root / "fail-upload").write_text("2")
        self.assertEqual(self.run_script("upload").returncode, 0)
        self.assertEqual(self.files("release"), self.files("repo"))

    def test_giving_up_leaves_the_old_database_and_packages(self):
        self.put("release", old__zst="1", r__db="1"); self.put("repo", new__zst="2", r__db="2")
        (self.root / "fail-upload").write_text("9")
        self.assertNotEqual(self.run_script("upload").returncode, 0)
        self.assertEqual(self.files("release"), {"old.zst": "1", "r.db": "1"})

    def test_a_delete_that_worked_in_spite_of_an_error_is_done(self):
        self.put("release", old__zst="1", older__zst="1", r__db="1"); self.put("repo", r__db="2")
        (self.root / "fail-after-delete").write_text("1")
        self.assertEqual(self.run_script("upload").returncode, 0)
        self.assertEqual(self.files("release"), {"r.db": "2"})

    def test_a_delete_that_failed_is_tried_again_and_then_an_error(self):
        self.put("release", old__zst="1", r__db="1"); self.put("repo", r__db="2")
        (self.root / "fail-delete").write_text("2")
        self.assertEqual(self.run_script("upload").returncode, 0)
        self.assertEqual(self.files("release"), {"r.db": "2"})
        self.put("release", old__zst="1")
        (self.root / "fail-delete").write_text("9")
        self.assertNotEqual(self.run_script("upload").returncode, 0)
        self.assertEqual(self.files("release"), {"r.db": "2", "old.zst": "1"})

    def test_seed_is_whole_or_an_error(self):
        self.put("release", a__zst="1", b__zst="2")
        (self.root / "fail-download").write_text("1")
        self.assertEqual(self.run_script("seed").returncode, 0)
        self.assertEqual(self.files("repo"), self.files("release"))
        (self.root / "fail-download").write_text("9")
        self.assertNotEqual(self.run_script("seed").returncode, 0)


if __name__ == "__main__":
    unittest.main()
