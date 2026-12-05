import base64
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from remix.media import attach, body, generate, hf_status_url, plan


class MediaTests(unittest.TestCase):
    def test_routes_mixed_story(self):
        result = plan({"scenes": [
            {"id": "a", "asset": "old.mp4"},
            {"id": "b", "kind": "avatar"},
            {"id": "c", "references": ["face.png"]},
            {"id": "d", "kind": "broll"},
        ]}, ["gemini", "higgsfield"])
        self.assertEqual([s["provider"] for s in result["scenes"]],
                         ["existing", "heygen", "gemini", "higgsfield"])

    def test_no_silent_provider_fallback(self):
        with self.assertRaises(ValueError):
            plan({"scenes": [{"id": "a", "kind": "edit"}]}, ["higgsfield"])

    def test_manual_override(self):
        scene = plan({"scenes": [{"id": "a", "provider": "gemini"}]}, ["gemini", "higgsfield"])["scenes"][0]
        self.assertEqual(scene["provider"], "gemini")

    def test_bad_ids_and_duration(self):
        with self.assertRaises(ValueError):
            plan({"scenes": [{"id": "a"}, {"id": "a"}]}, ["gemini"])
        for dur in [0, 16, 3.5, True]:
            with self.assertRaises(ValueError):
                body({"provider": "gemini", "prompt": "test", "duration": dur})

    def test_dry_run_does_not_call_provider(self):
        with patch("remix.media.request") as req:
            result = generate({"provider": "gemini", "prompt": "test"}, "unused")
            self.assertEqual(result["status"], "dry_run")
            req.assert_not_called()

    def test_mcp_is_handoff_not_claimed_submission(self):
        with patch("remix.media.request") as req:
            result = generate({"provider": "higgsfield", "transport": "mcp"}, "unused", True)
            self.assertEqual(result["status"], "needs_connected_tool")
            req.assert_not_called()

    def test_google_rest_steps_and_reuse(self):
        response = {"id": "interaction-1", "status": "completed", "steps": [
            {"type": "model_output", "content": [{"type": "video", "data": base64.b64encode(b"fake-mp4").decode()}]}]}
        with tempfile.TemporaryDirectory() as tmp, patch("remix.media.credentials", return_value={}), patch("remix.media.request", return_value=response) as req:
            scene = {"provider": "gemini", "prompt": "test"}
            one = generate(scene, tmp, True)
            two = generate(scene, tmp, True)
            self.assertEqual(Path(one["asset"]).read_bytes(), b"fake-mp4")
            self.assertEqual(two["status"], "completed")
            self.assertEqual(req.call_count, 1)
            self.assertNotIn("steps", json.loads((Path(tmp) / "job.json").read_text())["result"])
            with self.assertRaises(ValueError):
                generate({**scene, "prompt": "changed"}, tmp, True)

    def test_unknown_google_post_is_never_retried(self):
        with tempfile.TemporaryDirectory() as tmp, patch("remix.media.credentials", return_value={}), patch("remix.media.request", side_effect=RuntimeError("unknown")) as req:
            scene = {"provider": "gemini", "prompt": "test"}
            with self.assertRaises(RuntimeError):
                generate(scene, tmp, True)
            with self.assertRaisesRegex(RuntimeError, "outcome unknown"):
                generate(scene, tmp, True)
            self.assertEqual(req.call_count, 1)

    def test_higgsfield_resume_polls_without_resubmit(self):
        queued = {"request_id": "r1", "status": "queued", "status_url": "https://api.higgsfield.ai/requests/r1/status"}
        complete = {"status": "completed", "video": {"url": "https://cdn.example.com/clip.mp4"}}
        def fake_download(url, dest):
            dest.write_bytes(b"video")
        with tempfile.TemporaryDirectory() as tmp, patch("remix.media.credentials", return_value={}), patch("remix.media.time.sleep"), patch("remix.media.download", side_effect=fake_download), patch("remix.media.request", side_effect=[queued, RuntimeError("offline"), complete]) as req:
            scene = {"provider": "higgsfield", "prompt": "test"}
            with self.assertRaises(RuntimeError):
                generate(scene, tmp, True)
            result = generate(scene, tmp, True)
            self.assertEqual(result["status"], "completed")
            self.assertIsNone(req.call_args_list[-1].kwargs.get("payload"))
            self.assertEqual(req.call_args_list[-1].args[0], queued["status_url"])
            self.assertIn("Idempotency-Key", req.call_args_list[0].args[2])

    def test_status_origin_and_attach(self):
        with self.assertRaises(ValueError):
            hf_status_url("https://evil.example/requests/r1/status")
        with tempfile.TemporaryDirectory() as tmp:
            clip = Path(tmp) / "clip.mp4"
            clip.touch()
            original = {"segments": [{"id": "s1", "kind": "new", "photos": []}]}
            updated = attach(original, "s1", str(clip))
            self.assertEqual(updated["segments"][0]["photos"], [str(clip.resolve())])
            self.assertEqual(original["segments"][0]["photos"], [])


if __name__ == "__main__":
    unittest.main()
