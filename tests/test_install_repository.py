"""Exercise installer repository selection without installing packages or using the network."""

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STUBS = r"""
print_header() { :; }
detect_platform() { DISTRO=debian; PLATFORM=fixture; }
check_root() { :; }
safe_read() { REPLY=Y; }
apt-get() { return 98; }
sudo() { printf 'sudo\n' >> installer-calls; }
git() {
    printf 'git %s\n' "$1" >> installer-calls
    if [ "$1" = clone ]; then
        mkdir -p -- "$3"
        printf 'new launcher\n' > "$3/publish.py"
        printf 'upstream README\n' > "$3/README.md"
    else
        return 1
    fi
}
install_dependencies() { :; }
detect_cameras() { :; }
create_config() { printf '%s' "$CONFIG_FILE" > installer-config-path; }
setup_autostart() { :; }
test_installation() { :; }
print_summary() { :; }
"""


@unittest.skipUnless(shutil.which("bash"), "Bash is required for the installer")
class InstallerRepositoryTests(unittest.TestCase):
    def run_installer(self, cwd, mode):
        source = (ROOT / "install.sh").read_text(encoding="utf-8")
        # Override side effects before the real entry point, keeping its control flow.
        body, entry = source.rsplit("\nmain", 1)
        self.assertFalse(entry.strip())
        program = body + "\n" + STUBS + "\nmain\n"
        opts = ["--non-interactive", "--runtime-only", "--skip-system-upgrade"]
        if mode == "downloaded":
            script = cwd / "install.sh"
            script.write_text(program, encoding="utf-8")
            args, stdin = ["bash", str(script), *opts], ""
        else:
            args, stdin = ["bash", "-s", "--", *opts], program
        return subprocess.run(
            args, input=stdin, cwd=cwd, text=True, capture_output=True, timeout=15
        )

    def test_incomplete_target_is_untouched_before_packages_or_git(self):
        for mode in ("downloaded", "piped"):
            for has_git in (False, True):
                with self.subTest(mode=mode, has_git=has_git), tempfile.TemporaryDirectory() as td:
                    cwd = Path(td).resolve()
                    target = cwd / "raspberry_ninja"
                    target.mkdir()
                    files = {"README.md": b"notes", "recording.mkv": b"local recording"}
                    if has_git:
                        (target / ".git").mkdir()
                        files[".git/config"] = b"local metadata"
                    for name, data in files.items():
                        (target / name).write_bytes(data)

                    result = self.run_installer(cwd, mode)

                    self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                    self.assertIn("does not contain publish.py", result.stdout)
                    self.assertFalse((cwd / "installer-calls").exists())
                    for name, data in files.items():
                        self.assertEqual((target / name).read_bytes(), data)

    def test_absent_target_clones_and_valid_checkout_is_reused(self):
        for mode in ("downloaded", "piped"):
            for existing in (False, True):
                with self.subTest(mode=mode, existing=existing), tempfile.TemporaryDirectory() as td:
                    cwd = Path(td).resolve()
                    target = cwd / "raspberry_ninja"
                    if existing:
                        target.mkdir()
                        (target / "publish.py").write_bytes(b"existing launcher")

                    result = self.run_installer(cwd, mode)

                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    calls = (cwd / "installer-calls").read_text().splitlines()
                    self.assertEqual(calls, ["sudo"] if existing else ["sudo", "git clone"])
                    self.assertEqual(
                        (cwd / "installer-config-path").read_text(), str(target / "config.json")
                    )
                    self.assertEqual(
                        (target / "publish.py").read_bytes(),
                        b"existing launcher" if existing else b"new launcher\n",
                    )


if __name__ == "__main__":
    unittest.main()
