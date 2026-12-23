import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import wave

from canon_player.build import BuildError, build_player


SVG = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10">
<rect width="10" height="10" fill="#ede6d4"/><path d="M0 0L10 10" stroke="#161918"/>
</svg>\n'''


class PlayerBuildTest(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.repo = Path(self.temporary.name)
        (self.repo / "input").mkdir()
        self.audio = self.repo / "input" / "canon.wav"
        with wave.open(str(self.audio), "wb") as wav:
            wav.setnchannels(2)
            wav.setsampwidth(2)
            wav.setframerate(48000)
            wav.writeframes(b"\0\0\0\0" * 48000)
        (self.repo / "input" / "a.svg").write_text(SVG, encoding="utf-8")
        (self.repo / "input" / "b.svg").write_text(SVG, encoding="utf-8")
        self.score = {
            "schema": "codex-canon-score.v0.1",
            "title": "Fixture canon",
            "sample_rate": 48000,
            "channels": 2,
            "pcm_bits": 16,
            "duration_s": 1.0,
            "voices": [{"id": "recta", "name": "Vox Recta", "pan": -0.5}],
            "sections": [
                {"id": "one", "title": "One", "start_s": 0.0, "end_s": 0.5, "plate": "a"},
                {"id": "two", "title": "Two", "start_s": 0.5, "end_s": 1.0, "plate": "b"},
            ],
            "events": [
                {"time_s": 0.0, "kind": "opening", "notes": [{"voice": "recta", "swara": "Sa", "ratio": "1/1"}]},
                {"time_s": 0.5, "kind": "answer", "notes": [{"voice": "recta", "swara": "P", "ratio": "3/2"}]},
                {"time_s": 0.75, "kind": "rest", "notes": []},
            ],
        }
        self.config = {
            "schema": "codex-canon-player.v0.1",
            "title": "Fixture player",
            "canons": [{
                "id": "fixture",
                "title": "Fixture canon",
                "score": "input/canon.score.json",
                "audio": "input/canon.wav",
                "plates": [
                    {"id": "a", "title": "Plate A", "path": "input/a.svg"},
                    {"id": "b", "title": "Plate B", "path": "input/b.svg"},
                ],
            }],
        }
        self.write_inputs()

    def tearDown(self):
        self.temporary.cleanup()

    def write_inputs(self):
        (self.repo / "canon-player.json").write_text(json.dumps(self.config), encoding="utf-8")
        (self.repo / "input" / "canon.score.json").write_text(json.dumps(self.score), encoding="utf-8")

    def build(self):
        return build_player(self.repo, self.repo / "generated" / "player")

    def snapshot(self):
        output = self.repo / "generated" / "player"
        return {
            path.relative_to(output).as_posix(): path.read_bytes()
            for path in output.rglob("*") if path.is_file()
        }

    def test_deterministic_offline_package_and_checksums(self):
        manifest = self.build()
        self.assertEqual(manifest["canons"][0]["id"], "fixture")
        output = self.repo / "generated" / "player"
        for name in ("index.html", "player.css", "player.js", "manifest.js", "manifest.json", "SHA256SUMS.txt"):
            self.assertTrue((output / name).is_file(), name)
        self.assertTrue((output / "media" / "fixture" / "audio.wav").is_file())
        self.assertTrue((output / "media" / "fixture" / "a.svg").is_file())
        html = (output / "index.html").read_text(encoding="utf-8")
        script = (output / "player.js").read_text(encoding="utf-8")
        self.assertNotIn("https://", html)
        self.assertNotIn("http://", html)
        self.assertNotIn("fetch(", script)
        self.assertIn("audio.currentTime", script)
        for line in (output / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
            expected, relative = line.split("  ", 1)
            self.assertEqual(hashlib.sha256((output / relative).read_bytes()).hexdigest(), expected)

        first = self.snapshot()
        (output / "stale.txt").write_text("remove me", encoding="utf-8")
        self.build()
        self.assertFalse((output / "stale.txt").exists())
        self.assertEqual(self.snapshot(), first)

    def test_unknown_plate_is_rejected(self):
        self.score["sections"][0]["plate"] = "missing"
        self.write_inputs()
        with self.assertRaisesRegex(BuildError, "unknown plate"):
            self.build()

    def test_wav_duration_mismatch_is_rejected(self):
        self.score["duration_s"] = 1.1
        self.write_inputs()
        with self.assertRaisesRegex(BuildError, "duration"):
            self.build()

    def test_wav_format_mismatch_is_rejected(self):
        self.score["channels"] = 1
        self.write_inputs()
        with self.assertRaisesRegex(BuildError, "format"):
            self.build()

    def test_noncontiguous_sections_are_rejected(self):
        self.score["sections"][1]["start_s"] = 0.6
        self.write_inputs()
        with self.assertRaisesRegex(BuildError, "contiguous"):
            self.build()

    def test_unknown_voice_is_rejected(self):
        self.score["events"][0]["notes"][0]["voice"] = "missing"
        self.write_inputs()
        with self.assertRaisesRegex(BuildError, "unknown voice"):
            self.build()

    def test_path_traversal_is_rejected(self):
        self.config["canons"][0]["audio"] = "../outside.wav"
        self.write_inputs()
        with self.assertRaisesRegex(BuildError, "inside the repository"):
            self.build()

    def test_active_svg_is_rejected(self):
        (self.repo / "input" / "a.svg").write_text(
            '<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>', encoding="utf-8"
        )
        with self.assertRaisesRegex(BuildError, "Active SVG"):
            self.build()

    def test_external_svg_reference_is_rejected(self):
        (self.repo / "input" / "a.svg").write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink">'
            '<image xlink:href="https://example.invalid/a.png"/></svg>', encoding="utf-8"
        )
        with self.assertRaisesRegex(BuildError, "External SVG"):
            self.build()


if __name__ == "__main__":
    unittest.main()
