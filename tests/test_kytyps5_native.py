import os
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "packages" / "kytyps5-native-git"


class WiringTests(unittest.TestCase):
    def test_the_component_is_wired_into_ci(self):
        # A package nothing builds is a package nobody gets.
        for path, needle in (
            ("scripts/ci-build.sh", "build-kytyps5-native-git-package.sh"),
            ("scripts/fingerprint.sh", "kytyps5-native-git)"),
            (".github/workflows/build.yml", "resolve-kytyps5-native.sh"),
            (".github/workflows/build.yml", "kytyps5-native-git KYTYPS5_NATIVE_GIT_FINGERPRINT"),
            (".github/workflows/build.yml", "-e KYTY_COMMIT"),
        ):
            with self.subTest(path=path, needle=needle):
                self.assertIn(needle, (ROOT / path).read_text())

    def test_a_failed_build_does_not_stop_the_other_components(self):
        text = (ROOT / "scripts/ci-build.sh").read_text()
        self.assertIn('build-kytyps5-native-git-package.sh || failed+=("$component")', text)
        workflow = (ROOT / ".github/workflows/build.yml").read_text()
        self.assertIn("fail-fast: false", workflow)
        self.assertIn("if: always() && needs.plan.result == 'success' && "
                      "needs.plan.outputs.components != ''", workflow)

    def test_the_build_script_copies_every_packaged_file(self):
        pkgbuild = (PKG / "PKGBUILD.in").read_text()
        script = (ROOT / "scripts/build-kytyps5-native-git-package.sh").read_text()
        sources = re.search(r"source=\((.*?)\)", pkgbuild, re.S).group(1)
        # Files of the package's own folder; downloads (name::url) are not.
        local = [n for n in re.findall(r"'([^']+)'", sources) if "://" not in n]
        self.assertTrue(local)
        for name in local + ["kytyps5-native-git.install"]:
            with self.subTest(name=name):
                self.assertTrue((PKG / name).is_file())
                self.assertIn(f'"$PKG_DIR"/{name}', script)
        # makepkg clones the git source into srcdir under its name: no local
        # file may use it (it did, and the clone failed).
        self.assertNotIn("kytyps5-native", local)


class NothingChangesOnInstallTests(unittest.TestCase):
    """The owner's rule: the package changes nothing on the system.

    Kernel parameters, the helper service and group membership are
    documented steps the user takes, never something an install does.
    """

    def test_install_script_enables_and_edits_nothing(self):
        text = (PKG / "kytyps5-native-git.install").read_text()
        code = "\n".join(l for l in text.splitlines()
                         if not l.lstrip().startswith(("#", "echo")))
        for forbidden in ("usermod", "gpasswd", "systemctl enable", "limine",
                          "modprobe", "kargs", "/etc/"):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, code)

    def test_package_ships_nothing_under_etc(self):
        text = (PKG / "PKGBUILD.in").read_text()
        self.assertNotIn('"$pkgdir/etc', text)
        self.assertNotIn("modprobe.d", text)
        self.assertNotIn("backup=", text)


class HelperServiceTests(unittest.TestCase):
    def test_socket_belongs_to_the_render_group(self):
        unit = (PKG / "kyty-lodhw.service").read_text()
        self.assertIn("getent group render", unit)
        # kyty-lodhw falls back to a world-writable socket without a gid:
        # the unit must refuse to start instead.
        exec_start = next(l for l in unit.splitlines() if l.startswith("ExecStart="))
        self.assertIn("exit 1", exec_start)

    def test_no_group_is_created(self):
        # The owner's rule: not even a group. render already exists.
        self.assertNotIn("sysusers", (PKG / "PKGBUILD.in").read_text())
        self.assertFalse(list(PKG.glob("*.sysusers")))

    def test_unit_is_not_enabled_by_the_package(self):
        text = (PKG / "PKGBUILD.in").read_text()
        self.assertNotIn("multi-user.target.wants", text)


