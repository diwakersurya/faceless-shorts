"""
Local Antigravity CLI (`agy`) runner for Models Studio AI tasks (zero API key required).

Uses the locally installed `agy` CLI in non-interactive print mode (`agy -p ...`) with its built-in
`image-generator` subagent and `read_file` vision capability to:
  1. Generate character portraits from text descriptions
  2. Edit / refine an existing portrait from an instruction
  3. Generate 4-view orthographic A-pose turnaround sheets from a face photo
  4. Generate 2D full-color pose sprites from a reference A-pose/portrait
  5. Describe an uploaded character/object photo in one clean sentence
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import threading
from typing import List, Optional, Sequence

_IMAGE_PATH_RE = re.compile(
    r"(/[A-Za-z0-9_.\-/]+\.(?:png|jpg|jpeg|webp))",
    re.IGNORECASE,
)


def find_agy() -> Optional[str]:
    """Return absolute path to the local `agy` CLI binary, or None if not installed."""
    override = (os.environ.get("FACELESS_AGY_BIN") or "").strip()
    if override and os.path.isfile(override) and os.access(override, os.X_OK):
        return override
    found = shutil.which("agy")
    if found:
        return found
    for candidate in (
        os.path.expanduser("~/.local/bin/agy"),
        "/opt/homebrew/bin/agy",
        "/usr/local/bin/agy",
    ):
        if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    return None


def available() -> bool:
    return find_agy() is not None


def _extract_response_text(stdout: str) -> str:
    """Extract the final assistant text from `agy --output-format json` (or plain text fallback)."""
    raw = (stdout or "").strip()
    if not raw:
        return ""
    # Try parsing the whole output or the last JSON line
    candidates = [raw]
    lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
    if lines:
        candidates.append(lines[-1])
    for chunk in candidates:
        if not chunk.startswith("{"):
            continue
        try:
            data = json.loads(chunk)
        except Exception:
            continue
        if isinstance(data, dict):
            # Real `agy --output-format stream-json` final event: {"event":"result","result":{"response":"..."}}
            res_obj = data.get("result")
            if isinstance(res_obj, dict):
                resp = res_obj.get("response") or res_obj.get("text") or res_obj.get("output")
                if isinstance(resp, str) and resp.strip():
                    return resp.strip()
            for key in ("result", "response", "text", "output", "message", "content"):
                val = data.get(key)
                if isinstance(val, str) and val.strip():
                    return val.strip()
    return raw


def _find_generated_image_in_text(text: str, excluded: Sequence[str] = ()) -> Optional[str]:
    """Scan `agy` output for an existing generated image file path (excluding input reference paths)."""
    excluded_abs = {os.path.abspath(p) for p in excluded if p}
    matches = _IMAGE_PATH_RE.findall(text or "")
    # Prefer the last mentioned valid image path (usually the final output from image-generator)
    for m in reversed(matches):
        cand = m.strip()
        if not cand or not os.path.exists(cand):
            continue
        if os.path.abspath(cand) in excluded_abs:
            continue
        if os.path.getsize(cand) > 128:
            return cand
    return None


def _emit(msg: str) -> None:
    """Write a live progress line to stderr (streamed over WebSocket to the UI)."""
    line = (msg or "").rstrip()
    if line:
        print(line, file=sys.stderr, flush=True)


def _format_stream_event(obj: dict) -> Optional[str]:
    """Turn one `agy --output-format stream-json` NDJSON event into a readable terminal log line."""
    etype = str(obj.get("event") or obj.get("type") or "").strip().lower()
    if etype == "init":
        return "[agy] Session initialized."
    if etype == "step_update" and isinstance(obj.get("step_update"), dict):
        su = obj["step_update"]
        st = str(su.get("step_type") or "").strip()
        state = str(su.get("state") or "").strip()
        if st == "agent_response":
            if state == "DONE":
                dur = su.get("duration_seconds")
                return f"[agy] Response complete ({dur:.1f}s)" if isinstance(dur, (int, float)) else "[agy] Response complete"
            return None  # Don't spam every token delta line
        if st and st != "user_input":
            return f"[agy] Step: {st} ({state})" if state else f"[agy] Step: {st}"
        return None
    if etype == "result" and isinstance(obj.get("result"), dict):
        r = obj["result"]
        status = r.get("status") or "DONE"
        dur = r.get("duration_seconds")
        dur_s = f" in {dur:.1f}s" if isinstance(dur, (int, float)) else ""
        return f"[agy] Finished ({status}{dur_s})"
    if etype in ("tool_use", "tool_call"):
        name = obj.get("name") or obj.get("tool") or "tool"
        return f"[agy] Tool: {name}"
    if etype in ("error", "failed"):
        err = obj.get("error") or obj.get("message") or str(obj)
        return f"[agy] Error: {str(err)[:220]}"
    return None


def _run_agy(prompt: str, add_dirs: Sequence[str] = (), timeout: int = 240) -> str:
    """Invoke `agy -p` non-interactively, streaming live NDJSON events to stderr, and return the final response text."""
    agy_bin = find_agy()
    if not agy_bin:
        raise ValueError(
            "Local `agy` CLI was not found. Install Antigravity CLI (`agy`) or set FACELESS_AGY_BIN."
        )

    cmd = [
        agy_bin,
        "-p",
        prompt,
        "--mode",
        "auto",
        "--dangerously-skip-permissions",
        "--disable-slash-commands",
        "--output-format",
        "stream-json",
        "--print-timeout",
        f"{int(timeout)}s",
    ]
    seen_dirs = set()
    for d in add_dirs:
        if d and os.path.isdir(d):
            ad = os.path.abspath(d)
            if ad not in seen_dirs:
                seen_dirs.add(ad)
                cmd.extend(["--add-dir", ad])

    _emit(f"[agy] Launching {os.path.basename(agy_bin)} (timeout {int(timeout)}s)...")
    try:
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
        )
    except OSError as exc:
        raise ValueError(f"Could not launch agy CLI: {exc}") from exc

    stderr_lines: List[str] = []

    def _pump_stderr():
        assert proc.stderr is not None
        for raw_ln in proc.stderr:
            ln = raw_ln.rstrip()
            if ln:
                stderr_lines.append(ln)
                _emit(f"[agy:err] {ln}")

    err_thread = threading.Thread(target=_pump_stderr, daemon=True)
    err_thread.start()

    stdout_lines: List[str] = []
    collected_text: List[str] = []
    final_result = ""

    try:
        assert proc.stdout is not None
        for raw_ln in proc.stdout:
            ln = raw_ln.strip()
            if not ln:
                continue
            stdout_lines.append(ln)
            if ln.startswith("{"):
                try:
                    obj = json.loads(ln)
                except Exception:
                    _emit(f"[agy] {ln[:220]}")
                    collected_text.append(ln)
                    continue
                if isinstance(obj, dict):
                    pretty = _format_stream_event(obj)
                    if pretty:
                        _emit(pretty)
                    # Real `agy --output-format stream-json` result object: {"event":"result","result":{"response":"..."}}
                    res_obj = obj.get("result")
                    if isinstance(res_obj, dict):
                        resp = res_obj.get("response") or res_obj.get("text") or res_obj.get("output")
                        if isinstance(resp, str) and resp.strip():
                            final_result = resp.strip()
                    # Real `agy` streaming deltas: {"event":"step_update","step_update":{"step_type":"agent_response","text_delta":"..."}}
                    su = obj.get("step_update")
                    if isinstance(su, dict) and su.get("step_type") == "agent_response":
                        td = su.get("text_delta")
                        if isinstance(td, str):
                            collected_text.append(td)
                    # Fallback top-level string keys
                    for key in ("result", "response", "text", "output"):
                        val = obj.get(key)
                        if isinstance(val, str) and val.strip():
                            if str(obj.get("event") or obj.get("type") or "").lower() in ("result", "final", "done") or key == "result":
                                final_result = val.strip()
                            else:
                                collected_text.append(val)
            else:
                _emit(f"[agy] {ln[:220]}")
                collected_text.append(ln)

        proc.wait(timeout=timeout + 30)
    except subprocess.TimeoutExpired as exc:
        try:
            proc.kill()
            proc.wait(timeout=5)
        except Exception:
            pass
        _emit(f"[agy] Timed out after {timeout}s.")
        raise ValueError(f"agy CLI timed out after {timeout}s.") from exc
    finally:
        err_thread.join(timeout=2)
        try:
            if proc.stdout:
                proc.stdout.close()
            if proc.stderr:
                proc.stderr.close()
        except Exception:
            pass

    text = final_result or ("".join(collected_text).strip()) or _extract_response_text("\n".join(stdout_lines))
    if proc.returncode != 0 and not text:
        tail = stderr_lines[-1] if stderr_lines else (stdout_lines[-1] if stdout_lines else f"exit code {proc.returncode}")
        raise ValueError(f"agy CLI failed: {tail}")
    _emit(f"[agy] Completed (exit {proc.returncode}).")
    return text


def describe_image(image_path: str, prompt: str, timeout: int = 120) -> str:
    """Ask local `agy` CLI to inspect *image_path* and return a concise plain-text description."""
    if not image_path or not os.path.exists(image_path):
        return ""
    abs_img = os.path.abspath(image_path)
    full_prompt = (
        f"Read the image file at `{abs_img}` using read_file. "
        f"{prompt} "
        "Reply with ONLY the final plain-text description and nothing else."
    )
    text = _run_agy(full_prompt, add_dirs=[os.path.dirname(abs_img)], timeout=timeout)
    return " ".join(text.split()).strip().strip('"').strip("'")


def _extract_json_object(text: str) -> Optional[dict]:
    """Extract the outermost JSON object from *text*, tolerating markdown fences or prose lead-ins."""
    raw = (text or "").strip()
    if not raw:
        return None
    # Strip ```json ... ``` fences if present
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw, re.DOTALL | re.IGNORECASE)
    if fenced:
        try:
            obj = json.loads(fenced.group(1))
            if isinstance(obj, dict):
                return obj
        except Exception:
            pass
    start = raw.find("{")
    end = raw.rfind("}")
    if start != -1 and end > start:
        try:
            obj = json.loads(raw[start : end + 1])
            if isinstance(obj, dict):
                return obj
        except Exception:
            pass
    return None


def write_json(prompt: str, system: str = "", timeout: int = 150) -> Optional[dict]:
    """Ask local `agy` CLI to write a structured JSON object (e.g. a complete storyboard from a 1-line idea)."""
    if not available():
        return None
    full_prompt = (
        (f"{system.strip()}\n\n" if system and system.strip() else "")
        + prompt.strip()
        + "\n\nCRITICAL OUTPUT RULE: Reply with ONLY a single valid JSON object. "
        "Do NOT create or modify any files, do NOT run shell commands, and do NOT include markdown commentary outside the JSON."
    )
    text = _run_agy(full_prompt, timeout=timeout)
    return _extract_json_object(text)


def generate_image(
    prompt: str,
    output_path: str,
    refs: Sequence[str] = (),
    portrait: bool = True,
    timeout: int = 240,
) -> str:
    """Use local `agy` CLI + its built-in `image-generator` subagent to generate/edit an image into *output_path*."""
    abs_out = os.path.abspath(output_path)
    out_dir = os.path.dirname(abs_out)
    os.makedirs(out_dir, exist_ok=True)
    if os.path.exists(abs_out):
        try:
            os.remove(abs_out)
        except OSError:
            pass

    abs_refs = [os.path.abspath(r) for r in refs if r and os.path.exists(r)]
    add_dirs = [out_dir] + [os.path.dirname(r) for r in abs_refs]

    aspect_note = "vertical 3:4 portrait aspect ratio" if portrait else "widescreen 16:9 horizontal aspect ratio"
    ref_block = ""
    if abs_refs:
        ref_lines = "\n".join(f"- {r}" for r in abs_refs)
        ref_block = (
            f"\nReference image(s) to preserve identity/appearance from:\n{ref_lines}\n"
            "Pass these exact reference image file paths to the `image-generator` subagent.\n"
        )

    full_prompt = (
        "Use your `image-generator` subagent to generate the requested image.\n"
        f"Aspect ratio: {aspect_note}.\n"
        f"{ref_block}"
        f"Image brief:\n{prompt}\n\n"
        f"After `image-generator` returns the generated image path, copy that image file directly to:\n{abs_out}\n"
        "Then reply with ONLY the final absolute file path."
    )

    text = _run_agy(full_prompt, add_dirs=add_dirs, timeout=timeout)

    # 1. Best case: agy copied the image directly to abs_out
    if os.path.exists(abs_out) and os.path.getsize(abs_out) > 512:
        return abs_out

    # 2. Fallback: image-generator saved to an artifact/scratch path and agy printed it in its reply
    found = _find_generated_image_in_text(text, excluded=abs_refs)
    if found:
        shutil.copyfile(found, abs_out)
        return abs_out

    raise ValueError(
        "agy CLI finished without producing an image file. "
        f"Response: {(text or 'empty')[:220]}"
    )
