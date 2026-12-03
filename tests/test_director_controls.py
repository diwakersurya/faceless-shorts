"""Unit tests for the director-control improvements:
- Text-aligned scene cut mapping (no drift on TTS number/hyphen expansion)
- Per-scene overrides (seed, video_engine, media_path, headline) & forward-compatible Scene.from_dict
- Subtitle position, words-per-screen, and toggle overrides
- Stickman non-Latin script detection & font fallback
- mflux local image caching & stock B-roll integration
- Decoupled transition whoosh SFX without background music
- CLI `script` drafting and `options` JSON payload
"""

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

from faceless_shorts import cli, stickman
from faceless_shorts.config import SUBTITLE_POSITIONS, VIDEO_ENGINES
from faceless_shorts.renderer import VideoRenderer
from faceless_shorts.script_generator import Scene, VideoScript, _direction_instructions, create_or_get_script
from faceless_shorts.subtitles import SubtitleGenerator
from faceless_shorts.tts_engine import WordTimestamp
from faceless_shorts.visuals import VisualManager


class TestDirectorControls(unittest.TestCase):
    def test_scene_cut_alignment_resists_number_expansion_drift(self):
        """TTS expanding '99%' into 'ninety nine percent' must not shift scene 2's cut."""
        scenes = [
            Scene(index=1, text="About 99% of people miss this.", visual_prompt="a"),
            Scene(index=2, text="Here is the real secret.", visual_prompt="b"),
        ]
        # Notice TTS produced 8 words for scene 1 (instead of 6 in scene.text.split())
        spoken = [
            WordTimestamp("About", 0.0, 0.3, 0.3),
            WordTimestamp("ninety", 0.3, 0.6, 0.3),
            WordTimestamp("nine", 0.6, 0.9, 0.3),
            WordTimestamp("percent", 0.9, 1.3, 0.4),
            WordTimestamp("of", 1.3, 1.5, 0.2),
            WordTimestamp("people", 1.5, 1.9, 0.4),
            WordTimestamp("miss", 1.9, 2.2, 0.3),
            WordTimestamp("this", 2.2, 2.5, 0.3),
            WordTimestamp("Here", 2.8, 3.1, 0.3),
            WordTimestamp("is", 3.1, 3.3, 0.2),
            WordTimestamp("the", 3.3, 3.5, 0.2),
            WordTimestamp("real", 3.5, 3.8, 0.3),
            WordTimestamp("secret", 3.8, 4.3, 0.5),
        ]
        renderer = VideoRenderer()
        bounds = renderer._map_words_to_scenes(scenes, spoken, total_duration=4.6)
        self.assertEqual(len(bounds), 2)
        # Scene 1 should end right where "Here" begins (2.8s), NOT at word index 6 ("miss" @ 1.9s)
        self.assertAlmostEqual(bounds[0][1], 2.8, places=2)
        self.assertAlmostEqual(bounds[1][0], 2.8, places=2)
        self.assertAlmostEqual(bounds[1][1], 4.6, places=2)

    def test_scene_from_dict_supports_new_fields_and_ignores_unknown(self):
        raw = {
            "title": "Test",
            "niche": "custom",
            "target_duration": 30,
            "hook": "Hi",
            "scenes": [
                {
                    "index": 1,
                    "text": "First line.",
                    "visual_prompt": "sunset",
                    "seed": 42,
                    "video_engine": "stickman",
                    "media_path": "/tmp/clip.mp4",
                    "headline": "BIG HOOK",
                    "future_unknown_field": True,
                }
            ],
            "cta": "Follow",
            "tags": ["#test"],
        }
        script = VideoScript.from_dict(raw)
        self.assertEqual(script.scenes[0].seed, 42)
        self.assertEqual(script.scenes[0].video_engine, "stickman")
        self.assertEqual(script.scenes[0].media_path, "/tmp/clip.mp4")
        self.assertEqual(script.scenes[0].headline, "BIG HOOK")

    def test_subtitle_position_and_words_per_screen_overrides(self):
        gen = SubtitleGenerator(style_name="hormozi", position="top", words_per_screen=2)
        self.assertEqual(gen.words_per_screen, 2)
        self.assertEqual(gen.style_config["margin_v"], SUBTITLE_POSITIONS["top"]["margin_v"])

    def test_stickman_detects_non_latin_scripts_and_loads_font(self):
        self.assertEqual(stickman._detect_script("नमस्ते दुनिया"), "hi")
        self.assertEqual(stickman._detect_script("こんにちは"), "ja")
        self.assertEqual(stickman._detect_script("مرحبا"), "ar")
        self.assertEqual(stickman._detect_script("Привет"), "ru")
        self.assertEqual(stickman._detect_script("Hello World"), "en")
        # Loading fonts should never raise even for non-Latin scripts
        for code in ("en", "hi", "ja", "ar", "ru"):
            self.assertIsNotNone(stickman._font(48, code))

    def test_direction_instructions_include_count_tone_and_stickman(self):
        text = _direction_instructions(scene_count=4, tone="witty and punchy", for_stickman=True)
        self.assertIn("4 scenes", text)
        self.assertIn("witty and punchy", text)
        self.assertIn("stick", text)
        self.assertIn("meditate", text)

    def test_brief_story_turns_directly_into_scenes_without_clickbait(self):
        story = (
            "A tired kid keeps scrolling his phone at midnight.\n"
            "His mom opens the door and asks why he is awake.\n"
            "He hides the phone under the pillow and pretends to snore.\n"
            "Then his alarm rings for his 8 AM exam."
        )
        script = create_or_get_script(story, language="en", use_llm=False)
        self.assertEqual(len(script.scenes), 4)
        self.assertNotIn("brutal truth", script.title.lower())
        self.assertNotIn("nobody tells you", script.scenes[0].text.lower())
        self.assertIn("tired kid", script.scenes[0].text.lower())
        self.assertIn("8 am exam", script.scenes[3].text.lower())

    def test_create_or_get_script_respects_scene_count_for_builtin_builder(self):
        script = create_or_get_script("quantum tea brewing", language="en", use_llm=False, scene_count=3)
        self.assertEqual(len(script.scenes), 3)

    def test_stock_engine_registered_and_options_json_includes_new_fields(self):
        self.assertIn("stock", VIDEO_ENGINES)
        self.assertNotIn("fastmetal", VIDEO_ENGINES)
        buf = io.StringIO()
        with redirect_stdout(buf):
            cli.print_options()
        opts = json.loads(buf.getvalue())
        self.assertIn("subtitlePositions", opts)
        self.assertIn("vfx", opts)
        self.assertIn("motions", opts)
        self.assertIn("stickActions", opts)
        self.assertIn("scriptModels", opts)
        self.assertNotIn("fastmetal", opts)
        self.assertTrue(any(e["value"] == "stock" for e in opts["videoEngines"]))
        self.assertFalse(any(e["value"] == "fastmetal" for e in opts["videoEngines"]))
        self.assertFalse(any(e["value"] in ("comfyui", "flux2-klein", "z-image-turbo") for e in opts["imageEngines"]))
        self.assertIn("preview", opts["subtitleStyles"][0])

    def test_dialogue_mode_and_stickman_speaking_animation(self):
        plan = stickman.storyboard_for("", 0, {"action": "talk", "other": "angry", "character": "kid", "other_character": "lady"})
        for speaker in (None, "main", "other"):
            frame = stickman.draw_frame(1.5, plan, 4.0, speaking=speaker)
            self.assertEqual(frame.size, (stickman.W * stickman.S, stickman.H * stickman.S))
        renderer = VideoRenderer(speech_mode="dialogue", other_voice="aria", subtitles_enabled=False)
        self.assertEqual(renderer.speech_mode, "dialogue")
        self.assertEqual(renderer.other_voice, "aria")
        self.assertFalse(renderer.subtitles_enabled)

    def test_voice_meta_save_and_load_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            renderer = VideoRenderer(work_dir=tmp)
            voice_file = os.path.join(tmp, "master_voice.mp3")
            with open(voice_file, "wb") as f:
                f.write(b"fake-audio")
            words = [WordTimestamp("Hello", 0.0, 0.5, 0.5), WordTimestamp("world", 0.6, 1.1, 0.5)]
            timings = [(0.0, 0.6, 0.6), (0.6, 1.2, 0.6)]
            renderer._save_voice_meta(voice_file, 1.2, words, timings)
            loaded = renderer._load_voice_meta(2)
            self.assertIsNotNone(loaded)
            audio_path, loaded_words, dur, loaded_timings = loaded
            self.assertEqual(audio_path, voice_file)
            self.assertEqual(len(loaded_words), 2)
            self.assertAlmostEqual(dur, 1.2)
            self.assertEqual(len(loaded_timings), 2)
            # Scene count mismatch invalidates cached voiceover
            self.assertIsNone(renderer._load_voice_meta(3))

    def test_cli_script_command_outputs_valid_json(self):
        buf = io.StringIO()
        args = mock.Mock(
            topic="coffee history",
            niche=None,
            language="en",
            script_engine="auto",
            scenes=4,
            tone="curious",
            stickman=False,
            dialogue=False,
            json=True,
        )
        with redirect_stdout(buf):
            cli.run_script(args)
        data = json.loads(buf.getvalue())
        self.assertEqual(len(data["scenes"]), 4)
        self.assertIn("title", data)

    def test_direction_instructions_dialogue_vs_narrator(self):
        from faceless_shorts.script_generator import _direction_instructions

        dialogue_hint = _direction_instructions(4, "funny", False, dialogue_mode=True)
        self.assertIn("DIALOGUE MODE", dialogue_hint)
        self.assertNotIn("NARRATOR MODE", dialogue_hint)

        narrator_hint = _direction_instructions(4, "funny", False, dialogue_mode=False)
        self.assertIn("NARRATOR MODE", narrator_hint)
        self.assertNotIn("DIALOGUE MODE", narrator_hint)

    def test_visual_fingerprint_reuses_visuals_across_language_variants(self):
        from faceless_shorts.script_generator import Scene

        with tempfile.TemporaryDirectory() as tmp:
            renderer = VideoRenderer(work_dir=tmp)
            en_scene = Scene(index=1, text="Hello world", visual_prompt="Warm cozy bedroom at night", motion="pan_left")
            hi_scene = Scene(index=1, text="नमस्ते दुनिया", visual_prompt="Warm cozy bedroom at night", motion="pan_left")
            edited_visual = Scene(index=1, text="नमस्ते दुनिया", visual_prompt="Sunny rooftop in the morning", motion="pan_left")

            # Changing only spoken text / language keeps the exact same fingerprint for image & AI video scenes
            self.assertEqual(
                renderer._scene_visual_fingerprint(en_scene, "cozy anime", "none", []),
                renderer._scene_visual_fingerprint(hi_scene, "cozy anime", "none", []),
            )
            self.assertEqual(
                renderer._scene_visual_fingerprint(en_scene, "cozy anime", "gemini", []),
                renderer._scene_visual_fingerprint(hi_scene, "cozy anime", "gemini", []),
            )
            # Changing visual_prompt invalidates ONLY that scene
            self.assertNotEqual(
                renderer._scene_visual_fingerprint(hi_scene, "cozy anime", "none", []),
                renderer._scene_visual_fingerprint(edited_visual, "cozy anime", "none", []),
            )
            # Stickman includes spoken text so lip-sync updates for the new language
            self.assertNotEqual(
                renderer._scene_visual_fingerprint(en_scene, "cozy anime", "stickman", []),
                renderer._scene_visual_fingerprint(hi_scene, "cozy anime", "stickman", []),
            )

    def test_synthesize_dialogue_has_zero_audio_timing_drift(self):
        import wave
        from faceless_shorts.script_generator import Scene, VideoScript
        from faceless_shorts.tts_engine import AudioResult

        with tempfile.TemporaryDirectory() as tmp:
            # Create two real PCM WAV clips of exact known durations (1.2s and 0.9s),
            # while intentionally reporting inflated/wrong res.duration_sec (2.0s and 1.8s).
            def make_wav(name: str, seconds: float) -> str:
                p = os.path.join(tmp, name)
                with wave.open(p, "wb") as wf:
                    wf.setnchannels(2)
                    wf.setsampwidth(2)
                    wf.setframerate(48000)
                    wf.writeframes(b"\x00\x00\x00\x00" * int(48000 * seconds))
                return p

            wav1 = make_wav("s1.wav", 1.2)
            wav2 = make_wav("s2.wav", 0.9)
            fake_results = [
                AudioResult(audio_path=wav1, duration_sec=2.0, words=[WordTimestamp("Hi", 0.1, 0.5, 0.4)], text="Hi"),
                AudioResult(audio_path=wav2, duration_sec=1.8, words=[WordTimestamp("Hey", 0.1, 0.6, 0.5)], text="Hey"),
            ]
            renderer = VideoRenderer(work_dir=tmp, speech_mode="dialogue")
            renderer.tts = mock.Mock()
            renderer.tts.synthesize.side_effect = fake_results
            script = VideoScript(
                title="Dialogue sync",
                niche="custom",
                target_duration=10,
                hook="Hi",
                scenes=[
                    Scene(index=1, text="Hi", visual_prompt="room", speaker="Mom"),
                    Scene(index=2, text="Hey", visual_prompt="room", speaker="Kid"),
                ],
                cta="",
                tags=[],
            )
            master_wav, words, total_dur, timings = renderer._synthesize_dialogue(script)
            with wave.open(master_wav, "rb") as wf:
                actual_master_dur = wf.getnframes() / float(wf.getframerate())
            # Exact match to the millisecond: no inflated estimate drift!
            self.assertAlmostEqual(total_dur, 2.1, places=3)
            self.assertAlmostEqual(actual_master_dur, 2.1, places=3)
            self.assertAlmostEqual(timings[0][2], 1.2, places=3)
            self.assertAlmostEqual(timings[1][0], 1.2, places=3)
            self.assertAlmostEqual(timings[1][2], 0.9, places=3)
            # Second scene's word timestamp starts at exact scene 2 offset (1.2 + 0.1 = 1.3s)
            self.assertAlmostEqual(words[1].start_sec, 1.3, places=3)


if __name__ == "__main__":
    unittest.main()