class LauncherTests(unittest.TestCase):
    def test_the_program_runs_from_a_copy_in_the_users_folder(self):
        pkgbuild = (PKG / "PKGBUILD.in").read_text()
        # The program runs from a copy in the user's folder, where it can write
        # next to itself. Upstream is changed only by whole patch files that
        # git apply refuses on a changed context, never by text replacement.
        self.assertNotIn("_replace", pkgbuild)
        for patch in re.findall(r"'([^']+\.patch)'", pkgbuild):
            with self.subTest(patch=patch):
                self.assertIn(f'git apply "$srcdir/{patch}"', pkgbuild)
        wrapper = (PKG / "kytyps5-native-wrapper.sh").read_text()
        self.assertIn("KytyPS5-Native/package", wrapper)
        self.assertIn('"$src/VERSION"', wrapper)
        # The root helper must never run from a folder the user can write.
        copied = re.search(r"for item in ([^;]+);", wrapper).group(1)
        self.assertNotIn("kyty-lodhw", copied)
        unit = (PKG / "kyty-lodhw.service").read_text()
        self.assertIn("exec /usr/lib/kytyps5-native/kyty-lodhw", unit)

    def test_no_self_updater_or_bundled_qt(self):
        script = (ROOT / "scripts/build-kytyps5-native-git-package.sh").read_text()
        self.assertIn("kyty_updater", script)
        self.assertIn("plugins/", script)


