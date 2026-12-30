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
            source.write_text(r'''fn example() {
    let _ = r#"/* px(8) */"#;
    /* outer /* inner */ px(10);
       mod platform { */
    px(/* spacing */ 12);
    hex("ff0000"); // preserve quoted arguments
    px( // size
        14);
    let quote = '\"';
    px(16);
    let other = '\"';
}
''', encoding="utf-8")
            result = subprocess.run(["sh", "scripts/lint-ui.sh"], cwd=root,
                                    capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stderr.splitlines(), [
                "crates/zephium-ui/src/example.rs:5: new raw value px(12)",
                'crates/zephium-ui/src/example.rs:6: new raw value hex("ff0000")',
                "crates/zephium-ui/src/example.rs:7: new raw value px(14)",
                "crates/zephium-ui/src/example.rs:10: new raw value px(16)",
            ])
            (scripts / "lint-ui.baseline").write_text(
                "1 crates/zephium-ui/src/example.rs px(12)\n", encoding="utf-8")
            result = subprocess.run(["sh", "scripts/lint-ui.sh"], cwd=root,
                                    capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 1)
            self.assertNotIn("example.rs:5:", result.stderr)
            self.assertIn("new raw value px(14)", result.stderr)
