"""Check the UI lint against isolated Rust source and an empty baseline."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


@unittest.skipUnless(shutil.which("sh"), "UI lint requires a shell")
class UiLint(unittest.TestCase):
    def test_nested_comments_preserve_real_calls_and_line_numbers(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            scripts = root / "scripts"
            scripts.mkdir()
            shutil.copyfile(Path(__file__).resolve().parents[1] / "lint-ui.sh", scripts / "lint-ui.sh")
            (scripts / "lint-ui.baseline").touch()
            source = root / "crates/zephium-ui/src/example.rs"
            source.parent.mkdir(parents=True)
            source.write_text('''fn example() {
    let _ = r#"/* px(8) */"#;
    /* outer /* inner */ px(10);
       mod platform { */
    px(12);
}
''', encoding="utf-8")
            result = subprocess.run(["sh", "scripts/lint-ui.sh"], cwd=root,
                                    capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stderr.strip(),
                             "crates/zephium-ui/src/example.rs:5: new raw value px(12)")