class ResolverTests(unittest.TestCase):
    def test_a_commit_that_is_not_a_full_hash_is_refused(self):
        env = dict(os.environ, KYTY_COMMIT="f820b8e")
        result = subprocess.run([str(ROOT / "scripts/resolve-kytyps5-native.sh")],
                                env=env, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("to a commit", result.stderr)

    def test_a_given_commit_is_built_from_the_bc250_branch(self):
        commit = "f820b8e9" + "0" * 32
        env = dict(os.environ, KYTY_COMMIT=commit)
        result = subprocess.run([str(ROOT / "scripts/resolve-kytyps5-native.sh")],
                                env=env, capture_output=True, text=True, check=True)
        self.assertEqual(result.stdout.split(), ["KYTY_TAG=bc250", f"KYTY_COMMIT={commit}"])


class ReadmeTests(unittest.TestCase):
    def test_the_manual_steps_are_documented(self):
        text = (ROOT / "README.md").read_text()
        start = text.index("## KytyPS5-Native")
        section = text[start:text.index("\n## ", start + 1)]
        for needle in ("ttm.pages_limit=3670016",
                       "amdgpu.sched_policy=2 amdgpu.vm_update_mode=0 amdgpu.cwsr_enable=0",
                       "sudo limine-mkinitcpio",
                       'sudo usermod -aG render "$USER"',
                       "sudo systemctl enable --now kyty-lodhw.service",
                       "changes nothing on your system"):
            with self.subTest(needle=needle):
                self.assertIn(needle, section)


if __name__ == "__main__":
    unittest.main()


class DualSenseLevelTests(unittest.TestCase):
    """The wrappers set a connected DualSense's speaker and haptics levels."""

    def run_wrapper_levels(self, env_extra):
        import tempfile
        wrapper = (PKG / "kytyps5-native-wrapper.sh").read_text()
        body = wrapper[wrapper.index("ds_levels() {"):wrapper.index("\nds_levels\n")]
        with tempfile.TemporaryDirectory() as tmp:
            stub = Path(tmp)
            log = stub / "calls"
            (stub / "pactl").write_text(
                "#!/bin/sh\n"
                'if [ "$1 $2 $3" = "list sinks short" ]; then\n'
                '  printf "77\\talsa_output.pci-0000_01_00.1.hdmi-stereo\\tPipeWire\\n"\n'
                '  printf "225\\talsa_output.usb-Sony_Interactive_Entertainment_DualSense_Wireless_Controller-00.Direct__Direct__sink\\tPipeWire\\n"\n'
                f'else echo "pactl $*" >> {log}; fi\n')
            (stub / "amixer").write_text(f'#!/bin/sh\necho "amixer $*" >> {log}\n')
            for f in ("pactl", "amixer"):
                (stub / f).chmod(0o755)
            env = {"PATH": f"{stub}:/usr/bin:/bin", **env_extra}
            subprocess.run(["sh", "-c", body + "\nds_levels"], env=env, check=True)
            return log.read_text().splitlines() if log.exists() else []

    def test_speaker_50_and_haptics_90_on_the_dualsense_only(self):
        calls = self.run_wrapper_levels({})
        self.assertEqual(calls, ["pactl set-sink-volume alsa_output.usb-Sony_Interactive_Entertainment_"
                                 "DualSense_Wireless_Controller-00.Direct__Direct__sink 50% 50% 90% 90%"])

    def test_levels_can_be_chosen_or_left_alone(self):
        calls = self.run_wrapper_levels({"KYTYPS5_DS_SPEAKER": "70", "KYTYPS5_DS_HAPTICS": "100"})
        self.assertTrue(calls[0].endswith(" 70% 70% 100% 100%"))
        self.assertEqual(self.run_wrapper_levels({"KYTYPS5_DS_SPEAKER": "off"}), [])


def _png(path, w, h):
    """A valid, tiny RGB PNG of w x h without Pillow."""
    import struct
    import zlib

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    raw = b"".join(b"\x00" + b"\x40\x80\xc0" * w for _ in range(h))
    Path(path).write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                           + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


class SteamSyncTests(unittest.TestCase):
    """kytyps5-steam-sync against a throwaway HOME: Steam is never touched
    (systemctl and pgrep are stubs that report it stopped)."""

    TOOL = PKG / "kytyps5-steam-sync"

    def setUp(self):
        import tempfile
        self.tmp = Path(tempfile.mkdtemp())
        self.home = self.tmp / "home"
        self.cfg = self.home / ".local/share/Steam/userdata/1234/config"
        (self.cfg / "grid").mkdir(parents=True)
        # one ordinary non-Steam shortcut, as Steam writes the file
        entry = (b"\x02appid\x00" + (0x8000_0001 - (1 << 32)).to_bytes(4, "little", signed=True)
                 + b"\x01appname\x00Some Game\x00\x01exe\x00\"/usr/bin/true\"\x00"
                 + b"\x01LaunchOptions\x00\x00\x00tags\x00\x08\x08")
        (self.cfg / "shortcuts.vdf").write_bytes(b"\x00shortcuts\x00\x000\x00" + entry + b"\x08\x08")
        self.bin = self.tmp / "bin"
        self.bin.mkdir()
        for name, body in (("systemctl", "echo inactive"), ("pgrep", "exit 1")):
            (self.bin / name).write_text(f"#!/bin/sh\n{body}\n")
            (self.bin / name).chmod(0o755)
        self.runner = self.tmp / "kytyps5-run"
        self.runner.write_text("#!/bin/sh\n")
        self.games = self.tmp / "games"
        self.add_game("PPSA00001-app0", "First Game")

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp)

    def add_game(self, folder, title):
        sce = self.games / folder / "sce_sys"
        sce.mkdir(parents=True)
        (sce / "param.json").write_text(
            '{"titleId": "%s", "localizedParameters": {"en-US": {"titleName": "%s"}}}'
            % (folder[:9], title))
        _png(sce / "pic0.png", 64, 36)
        _png(sce / "icon0.png", 16, 16)
        return self.games / folder

    def sync(self, *args, runner=None):
        env = dict(os.environ, HOME=str(self.home), PATH=f"{self.bin}:{os.environ['PATH']}")
        env.pop("STEAM_PATH", None)
        # --no-self: the "Sync PS5 games" shortcut of its own is left out (one test turns it on).
        own = [] if "--self" in args else ["--no-self"]
        args = [a for a in args if a != "--self"]
        return subprocess.run(["python3", str(self.TOOL), str(self.games), "--runner",
                               str(runner or self.runner), *own, *args], env=env, text=True,
                              capture_output=True, stdin=subprocess.DEVNULL, timeout=60)

    def shortcuts(self):
        import importlib.machinery
        import importlib.util
        loader = importlib.machinery.SourceFileLoader("kss", str(self.TOOL))
        spec = importlib.util.spec_from_loader("kss", loader)
        mod = importlib.util.module_from_spec(spec)
        loader.exec_module(mod)
        top, entries = mod.vdf_read(str(self.cfg / "shortcuts.vdf"))  # round-trips byte for byte
        return mod, entries

    def test_adds_a_game_with_its_name_and_artwork_once(self):
        r = self.sync()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        mod, entries = self.shortcuts()
        self.assertEqual(list(entries), ["0", "1"])
        e = entries["1"]
        game = str(self.games / "PPSA00001-app0")
        self.assertEqual(e["appname"], "First Game (PS5)")
        self.assertEqual(e["exe"], f'"{self.runner}"')
        self.assertEqual(e["StartDir"], f'"{game}"')
        self.assertEqual(e["LaunchOptions"], f'"{game}"')
        appid = mod.entry_appid(e)
        self.assertTrue(appid & 0x8000_0000)
        grid = self.cfg / "grid"
        for name in ("%d.png", "%d_hero.png", "%d_icon.png", "%dp.png"):
            self.assertTrue((grid / (name % appid)).is_file(), name)
        self.assertEqual(e["icon"], str(grid / f"{appid}_icon.png"))
        before = (self.cfg / "shortcuts.vdf").read_bytes()
        r = self.sync()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual((self.cfg / "shortcuts.vdf").read_bytes(), before)
        self.assertIn("0 copied, 4 already there", r.stdout)

    def test_a_symlinked_game_folder_is_not_added_twice(self):
        elsewhere = self.tmp / "other-drive"
        elsewhere.mkdir()
        import shutil
        shutil.move(str(self.games / "PPSA00001-app0"), str(elsewhere / "PPSA00001-app0"))
        (self.games / "PPSA00001-app0").symlink_to(elsewhere / "PPSA00001-app0")
        self.sync()
        self.sync()
        _, entries = self.shortcuts()
        self.assertEqual(len(entries), 2)

    def test_a_gone_game_is_kept_without_a_terminal_and_removed_with_prune(self):
        self.sync()
        mod, entries = self.shortcuts()
        appid = mod.entry_appid(entries["1"])
        import shutil
        shutil.rmtree(self.games / "PPSA00001-app0")
        r = self.sync()
        self.assertIn("its folder is gone", r.stdout)
        self.assertIn("no terminal here -> no", r.stdout)
        self.assertEqual(len(self.shortcuts()[1]), 2)
        self.add_game("PPSA00002-app0", "Second Game")
        r = self.sync("--prune")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        _, entries = self.shortcuts()
        self.assertEqual([e["appname"] for e in entries.values()], ["Some Game", "Second Game (PS5)"])
        self.assertEqual(list(entries), ["0", "1"])
        self.assertFalse(list((self.cfg / "grid").glob(f"{appid}*")))

    def test_ghost_of_yotei_gets_its_add_on_labels_once(self):
        self.add_game("PPSA26344-app0", "Ghost of Yotei")
        addcont = self.home / ".config/KytyPS5-Native/addcont/PPSA26344"
        r = self.sync("--dry-run")
        self.assertIn("add-ons to register", r.stdout)
        self.assertFalse(addcont.exists())
        addcont.parent.mkdir(parents=True)
        addcont.write_text("# mine\nGHOST2APP0000000\nOTHER0000000000=/x")
        r = self.sync()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        lines = addcont.read_text().splitlines()
        self.assertEqual(lines[:3], ["# mine", "GHOST2APP0000000", "OTHER0000000000=/x"])
        self.assertEqual(len(lines), 3 + 14)
        self.assertIn("GHOST2BASE000000", lines)
        self.assertIn("GHOST2SHIP000000", lines)
        self.assertEqual(lines.count("GHOST2APP0000000"), 1)
        self.sync()
        self.assertEqual(addcont.read_text().count("GHOST2BASE000000"), 1)
        self.assertFalse((self.home / ".config/KytyPS5-Native/addcont/PPSA00001").exists())

    def test_its_own_shortcut_comes_without_no_self(self):
        r = self.sync("--self")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        _, entries = self.shortcuts()
        self.assertEqual([e["appname"] for e in entries.values()],
                         ["Some Game", "First Game (PS5)", "Sync PS5 games"])

    def test_an_appimage_runner_takes_over_the_shortcuts_with_update_runner(self):
        self.sync()
        appimage = self.tmp / "KytyPS5-Native-x86_64.AppImage"
        appimage.write_text("#!/bin/sh\n")
        # Without --update-runner the shortcut is known (not added again) and keeps its runner.
        r = self.sync(runner=appimage)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        _, entries = self.shortcuts()
        self.assertEqual(len(entries), 2)
        self.assertEqual(entries["1"]["exe"], f'"{self.runner}"')
        r = self.sync("--update-runner", runner=appimage)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        _, entries = self.shortcuts()
        self.assertEqual(entries["1"]["exe"], f'"{appimage}"')
        game = str(self.games / "PPSA00001-app0")
        self.assertEqual(entries["1"]["LaunchOptions"], f'"{game}"')
        # A moved AppImage: the shortcuts follow it, and a gone game goes with --prune.
        moved = self.tmp / "Applications" / "KytyPS5-Native.AppImage"
        moved.parent.mkdir()
        appimage.rename(moved)
        self.add_game("PPSA00002-app0", "Second Game")
        import shutil
        shutil.rmtree(self.games / "PPSA00001-app0")
        r = self.sync("--update-runner", "--prune", runner=moved)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        _, entries = self.shortcuts()
        self.assertEqual([(e["appname"], e["exe"]) for e in entries.values()],
                         [("Some Game", '"/usr/bin/true"'), ("Second Game (PS5)", f'"{moved}"')])

    def test_the_default_folder_is_games_ps5(self):
        r = subprocess.run(["python3", str(self.TOOL), "--help"], text=True, capture_output=True)
        self.assertIn("~/Games/PS5", r.stdout)
        self.assertIn("--prune", r.stdout)

    def _rewrite_keys_pascal_case(self):
        import collections
        mod, entries = self.shortcuts()
        vdf_path = str(self.cfg / "shortcuts.vdf")
        top, entries = mod.vdf_read(vdf_path)
        remap = {"appname": "AppName", "exe": "Exe"}
        new_entries = collections.OrderedDict()
        for k, e in entries.items():
            new_entries[k] = collections.OrderedDict((remap.get(fk, fk), fv) for fk, fv in e.items())
        top["shortcuts"] = new_entries
        mod.vdf_write(vdf_path, top)

    def test_steam_pascal_case_keys_do_not_duplicate_shortcuts(self):
        r = self.sync("--self")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(len(self.shortcuts()[1]), 3)
        self._rewrite_keys_pascal_case()
        before = (self.cfg / "shortcuts.vdf").read_bytes()

        r = self.sync("--self", "--ensure-self")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(len(self.shortcuts()[1]), 3)
        self.assertEqual((self.cfg / "shortcuts.vdf").read_bytes(), before)

        r = self.sync("--self")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(len(self.shortcuts()[1]), 3)

        new_runner = self.tmp / "kytyps5-run-new"
        new_runner.write_text("#!/bin/sh\n")
        r = self.sync("--update-runner", runner=new_runner)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        _, entries = self.shortcuts()
        self.assertEqual(len(entries), 3)
        game_entry = entries["1"]
        self.assertIn("Exe", game_entry)
        self.assertNotIn("exe", game_entry)
        self.assertEqual(game_entry["Exe"], f'"{new_runner}"')


