import os
import unittest
from faceless_shorts.config import TRANSITIONS, LANGUAGES, PROGRESS_BAR_CONFIG
from faceless_shorts.renderer import VideoRenderer
from faceless_shorts.script_generator import get_template

class TestRendererConfig(unittest.TestCase):
    def test_renderer_initialization_defaults(self):
        renderer = VideoRenderer()
        self.assertEqual(renderer.voice, "christopher")
        self.assertEqual(renderer.language, "en")
        self.assertEqual(renderer.transition, "flash")
        self.assertTrue(renderer.progress_bar)

    def test_renderer_hindi_voice_routing(self):
        renderer = VideoRenderer(language="hi")
        self.assertEqual(renderer.voice, "madhur")
        self.assertEqual(renderer.language, "hi")

    def test_renderer_spanish_voice_routing(self):
        renderer = VideoRenderer(language="es")
        self.assertEqual(renderer.voice, "alvaro")
        self.assertEqual(renderer.language, "es")

    def test_transition_configs(self):
        self.assertIn("flash", TRANSITIONS)
        self.assertIn("crossfade", TRANSITIONS)
        self.assertIn("slide", TRANSITIONS)
        self.assertIn("wipe", TRANSITIONS)
        self.assertIn("cut", TRANSITIONS)

    def test_progress_bar_colors(self):
        self.assertIn("hormozi", PROGRESS_BAR_CONFIG["colors_by_style"])
        self.assertIn("beast_pop", PROGRESS_BAR_CONFIG["colors_by_style"])
        self.assertIn("crimson_alert", PROGRESS_BAR_CONFIG["colors_by_style"])


