import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image
from remix import design, reel


class DesignTests(unittest.TestCase):
    def test_auto_is_stable_and_avoids_blue(self):
        for title in ("Finance", "Budget", "Forecast"):
            self.assertEqual(design.select(title), design.select(title))
            self.assertNotEqual(design.select(title), "blue")

    def test_missing_logo_fails(self):
        with self.assertRaises(FileNotFoundError):
            design.logo_card(Path("no-such-logo.png"), Path("unused.png"))

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "requires ffmpeg")
    def test_actual_render_preserves_content_and_appends_logo(self):
        fonts = [Path("/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
                 Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")]
        font = next((f for f in fonts if f.exists()), None)
        if font is None:
            self.skipTest("test font not installed")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source.mp4"
            Image.new("RGB", (400, 160), "#FF7700").save(root / "logo.png")
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                            "color=c=green:s=320x320:r=30:d=1", "-f", "lavfi", "-i",
                            "sine=frequency=440:duration=1", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                            "-c:a", "aac", "-shortest", str(source)], check=True)
            with patch.object(reel, "BRAND", root), patch.object(reel, "CAP_FONT", font), patch.object(reel, "aligned_words", return_value=[("Test", 0, .8)]):
                for chosen in ("cinematic", "editorial", "minimal"):
                    out = root / (chosen + ".mp4")
                    design.finish(str(source), "Test", "A different story", "en", str(out), chosen)
                    info = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(out)]))
                    video = next(s for s in info["streams"] if s["codec_type"] == "video")
                    self.assertEqual((video["width"], video["height"]), (1080, 1920))
                    self.assertAlmostEqual(float(info["format"]["duration"]), 3.8, delta=.12)
                    # Logo remains visible at the very end, even on a short source.
                    frame = subprocess.check_output(["ffmpeg", "-loglevel", "error", "-ss", "3.4", "-i", str(out),
                                                     "-frames:v", "1", "-vf", "crop=2:2:540:960", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"])
                    self.assertGreater(frame[0], 200)
                    self.assertLess(frame[2], 40)


if __name__ == "__main__":
    unittest.main()