class LichiiSteamSyncTests(unittest.TestCase):
    """lichii-steam-sync handles Steam's PascalCase AppName/Exe rewrites."""

    TOOL = ROOT / "packages" / "lichii" / "lichii-steam-sync"

    def setUp(self):
        import tempfile
        self.tmp = Path(tempfile.mkdtemp())
        self.home = self.tmp / "home"
        self.cfg = self.home / ".local/share/Steam/userdata/1234/config"
        (self.cfg / "grid").mkdir(parents=True)
        entry = (b"\x02appid\x00" + (0x8000_0001 - (1 << 32)).to_bytes(4, "little", signed=True)
                 + b"\x01appname\x00Some Game\x00\x01exe\x00\"/usr/bin/true\"\x00"
                 + b"\x01LaunchOptions\x00\x00\x00tags\x00\x08\x08")
        (self.cfg / "shortcuts.vdf").write_bytes(b"\x00shortcuts\x00\x000\x00" + entry + b"\x08\x08")
        self.bin = self.tmp / "bin"
        self.bin.mkdir()
        for name, body in (("systemctl", "echo inactive"), ("pgrep", "exit 1")):
            (self.bin / name).write_text(f"#!/bin/sh\n{body}\n")
            (self.bin / name).chmod(0o755)
        self.emu = self.tmp / "lichii"
        self.emu.write_text("#!/bin/sh\n")
        self.emu.chmod(0o755)
        self.games = self.tmp / "games"
        self.games.mkdir()
        self.game = self.games / "Test Game.nup"
        self.game.write_bytes(b"nup")
        import json
        (self.games / ".lichii-steam-sync.json").write_text(json.dumps({str(self.game): {"meta": None}}))

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp)

    def sync(self, *args, emulator=None):
        env = dict(os.environ, HOME=str(self.home), PATH=f"{self.bin}:{os.environ['PATH']}")
        return subprocess.run(["python3", str(self.TOOL), str(self.games), "--no-collection",
                               "--emulator", str(emulator or self.emu), *args],
                              env=env, text=True, capture_output=True, stdin=subprocess.DEVNULL, timeout=60)

    def shortcuts(self):
        import importlib.machinery
        import importlib.util
        loader = importlib.machinery.SourceFileLoader("lss", str(self.TOOL))
        spec = importlib.util.spec_from_loader("lss", loader)
        mod = importlib.util.module_from_spec(spec)
        loader.exec_module(mod)
        top = mod.vdf_read(str(self.cfg / "shortcuts.vdf"))
        return mod, top["shortcuts"]

    def _rewrite_keys_pascal_case(self):
        import collections
        mod, _ = self.shortcuts()
        vdf_path = str(self.cfg / "shortcuts.vdf")
        top = mod.vdf_read(vdf_path)
        remap = {"appname": "AppName", "exe": "Exe"}
        new_entries = collections.OrderedDict()
        for k, e in top["shortcuts"].items():
            new_entries[k] = collections.OrderedDict((remap.get(fk, fk), fv) for fk, fv in e.items())
        top["shortcuts"] = new_entries
        mod.vdf_write(vdf_path, top)

    def test_steam_pascal_case_keys_do_not_duplicate_shortcuts(self):
        r = self.sync()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(len(self.shortcuts()[1]), 3)
        self._rewrite_keys_pascal_case()
        before = (self.cfg / "shortcuts.vdf").read_bytes()

        r = self.sync("--ensure-self")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(len(self.shortcuts()[1]), 3)
        self.assertEqual((self.cfg / "shortcuts.vdf").read_bytes(), before)

        r = self.sync()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(len(self.shortcuts()[1]), 3)

        new_emu_dir = self.tmp / "alt"
        new_emu_dir.mkdir()
        new_emu = new_emu_dir / "lichii-bc250"
        new_emu.write_text("#!/bin/sh\n")
        new_emu.chmod(0o755)
        r = self.sync("--migrate", emulator=new_emu)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        _, entries = self.shortcuts()
        self.assertEqual(len(entries), 3)
        game_entry = entries["1"]
        self.assertIn("Exe", game_entry)
        self.assertNotIn("exe", game_entry)
        self.assertEqual(game_entry["Exe"], f'"{new_emu}"')
