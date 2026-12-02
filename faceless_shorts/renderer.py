"""
Master Video Rendering Engine for Faceless Shorts.
Features:
- Continuous Stream Voice Synthesis (Zero MP3 Concatenation Desync)
- Frame-Accurate Speech, Visual Cut & Subtitle Synchronization
- High-Retention Scene Transitions (17 xfade cuts: flash, zoom, dissolve, pixelize, ...)
- Dynamic Retention Progress Bar (Glowing animated bottom bar for maximum completion rate)
- Punchy Ken Burns Dynamic Motion (10 camera moves incl. orbit sway, pulse, shockwave)
- Three-Stage Art Styling: AI prompt suffix -> offline PIL pixel-op -> FFmpeg grade
- Premium Post-FX Chain (bloom, halation, chromatic aberration, film grain, teal-orange, ...)
- Quality Profiles (draft/social/hd/cinematic/ultra: fps, CRF, encoder preset, resolution)
- Parallel AI image generation (network-bound scenes synthesized concurrently)
- Free image engines: Pollinations Flux / local ComfyUI / offline procedural
- ASS Karaoke Subtitles with Dynamic 118% Word Bounce & neon glow
- Studio Sound Design: Sub-Bass Drones, Transition Whoosh SFX & -14 LUFS Audio Ducking
"""

import difflib
import hashlib
import json
import os
import re
import shutil
import subprocess
import time
from typing import Dict, List, Optional, Sequence, Set, Tuple

from faceless_shorts.config import (
    CANVAS_WIDTH,
    CANVAS_HEIGHT,
    DEFAULT_FPS,
    ART_STYLES,
    TRANSITIONS,
    DEFAULT_TRANSITION,
    PROGRESS_BAR_CONFIG,
    LANGUAGES,
    DEFAULT_LANGUAGE,
    QUALITY_PROFILES,
    DEFAULT_QUALITY,
    DEFAULT_IMAGE_ENGINE,
    VIDEO_ENGINES,
    DEFAULT_VIDEO_ENGINE,
    TTS_ENGINES,
    DEFAULT_TTS_ENGINE,
    GEMINI_VIDEO_PRICE,
    SCENE_MOTIONS,
)
from faceless_shorts import my_models, stickman
from faceless_shorts.my_models import Model
from faceless_shorts.script_generator import VideoScript
from faceless_shorts.tts_engine import GeminiTTS, TTSEngine, WordTimestamp, load_custom_voiceover
from faceless_shorts.visuals import VisualManager
from faceless_shorts.subtitles import SubtitleGenerator
from faceless_shorts.audio import SoundEngine
from faceless_shorts.postfx import PostFX
from faceless_shorts.vfx import VFXManager, VFX_PRESETS