class TestRenderPlan(unittest.TestCase):
    def test_plan_reports_reuse_retime_and_exact_change_reasons(self):
        import shutil
        import tempfile
        from faceless_shorts.script_generator import Scene, VideoScript

        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        script = VideoScript(
            title="Peppa Story",
            niche="custom",
            target_duration=20,
            hook="Rainy day",
            cta="",
            tags=[],
            visual_style="Bright 2D storybook",
            scenes=[
                Scene(index=1, text="Hello!", visual_prompt="Muddy puddle in garden", motion="punch_zoom_in"),
                Scene(index=2, text="Splash!", visual_prompt="Jumping in puddles", motion="pan_left"),
            ],
        )
        en = VideoRenderer(work_dir=tmp, language="en", video_engine="gemini")

        # Fresh project: everything regenerates with clear reason
        fresh = en.plan_render(script, reuse_voiceover=True, reuse_visuals=True)
        self.assertEqual(fresh["voice"]["action"], "regenerate")
        self.assertEqual(fresh["summary"]["regenerate"], 2)

        # Simulate already-generated voice + clips + manifests
        voice_file = os.path.join(tmp, "master_voice.mp3")
        with open(voice_file, "wb") as fh:
            fh.write(b"fake")
        en._save_voice_meta(
            voice_file, 10.0, [], [(0.0, 5.0, 5.0), (5.0, 10.0, 5.0)],
            voice_fingerprint=en._voice_fingerprint(script),
            voice_inputs=en._voice_inputs(script),
        )
        flash_dur = float(TRANSITIONS["flash"]["duration"])
        manifest = {}
        for i, sc in enumerate(script.scenes, 1):
            with open(os.path.join(tmp, f"clip_scene_{i:02d}.mp4"), "wb") as fh:
                fh.write(b"fake")
            manifest[str(i)] = {
                "fingerprint": en._scene_visual_fingerprint(sc, script.visual_style, "gemini", []),
                "inputs": en._scene_visual_inputs(sc, script.visual_style, "gemini", []),
                "duration": 5.0 + flash_dur if i == 1 else 5.0,
                "motion": sc.motion,
                "video_engine": "gemini",
            }
        en._save_visual_manifest(manifest)

        # Unchanged: voice and both clips reuse
        same = en.plan_render(script, reuse_voiceover=True, reuse_visuals=True)
        self.assertEqual(same["voice"]["action"], "reuse")
        self.assertEqual(same["summary"]["reuse"], 2)

        # Switch to Hindi + translated dialogue: voice regenerates (explaining language + dialogue),
        # while both Gemini video clips re-time locally with NO AI regeneration!
        hi_script = VideoScript(
            title="पेप्पा की कहानी",
            niche="custom",
            target_duration=20,
            hook="बारिश का दिन",
            cta="",
            tags=[],
            visual_style=script.visual_style,
            scenes=[
                Scene(index=1, text="नमस्ते!", visual_prompt=script.scenes[0].visual_prompt, motion="punch_zoom_in"),
                Scene(index=2, text="छपाक!", visual_prompt=script.scenes[1].visual_prompt, motion="pan_left"),
            ],
        )
        hi = VideoRenderer(work_dir=tmp, language="hi", video_engine="gemini")
        hi_plan = hi.plan_render(hi_script, reuse_voiceover=True, reuse_visuals=True)
        self.assertEqual(hi_plan["voice"]["action"], "regenerate")
        self.assertIn("language changed", hi_plan["voice"]["reason"].lower())
        self.assertEqual(hi_plan["summary"]["retime"], 2)
        self.assertEqual(hi_plan["summary"]["regenerate"], 0)

        # Edit scene 2's visual prompt: only scene 2 regenerates with exact reason
        hi_script.scenes[1].visual_prompt = "Rainbow over the sunny garden"
        edited = hi.plan_render(hi_script, reuse_voiceover=True, reuse_visuals=True)
        self.assertEqual(edited["scenes"][0]["action"], "retime")
        self.assertEqual(edited["scenes"][1]["action"], "regenerate")
        self.assertIn("visual prompt changed", edited["scenes"][1]["reason"].lower())
        self.assertEqual(edited["summary"]["paidRegenerate"], 1)
        self.assertEqual(edited["summary"]["existingClipsReplaced"], 1)
        self.assertTrue(edited["scenes"][1]["paid"])
        self.assertTrue(edited["scenes"][1]["hasExistingClip"])

        # With force_reuse_visuals=True: even the edited scene keeps its existing clip ($0)
        forced = hi.plan_render(hi_script, reuse_voiceover=True, reuse_visuals=True, force_reuse_visuals=True)
        self.assertEqual(forced["summary"]["regenerate"], 0)
        self.assertEqual(forced["summary"]["paidRegenerate"], 0)
        self.assertEqual(forced["summary"]["existingClipsReplaced"], 0)
        self.assertEqual(forced["scenes"][1]["action"], "retime")

    def test_legacy_manifest_model_fingerprint_still_reuses(self):
        import shutil
        import tempfile
        from faceless_shorts.my_models import Model
        from faceless_shorts.script_generator import Scene, VideoScript

        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        script = VideoScript(
            title="Cheeku Story",
            niche="custom",
            target_duration=15,
            hook="Rainy day",
            cta="",
            tags=[],
            visual_style="Bright 2D storybook",
            scenes=[
                Scene(index=1, text="Hello!", visual_prompt="Cheeku jumps in a puddle", motion="punch_zoom_in"),
            ],
        )
        fake_model = Model(
            id="cheeku",
            name="Cheeku",
            kind="character",
            description="Cheerful boy in red hoodie",
            created=1.0,
            style="2D storybook",
        )
        renderer = VideoRenderer(work_dir=tmp, language="en", video_engine="gemini", featuring=[fake_model])

        # Simulate a legacy manifest entry (no "inputs", hashed using model IDs only)
        voice_file = os.path.join(tmp, "master_voice.mp3")
        with open(voice_file, "wb") as fh:
            fh.write(b"fake")
        renderer._save_voice_meta(
            voice_file, 5.0, [], [(0.0, 5.0, 5.0)],
            voice_fingerprint=renderer._voice_fingerprint(script),
            voice_inputs=renderer._voice_inputs(script),
        )
        with open(os.path.join(tmp, "clip_scene_01.mp4"), "wb") as fh:
            fh.write(b"fake")
        legacy_fp = renderer._legacy_scene_visual_fingerprint(script.scenes[0], script.visual_style, "gemini", [fake_model])
        renderer._save_visual_manifest({
            "1": {
                "fingerprint": legacy_fp,
                "duration": 5.0,
                "motion": "punch_zoom_in",
                "video_engine": "gemini",
            }
        })

        plan = renderer.plan_render(script, reuse_voiceover=True, reuse_visuals=True)
        self.assertEqual(plan["scenes"][0]["action"], "reuse")
        self.assertEqual(plan["summary"]["regenerate"], 0)
        self.assertEqual(plan["summary"]["paidRegenerate"], 0)

    def test_manual_video_engine_never_bills_and_tracks_uploads(self):
        import shutil
        import tempfile
        from faceless_shorts.script_generator import Scene, VideoScript

        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        clip_upload = os.path.join(tmp, "veo_scene1.mp4")
        with open(clip_upload, "wb") as fh:
            fh.write(b"fake-mp4")

        script = VideoScript(
            title="Manual Veo Story",
            niche="custom",
            target_duration=15,
            hook="Hook",
            cta="",
            tags=[],
            visual_style="Bright 3D animation",
            scenes=[
                Scene(index=1, text="Line 1", visual_prompt="Shot 1", media_path=clip_upload),
                Scene(index=2, text="Line 2", visual_prompt="Shot 2"),
            ],
        )
        renderer = VideoRenderer(work_dir=tmp, language="en", video_engine="manual")
        plan = renderer.plan_render(script, reuse_voiceover=True, reuse_visuals=True)
        self.assertEqual(plan["summary"]["paidRegenerate"], 0)
        self.assertEqual(plan["scenes"][0]["action"], "retime")
        self.assertFalse(plan["scenes"][0]["paid"])
        self.assertEqual(plan["scenes"][1]["action"], "regenerate")
        self.assertFalse(plan["scenes"][1]["paid"])
        self.assertIn("gemini web / flow", plan["scenes"][1]["reason"].lower())

    def test_heygen_video_engine_plan_retime_and_key_helpers(self):
        import shutil
        import tempfile
        from faceless_shorts.integrations import HeyGenClient, save_user_settings
        from faceless_shorts.script_generator import Scene, VideoScript

        # Duration clamping to HeyGen heygen-video-1 bounds (5..30s)
        self.assertEqual(HeyGenClient.seconds_for(2.0), 5)
        self.assertEqual(HeyGenClient.seconds_for(7.4), 7)
        self.assertEqual(HeyGenClient.seconds_for(45.0), 30)

        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        settings_file = os.path.join(tmp, "settings.json")
        prev_sf = os.environ.get("FACELESS_SETTINGS_FILE")
        prev_hg = os.environ.pop("HEYGEN_API_KEY", None)
        os.environ["FACELESS_SETTINGS_FILE"] = settings_file
        try:
            self.assertIsNone(HeyGenClient.key_source())
            save_user_settings({"heygen_api_key": "hg_test_secret_1234"})
            self.assertEqual(HeyGenClient.key_source(), ("hg_test_secret_1234", "settings"))
        finally:
            if prev_sf is None:
                os.environ.pop("FACELESS_SETTINGS_FILE", None)
            else:
                os.environ["FACELESS_SETTINGS_FILE"] = prev_sf
            if prev_hg is not None:
                os.environ["HEYGEN_API_KEY"] = prev_hg

        # Render plan marks fresh heygen scene as paid, and existing matching clip as retime ($0) on voice change
        script = VideoScript(
            title="HeyGen Reel",
            niche="custom",
            target_duration=10,
            hook="Hook",
            cta="",
            tags=[],
            visual_style="Cinematic 3D",
            scenes=[Scene(index=1, text="Hello world", visual_prompt="Astronaut floating in neon nebula")],
        )
        renderer = VideoRenderer(work_dir=tmp, language="en", video_engine="heygen")
        fresh = renderer.plan_render(script, reuse_voiceover=True, reuse_visuals=True)
        self.assertEqual(fresh["summary"]["paidRegenerate"], 1)
        self.assertTrue(fresh["scenes"][0]["paid"])
        self.assertEqual(fresh["scenes"][0]["engine"], "heygen")

        with open(os.path.join(tmp, "clip_scene_01.mp4"), "wb") as fh:
            fh.write(b"fake-mp4")
        renderer._save_visual_manifest({
            "1": {
                "fingerprint": renderer._scene_visual_fingerprint(script.scenes[0], script.visual_style, "heygen", []),
                "inputs": renderer._scene_visual_inputs(script.scenes[0], script.visual_style, "heygen", []),
                "duration": 5.0,
                "motion": "punch_zoom_in",
                "video_engine": "heygen",
            }
        })
        retime = renderer.plan_render(script, reuse_voiceover=True, reuse_visuals=True)
        self.assertEqual(retime["scenes"][0]["action"], "retime")
        self.assertEqual(retime["summary"]["paidRegenerate"], 0)

    def test_use_video_audio_skips_tts_in_plan_and_builds_word_timings(self):
        import shutil
        import tempfile
        from faceless_shorts.script_generator import Scene, VideoScript

        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        script = VideoScript(
            title="Native Audio Reel",
            niche="custom",
            target_duration=12,
            hook="Hook",
            cta="",
            tags=[],
            visual_style="Bright 2D",
            scenes=[
                Scene(index=1, text="Hello there friend", visual_prompt="Shot 1", duration_estimate=5.0),
                Scene(index=2, text="Goodbye now", visual_prompt="Shot 2", duration_estimate=4.0),
            ],
        )
        renderer = VideoRenderer(work_dir=tmp, language="en", video_engine="manual", use_video_audio=True)
        plan = renderer.plan_render(script, reuse_voiceover=False, reuse_visuals=True)
        self.assertEqual(plan["voice"]["action"], "reuse")
        self.assertIn("built-in audio", plan["voice"]["reason"].lower())

        words, total_dur, timings = renderer._timings_from_video_clips(script, None)
        self.assertAlmostEqual(total_dur, 9.0, places=2)
        self.assertEqual(len(timings), 2)
        self.assertEqual(len(words), 5)


if __name__ == "__main__":
    unittest.main()
