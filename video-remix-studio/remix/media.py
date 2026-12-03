"""Scene routing and resumable media generation; no GPU or extra dependencies.

Planning never spends money. Higgsfield MCP jobs use the connected subscription;
standalone Higgsfield REST and Gemini REST use their own API billing.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import mimetypes
import os
import re
import time
import uuid
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

HF = "https://api.higgsfield.ai"
GOOGLE = "https://generativelanguage.googleapis.com/v1beta"
PROVIDERS = ("auto", "existing", "heygen", "higgsfield", "gemini")


def save(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.replace(path)


def request(url, payload=None, headers=None, timeout=120):
    # Never follow an API redirect carrying credentials to an unrelated origin.
    from urllib.request import HTTPRedirectHandler, build_opener
    class SameOrigin(HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, hdrs, newurl):
            if urlparse(req.full_url).netloc != urlparse(newurl).netloc:
                raise RuntimeError("API redirect refused")
            return super().redirect_request(req, fp, code, msg, hdrs, newurl)
    req = Request(url, data=json.dumps(payload).encode() if payload is not None else None,
                  headers={"Content-Type": "application/json", **(headers or {})})
    try:
        with build_opener(SameOrigin()).open(req, timeout=timeout) as response:
            return json.load(response)
    except HTTPError as exc:
        raise RuntimeError(f"Provider HTTP {exc.code}; check account access and request settings") from None
    except (URLError, TimeoutError):
        raise RuntimeError("Network outcome unknown; resume the saved job, do not submit a new one") from None


def credentials(provider):
    if provider == "gemini":
        key = os.environ.get("GEMINI_API_KEY")
        if not key:
            raise ValueError("Set GEMINI_API_KEY in the server environment")
        return {"x-goog-api-key": key}
    kid, secret = os.environ.get("HF_API_KEY_ID"), os.environ.get("HF_API_KEY_SECRET")
    if not kid or not secret:
        raise ValueError("Set HF_API_KEY_ID and HF_API_KEY_SECRET, or use transport=mcp")
    return {"Authorization": f"Key {kid}:{secret}"}


def choose(scene, available):
    explicit = scene.get("provider", "auto")
    if explicit not in PROVIDERS:
        raise ValueError(f"Unknown provider: {explicit}")
    if explicit != "auto":
        return explicit, "בחירה ידנית"
    if scene.get("asset"):
        return "existing", "שימוש בחומר קיים ללא עלות יצירה"
    if scene.get("kind") == "avatar":
        return "heygen", "אווטאר מדבר: מסלול הייג׳ן הקיים"
    if scene.get("references") or scene.get("previous_interaction_id") or scene.get("kind") == "edit":
        return "gemini", "תמונות ייחוס או עריכת סצנה: ג׳ימיני אומני"
    if "higgsfield" in available:
        return "higgsfield", "קטע השלמה: היגספילד זמין"
    if "gemini" in available:
        return "gemini", "יצירת סצנה: ג׳ימיני זמין"
    raise ValueError("No generation provider available; configure API access or select Higgsfield MCP")


def plan(brief, available=None):
    """Explicit rules, not a claim to benchmark model quality. Override per scene."""
    if available is None:
        available = []
        if os.environ.get("GEMINI_API_KEY"):
            available.append("gemini")
        if (os.environ.get("HF_API_KEY_ID") and os.environ.get("HF_API_KEY_SECRET")) or brief.get("higgsfield_transport") == "mcp":
            available.append("higgsfield")
    scenes = brief.get("scenes", [])
    if not scenes:
        raise ValueError("Add at least one scene")
    ids = [s["id"] for s in scenes]
    if len(set(ids)) != len(ids) or any(not re.fullmatch(r"[A-Za-z0-9_-]+", i) for i in ids):
        raise ValueError("Scene ids must be unique letters, numbers, underscores or hyphens")
    routed = []
    for scene in scenes:
        provider, reason = choose(scene, available)
        if provider in ("gemini", "higgsfield") and provider not in available:
            raise ValueError(f"{scene['id']}: {provider} is required but not configured; no silent fallback")
        if provider == "existing" and not scene.get("asset"):
            raise ValueError("Existing scenes require asset")
        routed.append({**scene, "provider": provider, "reason": reason,
                       "transport": brief.get("higgsfield_transport", "api") if provider == "higgsfield" else "api"})
    return {"title": brief.get("title", ""), "design": brief.get("design", "auto"),
            "scenes": routed, "note": "תוכנית בלבד. העלויות והזמינות דורשות בדיקה לפני יצירה."}


def body(scene):
    prompt = scene.get("prompt", "").strip()
    if not prompt:
        raise ValueError("A generation scene requires prompt")
    seconds = scene.get("duration", 5)
    if isinstance(seconds, bool) or not isinstance(seconds, int):
        raise ValueError("duration must be whole seconds")
    aspect = scene.get("aspect_ratio", "9:16")
    if aspect not in ("9:16", "16:9"):
        raise ValueError("Supported aspect ratios: 9:16 and 16:9")
    if scene["provider"] == "gemini":
        if not 3 <= seconds <= 15:
            raise ValueError("Omni duration must be 3–15 seconds")
        refs = scene.get("references", [])
        if len(refs) > 6:
            raise ValueError("Omni accepts at most six reference images")
        inputs = []
        for ref in refs:
            path = Path(ref)
            mime = mimetypes.guess_type(path.name)[0]
            if mime not in ("image/png", "image/jpeg", "image/webp") or path.stat().st_size > 10_000_000:
                raise ValueError("References must be local PNG/JPEG/WebP images under 10 MB")
            inputs.append({"type": "image", "mime_type": mime,
                           "data": base64.b64encode(path.read_bytes()).decode()})
        inputs.append({"type": "text", "text": prompt})
        result = {"model": scene.get("model", "gemini-omni-1.2-flash"), "input": inputs,
                  "response_format": {"type": "video", "duration": f"{seconds}s",
                                      "aspect_ratio": aspect, "resolution": scene.get("resolution", "720p")}}
        if scene.get("previous_interaction_id"):
            result["previous_interaction_id"] = scene["previous_interaction_id"]
        return GOOGLE + "/interactions", result
    # This documented text-to-video endpoint is deliberately pinned. New models
    # require their own verified schema, not a guessed model name or endpoint.
    if scene.get("references") or scene.get("previous_interaction_id"):
        raise ValueError("Higgsfield API adapter supports text-to-video only; use Omni for references")
    if not 4 <= seconds <= 15:
        raise ValueError("Seedance 2.0 duration must be 4–15 seconds")
    return HF + "/bytedance/seedance-2.0/text-to-video", {
        "prompt": prompt, "duration": seconds, "aspect_ratio": aspect,
        "resolution": scene.get("resolution", "720p"), "generate_audio": scene.get("generate_audio", False)}


def hf_status_url(url):
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.netloc != "api.higgsfield.ai" or not parsed.path.startswith("/requests/"):
        raise ValueError("Invalid Higgsfield status URL")
    return url


def download(url, dest):
    if urlparse(url).scheme != "https":
        raise ValueError("Media URL must use HTTPS")
    partial = dest.with_suffix(dest.suffix + ".part")
    with urlopen(url, timeout=120) as response, partial.open("wb") as output:
        while chunk := response.read(1024 * 1024):
            output.write(chunk)
    partial.replace(dest)


def generate(scene, directory, execute=False):
    """One stable job directory per scene/request. Never auto-retry a Google POST."""
    provider = scene["provider"]
    if provider not in PROVIDERS or provider == "auto":
        raise ValueError("Generate from a resolved plan with an explicit provider")
    if provider in ("existing", "heygen"):
        return {"provider": provider, "asset": scene.get("asset"), "status": "existing" if provider == "existing" else "use_existing_heygen_pipeline"}
    if provider == "higgsfield" and scene.get("transport") == "mcp":
        return {"status": "needs_connected_tool", "scene": scene,
                "steps": ["models_list(type=video): select a current model by purpose",
                          "quote_generation: inspect the exact credit quote",
                          "generate_video: submit using the approved budget",
                          "jobs_wait: recover this job, never create a duplicate",
                          "Download the completed clip and attach it to the story spec"],
                "note": "This Python process cannot invoke ChatGPT connectors. The assistant executes this handoff in the connected chat."}
    endpoint, payload = body(scene)
    if not execute:
        return {"provider": provider, "endpoint": endpoint, "status": "dry_run",
                "model": payload.get("model", "seedance-2.0"), "duration": scene.get("duration", 5),
                "note": "No request sent; separate API billing applies"}
    headers = credentials(provider)
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    state_path, output = directory / "job.json", directory / "clip.mp4"
    fingerprint = hashlib.sha256(json.dumps([endpoint, payload], sort_keys=True).encode()).hexdigest()
    state = json.loads(state_path.read_text()) if state_path.exists() else {
        "fingerprint": fingerprint, "provider": provider, "idempotency_key": str(uuid.uuid4()), "status": "prepared"}
    if state["fingerprint"] != fingerprint:
        raise ValueError("Job inputs changed. Use a new output directory for a new generation")
    if state["status"] == "completed" and output.exists():
        return {**state, "asset": str(output.resolve())}
    if state["status"] in ("failed", "nsfw", "canceled"):
        raise RuntimeError("Saved job ended unsuccessfully; inspect it before creating another")
    if not state.get("result"):
        if provider == "gemini" and state["status"] == "submitting":
            raise RuntimeError("Previous Google submission outcome unknown; check provider history before generating again")
        state["status"] = "submitting"
        save(state_path, state)
        extra = {"Idempotency-Key": state["idempotency_key"]} if provider == "higgsfield" else {}
        result = request(endpoint, payload, {**headers, **extra}, timeout=600)
        state.update(result=result, status=result.get("status", "submitted"))
        save(state_path, state)
    result = state["result"]
    if provider == "higgsfield":
        deadline, delay = time.monotonic() + 900, 2
        while result.get("status") not in ("completed", "failed", "nsfw", "canceled"):
            if time.monotonic() >= deadline:
                raise TimeoutError("Job still pending; rerun with the same directory to resume")
            time.sleep(delay)
            delay = min(delay * 1.5, 10)
            result = request(hf_status_url(state["result"]["status_url"]), headers=headers)
            # Some status responses omit status_url; retain the original handle.
            state.update(status=result["status"])
            save(state_path, state)
        if result.get("status") != "completed":
            state.update(status=result.get("status"), result={**state["result"], **result})
            save(state_path, state)
            raise RuntimeError(f"Generation ended: {result.get('status')}")
        state.update(result={**state["result"], **result}, status="completed")
        save(state_path, state)
        download(result["video"]["url"], output)
    else:
        videos = [c for step in result.get("steps", []) if step.get("type") == "model_output"
                  for c in step.get("content", []) if c.get("type") == "video" and c.get("data")]
        if not videos:
            raise RuntimeError("Google returned no inline video; inspect job.json, do not resubmit")
        output.write_bytes(base64.b64decode(videos[-1]["data"], validate=True))
        # Do not keep a second copy of the full video as base64 in the job log.
        state["result"] = {k: v for k, v in result.items() if k != "steps"}
        state["status"] = "completed"
        save(state_path, state)
    return {"status": "completed", "provider": provider, "asset": str(output.resolve()),
            "request_id": result.get("request_id", result.get("id"))}


def attach(spec, segment, asset):
    """Return an ordinary remix.story spec; generated and existing media mix freely."""
    spec = json.loads(json.dumps(spec))
    path = Path(asset).resolve()
    if not path.is_file():
        raise ValueError("Completed media file does not exist")
    target = next((s for s in spec["segments"] if s["id"] == segment), None)
    if target is None or target.get("kind") != "new":
        raise ValueError("Choose an existing 'new' story segment")
    target.setdefault("photos", []).append(str(path))
    return spec


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    a = sub.add_parser("plan")
    a.add_argument("brief")
    a.add_argument("--out")
    g = sub.add_parser("generate")
    g.add_argument("plan")
    g.add_argument("--scene", required=True)
    g.add_argument("--out", required=True, help="Stable job directory; reuse to resume")
    g.add_argument("--execute", action="store_true", help="Send a billable API request")
    t = sub.add_parser("attach")
    t.add_argument("spec")
    t.add_argument("--segment", required=True)
    t.add_argument("--asset", required=True)
    t.add_argument("--out", required=True)
    args = p.parse_args(argv)
    if args.command == "plan":
        result = plan(json.loads(Path(args.brief).read_text(encoding="utf-8")))
        if args.out:
            save(Path(args.out), result)
    elif args.command == "generate":
        data = json.loads(Path(args.plan).read_text(encoding="utf-8"))
        scene = next(s for s in data["scenes"] if s["id"] == args.scene)
        result = generate(scene, args.out, args.execute)
    else:
        result = attach(json.loads(Path(args.spec).read_text(encoding="utf-8")), args.segment, args.asset)
        save(Path(args.out), result)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