class VideoRenderer:
    def __init__(
        self,
        voice: Optional[str] = None,
        language: str = DEFAULT_LANGUAGE,
        subtitle_style: str = "hormozi",
        art_style: str = "hyperreal",
        transition: str = DEFAULT_TRANSITION,
        vfx: Optional[str] = None,
        progress_bar: bool = True,
        bg_music_preset: Optional[str] = "none",
        speech_rate: str = "+0%",
        work_dir: str = ".temp_render",
        quality: str = DEFAULT_QUALITY,
        fps: Optional[int] = None,
        effects: Optional[str] = None,
        engine: str = DEFAULT_IMAGE_ENGINE,
        crf: Optional[int] = None,
        encoder_preset: Optional[str] = None,
        video_engine: str = DEFAULT_VIDEO_ENGINE,
        tts_engine: str = DEFAULT_TTS_ENGINE,
        featuring: Sequence[Model] = (),
        subtitles_enabled: bool = True,
        subtitle_position: str = "auto",
        words_per_screen: Optional[int] = None,
        music_volume_db: float = -18.0,
        transition_sfx: Optional[bool] = None,
        voice_style: str = "",
        watermark: str = "",
        hook_title: str = "",
        speech_mode: str = "narrator",
        other_voice: Optional[str] = None,
        voice_map: Optional[Dict[str, str]] = None,
    ):
        self.language = (language or DEFAULT_LANGUAGE).lower()

        # Resolve voice according to language if not explicitly provided
        if not voice:
            if self.language in LANGUAGES:
                self.voice = LANGUAGES[self.language]["default_voice"]
            else:
                self.voice = "christopher"
        else:
            self.voice = voice

        self.transition = transition if transition in TRANSITIONS else DEFAULT_TRANSITION
        self.progress_bar = progress_bar
        self.subtitle_style = subtitle_style
        self.art_style = art_style if art_style in ART_STYLES else "hyperreal"
        self.bg_music_preset = bg_music_preset
        self.speech_rate = speech_rate
        self.work_dir = work_dir
        self.engine = engine or DEFAULT_IMAGE_ENGINE
        self.video_engine = video_engine if video_engine in VIDEO_ENGINES else DEFAULT_VIDEO_ENGINE
        self.featuring = list(featuring)  # your models, in every scene that does not name its own
        self.tts_engine = tts_engine if tts_engine in TTS_ENGINES else DEFAULT_TTS_ENGINE
        self.subtitles_enabled = bool(subtitles_enabled)
        self.subtitle_position = subtitle_position or "auto"
        self.words_per_screen = words_per_screen
        self.music_volume_db = float(music_volume_db)
        self.transition_sfx = transition_sfx  # None: auto (on when music is on); True/False: explicit
        self.voice_style = (voice_style or "").strip()
        self.watermark = (watermark or "").strip()
        self.hook_title = (hook_title or "").strip()
        self.speech_mode = speech_mode if speech_mode in ("narrator", "dialogue") else "narrator"
        self.other_voice = other_voice or None
        self.voice_map = {str(k): str(v) for k, v in (voice_map or {}).items() if v}

        # Quality profile: fps / CRF / x264 preset / audio bitrate / canvas size
        profile = QUALITY_PROFILES.get(quality, QUALITY_PROFILES[DEFAULT_QUALITY])
        self.quality = quality if quality in QUALITY_PROFILES else DEFAULT_QUALITY
        self.width = int(profile["width"])
        self.height = int(profile["height"])
        self.fps = int(fps or profile["fps"])
        self.crf = int(crf if crf is not None else profile["crf"])
        self.encoder_preset = encoder_preset or profile["preset"]
        self.audio_bitrate = profile["audio_bitrate"]

        # Premium post-FX chain (effect names and/or packs from PostFX)
        if isinstance(effects, str):
            self.effects = [e.strip() for e in effects.split(",") if e.strip()]
        elif isinstance(effects, list):
            self.effects = [str(e).strip() for e in effects if str(e).strip()]
        else:
            self.effects = []
        if "none" in self.effects or "nofx" in self.effects:
            self.effects = []

        # Parse VFX modes (overlay/particle pass)
        if isinstance(vfx, str):
            self.vfx_modes = [m.strip().lower() for m in vfx.split(",") if m.strip()]
        elif isinstance(vfx, list):
            self.vfx_modes = [m.lower() for m in vfx]
        else:
            self.vfx_modes = []

        self.tts = TTSEngine(default_voice=self.voice)
        self.visuals = VisualManager(
            cache_dir=os.path.join(work_dir, "cache"),
            art_style=self.art_style,
            engine=self.engine,
            width=self.width,
            height=self.height,
            fps=self.fps,
        )
        self.subtitles = SubtitleGenerator(
            style_name=subtitle_style,
            language=self.language,
            width=self.width,
            height=self.height,
            position=self.subtitle_position,
            words_per_screen=self.words_per_screen,
        )
        if self.video_engine == "stickman" and self.subtitle_position == "auto":
            # Captions go under the ground line the figures stand on, not across their legs.
            self.subtitles.style_config["margin_v"] = int(stickman.CAPTION_MARGIN_V * self.height / stickman.H)
        self.audio = SoundEngine()
        self.vfx_mgr = VFXManager(work_dir=work_dir)
        self.ffmpeg_bin, self.has_ass_filter = self._find_ffmpeg()

    @staticmethod
    def _check_ffmpeg_has_filter(exe: str, filter_name: str) -> bool:
        if not exe:
            return False
        try:
            res = subprocess.run(
                [exe, "-hide_banner", "-filters"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            blob = (res.stdout or "") + (res.stderr or "")
            for line in blob.splitlines():
                parts = line.split()
                if len(parts) >= 2 and parts[1] == filter_name:
                    return True
            return False
        except Exception:
            return False

    @classmethod
    def _find_ffmpeg(cls) -> Tuple[str, bool]:
        """Find the best ffmpeg binary and report whether it supports the 'ass' filter."""
        standard = shutil.which("ffmpeg") or "ffmpeg"
        for candidate in [
            "/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg",
            "/usr/local/opt/ffmpeg-full/bin/ffmpeg",
            standard,
        ]:
            if candidate and os.path.isfile(candidate) and os.access(candidate, os.X_OK):
                if cls._check_ffmpeg_has_filter(candidate, "ass"):
                    return candidate, True
        has_ass = cls._check_ffmpeg_has_filter(standard, "ass")
        return standard, has_ass

    def _map_words_to_scenes(
        self,
        scenes: List,
        all_words: List[WordTimestamp],
        total_duration: float
    ) -> List[Tuple[float, float, float]]:
        """
        Map continuous word stream to individual scenes to establish exact
        start, end, and duration boundaries for each visual clip.
        Uses sequence alignment against spoken words so TTS expansions ("99%" -> "ninety nine percent")
        or split hyphenated tokens never cause scene cuts to drift off-beat.
        Returns list of (start_time, end_time, duration).
        """
        if not scenes:
            return []
        total_words_count = len(all_words)
        if total_words_count == 0:
            per = max(total_duration / len(scenes), 1.0)
            return [(i * per, (i + 1) * per, per) for i in range(len(scenes))]

        # Build flat script token list with scene start indices, then align to all_words.
        plain = lambda w: re.sub(r"\W", "", w.lower())
        script_tokens: List[str] = []
        scene_token_starts: List[int] = []
        for scene in scenes:
            scene_token_starts.append(len(script_tokens))
            script_tokens.extend(scene.text.split())

        aligned_starts: Dict[int, int] = {}
        if script_tokens:
            matcher = difflib.SequenceMatcher(
                None,
                [plain(t) for t in script_tokens],
                [plain(w.word) for w in all_words],
                autojunk=False,
            )
            token_to_word: Dict[int, int] = {}
            for block in matcher.get_matching_blocks():
                for k in range(block.size):
                    token_to_word[block.a + k] = block.b + k
            for s_idx, tok_start in enumerate(scene_token_starts):
                tok_end = scene_token_starts[s_idx + 1] if s_idx + 1 < len(scene_token_starts) else len(script_tokens)
                for t_idx in range(tok_start, tok_end):
                    if t_idx in token_to_word:
                        aligned_starts[s_idx] = token_to_word[t_idx]
                        break

        scene_boundaries: List[Tuple[float, float, float]] = []
        for i, scene in enumerate(scenes):
            scene_start = 0.0 if i == 0 else scene_boundaries[-1][1]
            if i == len(scenes) - 1:
                scene_end = total_duration
            else:
                next_word_idx = aligned_starts.get(i + 1)
                if next_word_idx is None:
                    # Proportional fallback if next scene had no direct lexical match
                    ratio = scene_token_starts[i + 1] / max(len(script_tokens), 1)
                    next_word_idx = min(int(round(ratio * total_words_count)), total_words_count - 1)
                if 0 <= next_word_idx < total_words_count:
                    scene_end = all_words[next_word_idx].start_sec
                else:
                    scene_end = scene_start + max((total_duration - scene_start) / max(len(scenes) - i, 1), 1.0)

            if scene_end <= scene_start:
                remaining = max(total_duration - scene_start, 1.0)
                scene_end = min(total_duration, scene_start + max(remaining / max(len(scenes) - i, 1), 0.5))

            duration = max(scene_end - scene_start, 0.5)
            scene_boundaries.append((scene_start, scene_start + duration, duration))

        return scene_boundaries

    def _fallback_concat(self, video_clips: List[str], output_path: str):
        """Standard lossless FFmpeg concat demuxer fallback."""
        video_concat_list = os.path.join(self.work_dir, "video_concat.txt")
        with open(video_concat_list, "w") as f:
            for v_file in video_clips:
                f.write(f"file '{os.path.abspath(v_file)}'\n")

        subprocess.run([
            self.ffmpeg_bin, "-y", "-f", "concat", "-safe", "0",
            "-i", video_concat_list,
            "-c", "copy",
            output_path
        ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def _find_custom_scene_video(
        self,
        script: VideoScript,
        scene_index: int,
        custom_images_dir: Optional[str],
    ) -> Optional[str]:
        """Return a user-provided video clip for this scene if scene.media_path or custom_images_dir has one."""
        scene = script.scenes[scene_index]
        video_exts = (".mp4", ".mov", ".webm", ".mkv")
        if scene.media_path and os.path.exists(scene.media_path) and scene.media_path.lower().endswith(video_exts):
            return scene.media_path
        candidates = []
        if custom_images_dir and os.path.exists(custom_images_dir):
            candidates.append(custom_images_dir)
        default_niche_dir = os.path.join("images", script.niche)
        if os.path.exists(default_niche_dir):
            candidates.append(default_niche_dir)
        for base in candidates:
            for ext in video_exts:
                for name in (f"scene_{scene_index + 1:02d}{ext}", f"scene_{scene_index + 1}{ext}"):
                    p = os.path.join(base, name)
                    if os.path.exists(p):
                        return p
        return None

    def _resolve_scene_image(
        self,
        script: VideoScript,
        scene_index: int,
        dest_path: str,
        enable_ai_images: bool,
        custom_images_dir: Optional[str]
    ) -> Tuple[str, str]:
        """
        Resolve the source visual for a scene in priority order:
        scene.media_path -> custom folder -> workspace images/<niche>/ -> AI engine -> procedural.
        Returns (resolved_image_path, source_label).
        """
        scene = script.scenes[scene_index]
        img_exts = (".jpg", ".png", ".jpeg", ".webp")
        if scene.media_path and os.path.exists(scene.media_path) and scene.media_path.lower().endswith(img_exts):
            shutil.copy(scene.media_path, dest_path)
            return dest_path, f"custom:{scene.media_path}"

        candidates = []
        if custom_images_dir and os.path.exists(custom_images_dir):
            candidates.append(custom_images_dir)
        default_niche_dir = os.path.join("images", script.niche)
        if os.path.exists(default_niche_dir):
            candidates.append(default_niche_dir)

        for base in candidates:
            for ext in img_exts:
                c1 = os.path.join(base, f"scene_{scene_index+1:02d}{ext}")
                c2 = os.path.join(base, f"scene_{scene_index+1}{ext}")
                if os.path.exists(c1):
                    shutil.copy(c1, dest_path)
                    return dest_path, f"custom:{c1}"
                if os.path.exists(c2):
                    shutil.copy(c2, dest_path)
                    return dest_path, f"custom:{c2}"

        if enable_ai_images:
            return dest_path, "ai"

        return self.visuals.generate_procedural_background(
            output_path=dest_path, topic=script.scenes[scene_index].text
        ), "procedural"

    def _synthesize_dialogue(
        self, script: VideoScript
    ) -> Tuple[str, List[WordTimestamp], float, List[Tuple[float, float, float]]]:
        """Synthesize each scene with its speaking character's voice and concatenate into one continuous WAV."""
        from faceless_shorts.tts_engine import probe_audio_duration

        scene_audio_paths: List[str] = []
        all_words: List[WordTimestamp] = []
        scene_timings: List[Tuple[float, float, float]] = []
        cursor = 0.0

        for i, scene in enumerate(script.scenes):
            speaker = (scene.speaker or "main").strip()
            mapped = self.voice_map.get(speaker) or self.voice_map.get(speaker.lower())
            chosen = scene.voice or mapped or (self.other_voice if speaker == "other" and self.other_voice else self.voice)
            print(f"    → Scene {i + 1}/{len(script.scenes)}: Synthesizing voice ({speaker}, {chosen})...", flush=True)
            ext = ".wav" if self.tts_engine == "gemini" else ".mp3"
            out_path = os.path.join(self.work_dir, f"dialogue_scene_{i + 1:02d}{ext}")
            res = None
            if self.tts_engine == "gemini":
                res = GeminiTTS(chosen).synthesize(scene.text, out_path, style_prompt=self.voice_style)
            if res is None:
                fallback_voice = chosen if self.tts_engine != "gemini" else LANGUAGES.get(self.language, LANGUAGES[DEFAULT_LANGUAGE])["default_voice"]
                res = self.tts.synthesize(
                    text=scene.text,
                    output_path=os.path.join(self.work_dir, f"dialogue_scene_{i + 1:02d}.mp3"),
                    voice=fallback_voice,
                    rate=self.speech_rate,
                )
            dur = max(probe_audio_duration(res.audio_path), res.duration_sec, 0.6)
            for w in res.words:
                all_words.append(WordTimestamp(
                    word=w.word,
                    start_sec=w.start_sec + cursor,
                    end_sec=w.end_sec + cursor,
                    duration_sec=w.duration_sec,
                ))
            scene_timings.append((cursor, cursor + dur, dur))
            scene_audio_paths.append(res.audio_path)
            cursor += dur

        master_wav = os.path.join(self.work_dir, "master_dialogue.wav")
        if len(scene_audio_paths) == 1:
            shutil.copyfile(scene_audio_paths[0], master_wav)
        else:
            print(f"    → Merging {len(scene_audio_paths)} character voice tracks...", flush=True)
            inputs = []
            for p in scene_audio_paths:
                inputs.extend(["-i", p])
            concat_in = "".join(f"[{i}:a]" for i in range(len(scene_audio_paths)))
            subprocess.run(
                [
                    self.ffmpeg_bin, "-y", *inputs,
                    "-filter_complex", f"{concat_in}concat=n={len(scene_audio_paths)}:v=0:a=1[aout]",
                    "-map", "[aout]", "-ar", "48000", "-ac", "2", master_wav,
                ],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
        return master_wav, all_words, cursor, scene_timings

    def _scene_models(self, scene) -> List[Model]:
        """Your models in one scene: the ones the scene names itself, else the ones the whole short features."""
        if scene.featuring is None:
            return self.featuring
        try:
            return my_models.resolve(scene.featuring)
        except ValueError as e:
            print(f"    [!] Scene {scene.index}: {e} The scene is made without them.")
            return []

    def _save_voice_meta(
        self,
        audio_path: str,
        duration_sec: float,
        words: List[WordTimestamp],
        scene_timings: List[Tuple[float, float, float]],
    ) -> None:
        meta_path = os.path.join(self.work_dir, "voice_meta.json")
        payload = {
            "audio_path": os.path.basename(audio_path),
            "duration_sec": round(float(duration_sec), 4),
            "scene_timings": [[round(a, 4), round(b, 4), round(c, 4)] for a, b, c in scene_timings],
            "words": [
                {"word": w.word, "start_sec": w.start_sec, "end_sec": w.end_sec, "duration_sec": w.duration_sec}
                for w in words
            ],
        }
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False)

    def _load_voice_meta(
        self, n_scenes: int
    ) -> Optional[Tuple[str, List[WordTimestamp], float, List[Tuple[float, float, float]]]]:
        meta_path = os.path.join(self.work_dir, "voice_meta.json")
        if not os.path.exists(meta_path):
            return None
        try:
            with open(meta_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            audio_file = os.path.join(self.work_dir, str(data.get("audio_path") or ""))
            timings = data.get("scene_timings") or []
            if not os.path.exists(audio_file) or len(timings) != n_scenes:
                return None
            words = [
                WordTimestamp(
                    word=str(w["word"]),
                    start_sec=float(w["start_sec"]),
                    end_sec=float(w["end_sec"]),
                    duration_sec=float(w["duration_sec"]),
                )
                for w in (data.get("words") or [])
            ]
            scene_timings = [(float(a), float(b), float(c)) for a, b, c in timings]
            return audio_file, words, float(data["duration_sec"]), scene_timings
        except Exception:
            return None

    def _scene_visual_fingerprint(
        self,
        scene,
        visual_style: str,
        scene_video_engine: str,
        models: Sequence[Model],
    ) -> str:
        """
        Hash only the visual inputs for a scene so changing dialogue/language
        (e.g. English -> Hindi) reuses existing images/AI clips instead of regenerating them.
        Stickman clips include spoken text/speaker because mouth lip-sync & headlines depend on them.
        """
        payload: Dict[str, object] = {
            "visual_style": (visual_style or "").strip(),
            "visual_prompt": (scene.visual_prompt or "").strip(),
            "art_style": self.art_style,
            "image_engine": self.engine,
            "video_engine": scene_video_engine,
            "seed": scene.seed,
            "media_path": getattr(scene, "media_path", None) or "",
            "models": [m.id for m in models],
            "width": self.width,
            "height": self.height,
        }
        if scene_video_engine == "stickman":
            payload["text"] = (scene.text or "").strip()
            payload["stick"] = scene.stick or {}
            payload["headline"] = scene.headline or ""
            payload["speaker"] = scene.speaker or ""
            payload["speech_mode"] = self.speech_mode
        raw = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
        return hashlib.sha256(raw).hexdigest()[:16]

    def _load_visual_manifest(self) -> Dict[str, Dict]:
        path = os.path.join(self.work_dir, "visual_manifest.json")
        if not os.path.exists(path):
            return {}
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _save_visual_manifest(self, manifest: Dict[str, Dict]) -> None:
        path = os.path.join(self.work_dir, "visual_manifest.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(manifest, f, ensure_ascii=False, indent=2)

    def render(
        self,
        script: VideoScript,
        output_mp4_path: str,
        custom_bg_music: Optional[str] = None,
        custom_images_dir: Optional[str] = None,
        enable_ai_images: bool = True,
        custom_voiceover: Optional[str] = None,
        reuse_visuals: bool = False,
        regenerate_scenes: Optional[Set[int]] = None,
        reuse_voiceover: bool = False,
        stop_after: Optional[str] = None,
    ) -> str:
        """
        Execute full end-to-end automated production pipeline (or stop after 'voice' / 'visuals'
        for step-by-step review and editing in the Timeline Studio).
        Returns path to final rendered MP4 video (or the generated asset when stop_after is set).
        """
        start_time = time.time()
        os.makedirs(self.work_dir, exist_ok=True)
        os.makedirs(os.path.dirname(os.path.abspath(output_mp4_path)), exist_ok=True)
        regen_set = set(regenerate_scenes or ())

        n_scenes = len(script.scenes)
        full_text = " ".join(scene.text for scene in script.scenes)
        master_voice_path = os.path.join(self.work_dir, "master_voice.mp3")

        reused_voice = self._load_voice_meta(n_scenes) if (reuse_voiceover and stop_after != "voice") else None
        if reused_voice is not None:
            master_voice_path, all_words, total_duration, scene_timings = reused_voice
            print(f"\n🚀 [1/5] Reusing generated voiceover ({total_duration:.2f}s, {len(all_words)} words)...")
        elif custom_voiceover and os.path.exists(custom_voiceover):
            print(f"\n🚀 [1/5] Loading custom voiceover ({os.path.basename(custom_voiceover)})...")
            audio_res = load_custom_voiceover(custom_voiceover, full_text, language=self.language)
            # Copy into work_dir so project asset previews & reuse work reliably
            ext = os.path.splitext(custom_voiceover)[1] or ".mp3"
            local_voice = os.path.join(self.work_dir, f"master_voice{ext}")
            if os.path.abspath(custom_voiceover) != os.path.abspath(local_voice):
                shutil.copyfile(custom_voiceover, local_voice)
            master_voice_path = local_voice
            all_words = audio_res.words
            total_duration = audio_res.duration_sec
            scene_timings = self._map_words_to_scenes(script.scenes, all_words, total_duration)
            self._save_voice_meta(master_voice_path, total_duration, all_words, scene_timings)
        elif self.speech_mode == "dialogue" or len(set(self.voice_map.values())) > 1 or any(sc.voice for sc in script.scenes):
            print(f"\n🚀 [1/5] Synthesizing multi-character voices ({n_scenes} scenes)...")
            master_voice_path, all_words, total_duration, scene_timings = self._synthesize_dialogue(script)
            self._save_voice_meta(master_voice_path, total_duration, all_words, scene_timings)
        else:
            print(f"\n🚀 [1/5] Synthesizing continuous neural voiceover ({self.voice}, language={self.language})...")
            audio_res = None
            edge_voice = self.voice
            if self.tts_engine == "gemini":
                audio_res = GeminiTTS(self.voice).synthesize(
                    full_text,
                    os.path.join(self.work_dir, "master_voice.wav"),
                    style_prompt=self.voice_style,
                )
                if audio_res is None:
                    # self.voice names a Gemini voice here, so Edge-TTS takes the usual voice of the language.
                    edge_voice = LANGUAGES.get(self.language, LANGUAGES[DEFAULT_LANGUAGE])["default_voice"]
                    print(f"    [!] Gemini did not make the voice-over; Edge-TTS ({edge_voice}) speaks it instead.")
            if audio_res is None:
                audio_res = self.tts.synthesize(
                    text=full_text,
                    output_path=master_voice_path,
                    voice=edge_voice,
                    rate=self.speech_rate
                )
            master_voice_path = audio_res.audio_path
            all_words = audio_res.words
            total_duration = audio_res.duration_sec
            scene_timings = self._map_words_to_scenes(script.scenes, all_words, total_duration)
            self._save_voice_meta(master_voice_path, total_duration, all_words, scene_timings)

        print(f"    ✓ Spoken duration: {total_duration:.2f}s | Extracted words: {len(all_words)}")
        if stop_after == "voice":
            print(f"\n✨ Voiceover stage complete in {time.time() - start_time:.1f}s!")
            return master_voice_path

        # Transition configuration
        trans_cfg = TRANSITIONS.get(self.transition, TRANSITIONS["flash"])
        trans_name = trans_cfg.get("xfade_name")
        trans_dur = trans_cfg.get("duration", 0.0)
        use_xfade = bool(trans_name and trans_dur > 0 and n_scenes > 1)

        print(
            f"\n🎨 [2/5] Producing visuals | style='{self.art_style}' | engine='{self.engine}' | "
            f"{self.width}x{self.height}@{self.fps}fps (quality={self.quality})..."
        )

        # Rotating motion patterns so camera is constantly dynamic and engaging
        motion_rotation = SCENE_MOTIONS

        scene_models = [self._scene_models(scene) for scene in script.scenes]
        if any(scene_models):
            names = ", ".join(dict.fromkeys(m.name for models in scene_models for m in models))
            print(f"    → Featuring your models: {names}")

        def clip_duration(i: int) -> float:
            # When xfade is used, non-final clips have extra duration to provide overlap
            dur = scene_timings[i][2]
            return dur + trans_dur if (use_xfade and i < n_scenes - 1) else dur

        # ------------------------------------------- optional AI / custom video scene clips
        # Real motion per scene: custom clip, stickman, stock B-roll, FastMetal, or Gemini.
        # Each scene can override video_engine via scene.video_engine; failures fall through to image + Ken Burns.
        ai_video_clips: Dict[int, str] = {}
        effective_engines = [
            (scene.video_engine if scene.video_engine in VIDEO_ENGINES else self.video_engine)
            for scene in script.scenes
        ]
        if any(e == "gemini" for e in effective_engines):
            from faceless_shorts.integrations import GeminiClient
            gemini_indices = [i for i, e in enumerate(effective_engines) if e == "gemini"]
            seconds = sum(GeminiClient.seconds_for(clip_duration(i)) for i in gemini_indices)
            resolution = GeminiClient.video_resolution()
            print(f"    → Gemini video: {len(gemini_indices)} clips, {seconds} s at {resolution}, about "
                  f"${seconds * GEMINI_VIDEO_PRICE[resolution]:.2f} at list price "
                  f"(clips made before are reused, not paid for again).")

        def connected_prompt(scene_idx: int) -> str:
            """Combine shared reel visual_style + scene prompt + dialogue speaking cue + previous scene continuity."""
            sc = script.scenes[scene_idx]
            parts = []
            if script.visual_style:
                parts.append(f"Consistent reel visual style: {script.visual_style.strip()}")
            parts.append(sc.visual_prompt.strip() or sc.text.strip())
            if self.speech_mode == "dialogue":
                who = (sc.speaker or "the character").strip()
                spoken_line = sc.text.strip()[:140]
                parts.append(
                    f"The speaking character ({who}) is visibly talking on camera with expressive face and natural lip movement saying: \"{spoken_line}\""
                )
            if scene_idx > 0:
                prev_hint = (script.scenes[scene_idx - 1].visual_prompt or script.scenes[scene_idx - 1].text)[:90].strip()
                parts.append(f"Seamless continuation after previous shot ({prev_hint})")
            return ". ".join(p for p in parts if p)

        # Map named speakers in dialogue mode to stickman roles ("main" vs "other") so the right character's mouth animates.
        ordered_speakers = list(dict.fromkeys((sc.speaker or "main").strip() for sc in script.scenes))
        prev_manifest = self._load_visual_manifest()
        next_manifest: Dict[str, Dict] = {}
        scene_fingerprints: List[str] = []
        scene_unchanged: List[bool] = []

        for i, scene in enumerate(script.scenes):
            clip_path = os.path.join(self.work_dir, f"clip_scene_{i+1:02d}.mp4")
            scene_num = i + 1
            scene_ve = effective_engines[i]
            target_dur = clip_duration(i)
            motion = scene.motion or motion_rotation[i % len(motion_rotation)]
            fp = self._scene_visual_fingerprint(scene, script.visual_style, scene_ve, scene_models[i])
            scene_fingerprints.append(fp)

            prev_entry = prev_manifest.get(str(scene_num))
            visual_ok = (prev_entry is None) or (prev_entry.get("fingerprint") == fp)
            dur_ok = (prev_entry is None) or (abs(float(prev_entry.get("duration", target_dur)) - target_dur) <= 0.15)
            motion_ok = (prev_entry is None) or (prev_entry.get("motion") == motion)
            scene_unchanged.append(visual_ok)

            if reuse_visuals and scene_num not in regen_set and visual_ok and os.path.exists(clip_path):
                if scene_ve == "none":
                    if dur_ok and motion_ok:
                        print(f"    → Scene {scene_num}/{n_scenes}: Reusing existing clip", flush=True)
                        ai_video_clips[i] = clip_path
                        continue
                    # Duration or motion changed (e.g. translated to another language): reuse the image and only re-run fast Ken Burns.
                elif dur_ok:
                    print(f"    → Scene {scene_num}/{n_scenes}: Reusing existing clip", flush=True)
                    ai_video_clips[i] = clip_path
                    continue
                elif scene_ve in ("gemini", "stock"):
                    # Reuse the expensive AI/stock video clip and only re-fit its duration locally for the new voiceover!
                    tmp_src = os.path.join(self.work_dir, f"_retime_scene_{i+1:02d}.mp4")
                    shutil.copyfile(clip_path, tmp_src)
                    print(f"    → Scene {scene_num}/{n_scenes}: Reusing clip & fitting to new duration ({target_dur:.2f}s)...", flush=True)
                    fitted = self.visuals.fit_custom_video_clip(
                        tmp_src, clip_path, target_dur, fps=self.fps, width=self.width, height=self.height
                    )
                    try:
                        os.remove(tmp_src)
                    except OSError:
                        pass
                    if fitted:
                        ai_video_clips[i] = clip_path
                        continue

            custom_clip = self._find_custom_scene_video(script, i, custom_images_dir)
            if custom_clip:
                print(f"    → Scene {scene_num}/{n_scenes}: Fitting custom video clip ({os.path.basename(custom_clip)})...")
                if self.visuals.fit_custom_video_clip(
                    custom_clip, clip_path, target_dur, fps=self.fps, width=self.width, height=self.height
                ):
                    ai_video_clips[i] = clip_path
                    continue

            if scene_ve == "none":
                continue

            if scene_ve == "stickman":
                print(f"    → Scene {scene_num}/{n_scenes}: Generating stickman clip ({clip_duration(i):.2f}s)...", flush=True)
                speaking_role = None
                if self.speech_mode == "dialogue":
                    sp = (scene.speaker or "main").strip()
                    if sp in ("main", "other"):
                        speaking_role = sp
                    elif len(ordered_speakers) > 1 and sp == ordered_speakers[1]:
                        speaking_role = "other"
                    else:
                        speaking_role = "main"
                sc_start, sc_end, _ = scene_timings[i]
                scene_words = [
                    (max(0.0, w.start_sec - sc_start), max(0.01, w.end_sec - sc_start), w.word)
                    for w in all_words
                    if w.end_sec > sc_start and w.start_sec < sc_end
                ]
                if stickman.render_clip(
                    scene.text, clip_path, clip_duration(i), self.fps, self.width, self.height,
                    storyboard=scene.stick, index=i, models=scene_models[i],
                    speaking=speaking_role, speech_words=scene_words,
                ):
                    ai_video_clips[i] = clip_path
                else:
                    print(f"    [!] Scene {scene_num}: stickman clip unavailable, using image + Ken Burns instead.")
                continue

            if scene_ve == "stock":
                print(f"    → Scene {scene_num}/{n_scenes}: Fetching stock B-roll clip ({clip_duration(i):.2f}s)...")
                if self.visuals.render_ai_video_clip(
                    prompt=scene.visual_prompt,
                    output_video_path=clip_path,
                    duration=clip_duration(i),
                    fps=self.fps,
                    width=self.width,
                    height=self.height,
                    engine="stock",
                ):
                    ai_video_clips[i] = clip_path
                else:
                    print(f"    [!] Scene {scene_num}: stock B-roll unavailable, using image + Ken Burns instead.")
                continue

            start_image = None
            full_scene_prompt = connected_prompt(i)
            if scene_ve == "gemini" and scene_models[i]:
                print(f"    → Scene {scene_num}/{n_scenes}: Making its opening picture with your models ({self.engine})...")
                start_image = self.visuals.generate_ai_image(
                    full_scene_prompt, os.path.join(self.work_dir, f"opening_scene_{i+1:02d}.jpg"),
                    seed=scene.seed, models=scene_models[i], fallback=False,
                )
                if not start_image:
                    print(f"    [!] Scene {scene_num}: no opening picture; the clip gets your models as words instead.")
            print(f"    → Scene {scene_num}/{n_scenes}: Generating {scene_ve} video clip "
                  f"({clip_duration(i):.2f}s, takes a few minutes)...")
            if self.visuals.render_ai_video_clip(
                prompt=full_scene_prompt,
                output_video_path=clip_path,
                duration=clip_duration(i),
                fps=self.fps,
                width=self.width,
                height=self.height,
                engine=scene_ve,
                models=scene_models[i],
                start_image=start_image,
            ):
                ai_video_clips[i] = clip_path
            else:
                print(f"    [!] Scene {scene_num}: video clip unavailable, using image + Ken Burns instead.")

        # ---------------------------------------------------- resolve raw images
        raw_image_paths: List[str] = []
        ai_job_queue: List[Dict] = []
        for i, scene in enumerate(script.scenes):
            img_path = os.path.join(self.work_dir, f"image_scene_{i+1:02d}.jpg")
            scene_num = i + 1
            if i in ai_video_clips:
                raw_image_paths.append(img_path)  # placeholder, never read
                continue
            if reuse_visuals and scene_num not in regen_set and scene_unchanged[i] and os.path.exists(img_path):
                print(f"    → Scene {scene_num}/{n_scenes}: Reusing existing image", flush=True)
                raw_image_paths.append(img_path)
                continue
            resolved, source = self._resolve_scene_image(
                script, i, img_path, enable_ai_images, custom_images_dir
            )
            if source == "ai":
                full_scene_prompt = connected_prompt(i)
                print(f"    → Scene {scene_num}: Queued AI visual ('{scene.visual_prompt[:40]}...')")
                ai_job_queue.append({
                    "prompt": full_scene_prompt,
                    "output_path": img_path,
                    "seed": scene.seed,
                    "models": scene_models[i],
                })
                raw_image_paths.append(img_path)
            elif source.startswith("custom:"):
                print(f"    → Scene {scene_num}: Using high-res custom visual ({source.split(':', 1)[1]})")
                raw_image_paths.append(resolved)
            else:
                print(f"    → Scene {scene_num}: Offline procedural canvas")
                raw_image_paths.append(resolved)

        # Parallel network-bound AI generation (4 concurrent Flux requests)
        if ai_job_queue:
            print(f"    → Generating {len(ai_job_queue)} AI visuals in parallel...")
            self.visuals.generate_ai_images_parallel(ai_job_queue, max_workers=4)

        # ------------------------------------------- style transform + Ken Burns
        scene_video_clips: List[str] = []
        for i, scene in enumerate(script.scenes):
            if i in ai_video_clips:
                scene_video_clips.append(ai_video_clips[i])
                continue
            clip_dur = clip_duration(i)
            motion = scene.motion or motion_rotation[i % len(motion_rotation)]

            src_image = raw_image_paths[i]
            if not os.path.exists(src_image):  # safety net: AI job failed
                src_image = self.visuals.generate_procedural_background(
                    output_path=src_image, topic=scene.text)

            # Stage 2 of styling: offline PIL pixel-op (pixel art, chalkboard, ...)
            style_cfg = ART_STYLES.get(self.art_style, ART_STYLES["hyperreal"])
            if style_cfg.get("pixel_op"):
                styled_path = os.path.join(self.work_dir, f"styled_scene_{i+1:02d}.jpg")
                src_image = self.visuals.apply_art_style(src_image, styled_path)

            clip_path = os.path.join(self.work_dir, f"clip_scene_{i+1:02d}.mp4")
            print(f"    → Scene {i+1}/{n_scenes}: Rendering motion ({clip_dur:.2f}s, {motion})...", flush=True)
            self.visuals.render_ken_burns_clip(
                image_path=src_image,
                output_video_path=clip_path,
                duration=clip_dur,
                motion=motion,
                fps=self.fps,
                width=self.width,
                height=self.height,
            )
            scene_video_clips.append(clip_path)

        for i, scene in enumerate(script.scenes):
            next_manifest[str(i + 1)] = {
                "fingerprint": scene_fingerprints[i],
                "duration": round(clip_duration(i), 3),
                "motion": scene.motion or motion_rotation[i % len(motion_rotation)],
                "video_engine": effective_engines[i],
            }
        self._save_visual_manifest(next_manifest)

        if stop_after == "visuals":
            print(f"\n✨ Visuals stage complete ({len(scene_video_clips)} scenes) in {time.time() - start_time:.1f}s!")
            return scene_video_clips[-1] if scene_video_clips else self.work_dir

        # Assemble video scenes with transition
        raw_video_path = os.path.join(self.work_dir, "raw_video.mp4")
        if use_xfade:
            print(f"    → Applying '{trans_cfg['name']}' ({trans_dur}s) across {n_scenes} scene cuts...")
            try:
                filters = []
                current_input = "0:v"
                current_offset = 0.0
                inputs = []
                for clip in scene_video_clips:
                    inputs.extend(["-i", clip])
                for i in range(1, len(scene_video_clips)):
                    current_offset += scene_timings[i - 1][2]
                    next_input = f"{i}:v"
                    out_label = f"v0{i}" if i < len(scene_video_clips) - 1 else "outv"
                    filters.append(
                        f"[{current_input}][{next_input}]xfade=transition={trans_name}:duration={trans_dur}:offset={current_offset:.3f}[{out_label}]"
                    )
                    current_input = out_label
                filter_complex = ";".join(filters)

                xfade_cmd = [
                    "ffmpeg", "-y",
                    *inputs,
                    "-filter_complex", filter_complex,
                    "-map", f"[{current_input}]",
                    "-c:v", "libx264",
                    "-preset", self.encoder_preset,
                    "-crf", str(self.crf),
                    "-pix_fmt", "yuv420p",
                    raw_video_path
                ]
                subprocess.run(xfade_cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                print("    ✓ Scene transitions rendered with frame-accurate timing")
            except Exception as e:
                print(f"    [!] xfade failed ({e}). Falling back to clean direct cuts.")
                self._fallback_concat(scene_video_clips, raw_video_path)
        else:
            self._fallback_concat(scene_video_clips, raw_video_path)

        # Hollywood & Open-Source VFX Compositing Pass (Natron, Effekseer, OpenVDB, SVG.js, OpenToonz)
        if self.vfx_modes and "none" not in self.vfx_modes:
            print(f"\n✨ [2.5/5] Compositing VFX & Animation Suite ({', '.join(self.vfx_modes)})...")
            raw_video_path = self.vfx_mgr.apply_vfx_pipeline(
                base_video_path=raw_video_path,
                output_video_path=os.path.join(self.work_dir, "vfx_composite.mp4"),
                duration=total_duration,
                vfx_modes=self.vfx_modes
            )
            print("    ✓ VFX compositing, particle simulation & vector graphics applied")

        print(f"\n📝 [3/5] Generating synchronized bouncing subtitles ({self.subtitle_style}, lang={self.language})...")
        ass_path = os.path.join(self.work_dir, "master_subtitles.ass")
        self.subtitles.generate_ass_script(
            words=all_words,
            output_ass_path=ass_path
        )
        print(f"    ✓ Burned subtitles mapped to millisecond speech events")

        # Prepare audio: Clean studio voiceover, optional transition whooshes, and/or background music
        has_custom_music = bool(custom_bg_music and os.path.exists(custom_bg_music))
        has_preset_music = bool(
            self.bg_music_preset and self.bg_music_preset.lower() not in ["none", "off", "disable", "disabled", "false", ""]
        )
        has_music = has_custom_music or has_preset_music
        use_whoosh = has_music if self.transition_sfx is None else bool(self.transition_sfx)

        master_audio_path = os.path.join(self.work_dir, "master_audio.m4a")
        transition_sfx = None
        if use_whoosh and len(scene_timings) > 1:
            cut_times = [scene_timings[i][1] for i in range(len(scene_timings) - 1)]
            sfx_path = os.path.join(self.work_dir, "transition_whooshes.wav")
            transition_sfx = self.audio.generate_transition_track(
                output_path=sfx_path,
                total_duration=total_duration,
                transition_times=cut_times
            )

        if has_music:
            print(f"\n🎵 [4/5] Audio mixing & sidechain ducking ({'custom track' if has_custom_music else self.bg_music_preset}, {self.music_volume_db:.0f} dB)...")
            if has_custom_music:
                bg_music_path = custom_bg_music
            else:
                bg_music_path = os.path.join(self.work_dir, "procedural_music.wav")
                self.audio.generate_tension_drone(
                    output_path=bg_music_path,
                    duration_sec=total_duration + 3.0,
                    preset=self.bg_music_preset
                )

            # Mix with dynamic sidechain compression and -14 LUFS mastering
            self.audio.mix_with_ducking(
                voiceover_path=master_voice_path,
                background_music_path=bg_music_path,
                output_path=master_audio_path,
                bg_volume_db=self.music_volume_db,
                transition_sfx_path=transition_sfx
            )
            print("    ✓ Mixed with background music and mastered to -14 LUFS")
        elif transition_sfx:
            print("\n🎙️ [4/5] Mastering studio voiceover + transition whoosh SFX (-14 LUFS)...")
            self.audio.mix_voice_with_sfx(
                voiceover_path=master_voice_path,
                transition_sfx_path=transition_sfx,
                output_path=master_audio_path,
            )
            print("    ✓ Clean voiceover + transition whooshes mastered to -14 LUFS")
        else:
            print("\n🎙️ [4/5] Mastering clean studio voiceover (Zero background sound)...")
            self.audio.master_clean_voice(
                voiceover_path=master_voice_path,
                output_path=master_audio_path
            )
            print("    ✓ Pristine studio voiceover mastered to -14 LUFS (100% clean, no background sound)")

        print(f"\n🎬 [5/5] Final assembly: Post-FX grade → subtitles → retention bar → {self.quality} encode...")
        # Video graph: PostFX premium grade FIRST, then crisp subtitles & overlays on top, then progress bar
        fx_body = PostFX.build(
            self.effects,
            input_label="0:v",
            output_label="fx",
            duration=total_duration,
            width=self.width,
            height=self.height,
        )

        burn_filters = []
        if not self.subtitles_enabled:
            print("    → Subtitles disabled by request.")
        elif self.has_ass_filter:
            burn_filters.append(f"ass={ass_path}")
        else:
            print("    [!] Warning: Installed FFmpeg lacks 'libass' (ass filter). Video will render without burned subtitles.")
            print("        To enable styled ASS subtitles on macOS: brew install ffmpeg-full")

        # Optional hook title banner (first 2.8s) and subtle channel watermark
        if self.hook_title and self._check_ffmpeg_has_filter(self.ffmpeg_bin, "drawtext"):
            hook_file = os.path.join(self.work_dir, "hook_title.txt")
            with open(hook_file, "w", encoding="utf-8") as hf:
                hf.write(self.hook_title)
            hook_size = max(36, int(self.width * 0.056))
            hook_y = int(self.height * 0.13)
            burn_filters.append(
                f"drawtext=textfile='{hook_file}':fontsize={hook_size}:fontcolor=white:"
                f"borderw=4:bordercolor=black:box=1:boxcolor=black@0.55:boxborderw=18:"
                f"x=(w-text_w)/2:y={hook_y}:enable='between(t,0,2.8)'"
            )
        if self.watermark and self._check_ffmpeg_has_filter(self.ffmpeg_bin, "drawtext"):
            wm_file = os.path.join(self.work_dir, "watermark.txt")
            with open(wm_file, "w", encoding="utf-8") as wf:
                wf.write(self.watermark)
            wm_size = max(24, int(self.width * 0.03))
            wm_y = int(self.height * 0.05)
            burn_filters.append(
                f"drawtext=textfile='{wm_file}':fontsize={wm_size}:fontcolor=white@0.65:"
                f"borderw=2:bordercolor=black@0.45:x=(w-text_w)/2:y={wm_y}"
            )

        if self.progress_bar:
            bar_color = PROGRESS_BAR_CONFIG["colors_by_style"].get(
                self.subtitle_style,
                PROGRESS_BAR_CONFIG["default_color"]
            )
            bar_h = PROGRESS_BAR_CONFIG["height"]
            y_pos = self.height - bar_h - 4
            # A solid strip slides in from the left with overlay. drawbox cannot do this:
            # its expressions are not re-evaluated over time (`t` is thickness there) and
            # FFmpeg 9.1 rejects the old expression outright.
            bar_source = f"color=c={bar_color}:s={self.width}x{bar_h}:r={self.fps}[bar];"
            bar_overlay = f"[sub];[sub][bar]overlay=x='-w+w*t/{total_duration:.3f}':y={y_pos}:shortest=1"
        else:
            bar_source = bar_overlay = ""
        # Normalize to broadcast-standard limited range (TV) before encoding so
        # platforms never mis-read full-range (yuvj420p) luma.
        video_filters = f"{','.join(burn_filters) or 'null'}{bar_overlay},scale=out_range=tv,format=yuv420p"

        filter_complex = f"{fx_body};{bar_source}[fx]{video_filters}[vout]"

        final_cmd = [
            self.ffmpeg_bin, "-y",
            "-i", raw_video_path,
            "-i", master_audio_path,
            "-filter_complex", filter_complex,
            "-map", "[vout]",
            "-map", "1:a",
            "-c:v", "libx264",
            "-preset", self.encoder_preset,
            "-crf", str(self.crf),
            "-pix_fmt", "yuv420p",
            "-color_range", "tv",
            "-colorspace", "bt709",
            "-color_primaries", "bt709",
            "-color_trc", "bt709",
            "-c:a", "aac",
            "-b:a", self.audio_bitrate,
            "-ar", "48000",
            "-movflags", "+faststart",
            "-shortest",
            "-progress", "pipe:1",
            "-nostats",
            output_mp4_path
        ]

        proc = subprocess.Popen(final_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        last_pct = -5
        total_us = max(total_duration * 1_000_000.0, 1.0)
        if proc.stdout is not None:
            for raw_line in proc.stdout:
                line = raw_line.strip()
                if line.startswith("out_time_us="):
                    try:
                        us = int(line.split("=", 1)[1])
                        pct = max(0, min(99, int((us / total_us) * 100)))
                        if pct >= last_pct + 5:
                            last_pct = pct
                            print(f"    → Encoding final video: {pct}%", flush=True)
                    except ValueError:
                        pass
        stderr_text = proc.stderr.read() if proc.stderr is not None else ""
        proc.wait()
        if proc.returncode != 0:
            err_tail = "\n".join(stderr_text.strip().splitlines()[-10:]) if stderr_text else "Unknown error"
            raise RuntimeError(f"FFmpeg final assembly failed (code {proc.returncode}):\n{err_tail}")
        elapsed = time.time() - start_time
        print(f"\n✨ Video successfully rendered in {elapsed:.1f}s!")
        print(f"📦 Output path: {output_mp4_path}")

        return output_mp4_path
