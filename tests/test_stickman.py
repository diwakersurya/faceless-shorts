import os
import shutil
import subprocess
import tempfile
import unittest

from faceless_shorts import stickman
from faceless_shorts.config import VIDEO_ENGINES
from faceless_shorts.renderer import VideoRenderer
from faceless_shorts.script_generator import VIRAL_TEMPLATES, VideoScript


class TestStickman(unittest.TestCase):
    def test_engine_is_offered_and_moves_captions_under_the_ground(self):
        self.assertIn("stickman", VIDEO_ENGINES)
        renderer = VideoRenderer(video_engine="stickman")
        self.assertEqual(renderer.video_engine, "stickman")
        self.assertEqual(renderer.subtitles.style_config["margin_v"], stickman.CAPTION_MARGIN_V)
        self.assertEqual(VideoRenderer().subtitles.style_config["margin_v"], 700)

    def test_storyboard_comes_from_the_script_or_the_text(self):
        plan = stickman.storyboard_for("Stop lifting weights like an amateur.", 0)
        self.assertEqual(plan["action"], "lift")
        self.assertEqual(stickman.storyboard_for("Is it even possible?", 1)["bubble"], "?")
        # No keyword: the actions rotate with the scene number.
        self.assertEqual(stickman.storyboard_for("Plain words here.", 1)["action"], "point")
        # The script's own storyboard wins over the keywords, bubble included.
        plan = stickman.storyboard_for("Stop lifting weights.", 0, {"action": "wave", "headline": "Hello there"})
        self.assertEqual((plan["action"], plan["bubble"], plan["headline"]), ("wave", None, "Hello there"))
        # What a script may get wrong never raises: unknown actions and wrong types are replaced.
        plan = stickman.storyboard_for("Hello.", 0, {"action": "fly", "other": 7, "bubble": 42})
        self.assertEqual((plan["action"], plan["other"], plan["bubble"]), ("talk", None, "42"))
        self.assertEqual(stickman.storyboard_for("Hello.", 0, "not a dict")["action"], "talk")

    def test_expressive_actions_and_keyword_matching(self):
        self.assertGreaterEqual(len(stickman.ACTIONS), 30)
        self.assertEqual(stickman.storyboard_for("I just had a genius breakthrough!", 0)["action"], "idea")
        self.assertEqual(stickman.storyboard_for("Stop scrolling your phone at midnight.", 0)["action"], "sleep")
        self.assertEqual(stickman.storyboard_for("Stop scrolling your phone all day.", 0)["action"], "scroll")
        self.assertEqual(stickman.storyboard_for("That hilarious joke made me laugh.", 0)["action"], "laugh")
        self.assertEqual(stickman.storyboard_for("That was a huge mistake.", 0)["action"], "facepalm")
        self.assertEqual(stickman.storyboard_for("Feeling totally overwhelmed with burnout.", 0)["action"], "stress")

    def test_character_variants_draw_cleanly_solo_and_paired(self):
        for char in stickman.CHARACTERS:
            plan = stickman.storyboard_for(
                "", 0,
                {"action": "wave", "other": "idea", "character": char, "other_character": "kid", "bubble": "HI"},
            )
            self.assertEqual(plan["character"], char)
            self.assertEqual(plan["other_character"], "kid")
            frame = stickman.draw_frame(2.0, plan, 5.0)
            self.assertEqual(frame.size, (stickman.W * stickman.S, stickman.H * stickman.S), char)
        # Unknown character safely degrades to None
        self.assertIsNone(stickman.storyboard_for("", 0, {"character": "alien"})["character"])

    def test_every_action_draws_alone_and_as_the_second_figure(self):
        for name in stickman.ACTIONS:
            self.assertEqual(set(stickman.ACTIONS[name](1.3)), set(stickman.STAND), name)
            plan = stickman.storyboard_for("", 0, {"action": name, "other": name, "bubble": "?", "other_bubble": "!!", "headline": "one two three"})
            for t in (0.0, 0.4, 2.0, 4.9):
                frame = stickman.draw_frame(t, plan, 5.0, walk_in=True)
                self.assertEqual(frame.size, (stickman.W * stickman.S, stickman.H * stickman.S), name)

    def test_storyboard_survives_the_script_json_round_trip(self):
        script = VideoScript.from_dict(VIRAL_TEMPLATES["stoicism"].to_dict())
        self.assertEqual(script.scenes[0].stick["other"], "angry")
        for scene in script.scenes:
            self.assertIn(scene.stick["action"], stickman.ACTIONS)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "needs ffmpeg")
    def test_clip_has_the_length_and_size_asked_for(self):
        with tempfile.TemporaryDirectory() as tmp:
            clip = stickman.render_clip("Why do foxes hunt at dawn?", os.path.join(tmp, "clips", "a.mp4"), 1.0, 12, 540, 960)
            self.assertTrue(clip and os.path.exists(clip))
            probe = subprocess.run(
                ["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames",
                 "-show_entries", "stream=width,height,nb_read_frames", "-of", "csv=p=0", clip],
                capture_output=True, text=True, check=True,
            )
            self.assertEqual(probe.stdout.strip(), "540,960,12")

    def test_missing_ffmpeg_degrades_to_none(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = os.environ["PATH"]
            os.environ["PATH"] = tmp
            try:
                self.assertIsNone(stickman.render_clip("Hello.", os.path.join(tmp, "a.mp4"), 0.2, 10, 540, 960))
            finally:
                os.environ["PATH"] = old


    def test_mouth_openness_tracks_spoken_words_and_closes_on_silence(self):
        words = [(0.2, 0.6, "hello"), (1.0, 1.5, "everyone")]
        # Silent before first word, during pause between words, and after last word
        self.assertEqual(stickman._mouth_openness(0.05, words), 0.0)
        self.assertEqual(stickman._mouth_openness(0.8, words), 0.0)
        self.assertEqual(stickman._mouth_openness(1.8, words), 0.0)
        # Open while speaking words
        self.assertGreater(stickman._mouth_openness(0.35, words), 0.2)
        self.assertGreater(stickman._mouth_openness(1.25, words), 0.2)

    def test_namaste_action_and_multi_actor_with_svg_props_and_stick_models(self):
        from unittest import mock
        from faceless_shorts import sketch_assets

        self.assertIn("namaste", stickman.ACTIONS)
        with tempfile.TemporaryDirectory() as tmp:
            env = {
                "FACELESS_SKETCHES_DIR": os.path.join(tmp, "sketches"),
                "FACELESS_STICK_MODELS_DIR": os.path.join(tmp, "stick-models"),
            }
            with mock.patch.dict(os.environ, env, clear=False):
                # Create reusable Stickman Character Model + custom SVG prop
                ravi = sketch_assets.save_stick_model(
                    "Ravi", character="default", accent_color="#247EB8", accessories=["glasses", "cap"]
                )
                self.assertEqual(ravi.id, "ravi")
                self.assertIsNotNone(sketch_assets.get_stick_model("Ravi"))

                sketch_assets.save_svg_prop(
                    "scooter",
                    '<svg viewBox="0 0 100 100"><circle cx="25" cy="75" r="14" fill="paper" stroke="currentColor" stroke-width="6"/><circle cx="75" cy="75" r="14" fill="paper" stroke="currentColor" stroke-width="6"/><line x1="25" y1="75" x2="75" y2="75" stroke="accent" stroke-width="6"/></svg>',
                )
                self.assertTrue(sketch_assets.has_prop("scooter"))
                self.assertTrue(sketch_assets.has_prop("chai"))  # alias -> cup

                plan = stickman.storyboard_for(
                    "Namaste everyone!",
                    0,
                    {
                        "action": "namaste",
                        "headline": "Chai Time",
                        "objects": ["scooter", "chai"],
                        "actors": [
                            {"name": "Ravi", "action": "namaste", "prop": "cup", "bubble": "HI"},
                            {"name": "Ela", "action": "wave", "character": "lady", "accessories": ["crown"]},
                            {"name": "Kid", "action": "jump", "character": "kid", "accessories": ["headphones"]},
                        ],
                    },
                )
                self.assertEqual(len(plan["actors"]), 3)
                self.assertEqual(plan["objects"], ["scooter", "chai"])
                frame = stickman.draw_frame(1.2, plan, 3.0, speaker_name="Ravi", speech_words=[(0.5, 2.0, "namaste")])
                self.assertEqual(frame.size, (stickman.W * stickman.S, stickman.H * stickman.S))
                # Frame must actually have non-paper ink pixels drawn
                self.assertIsNotNone(frame.getbbox())
                self.assertNotEqual(frame.getextrema(), tuple((c, c) for c in stickman.PAPER))

                self.assertTrue(sketch_assets.delete_stick_model("ravi"))
                self.assertIsNone(sketch_assets.get_stick_model("ravi"))

    def test_storyboard_prompt_omits_hyperrealism_and_camera_for_stickman(self):
        from faceless_shorts.script_generator import _build_storyboard_prompt

        stick_prompt = _build_storyboard_prompt("two friends arguing over chai", "en", for_stickman=True)
        self.assertIn("DO NOT write hyper-realistic", stick_prompt)
        self.assertIn("'actors'", stick_prompt)
        self.assertNotIn("For EVERY scene include a 'blender' object", stick_prompt)

        video_prompt = _build_storyboard_prompt("two friends arguing over chai", "en", for_stickman=False)
        self.assertIn("visual_prompt", video_prompt)
        self.assertIn("camera", video_prompt)

    def test_unified_my_models_stickman_exclusive_and_face_toggle(self):
        from unittest import mock
        from faceless_shorts import my_models
        from faceless_shorts.script_generator import _build_storyboard_prompt

        with tempfile.TemporaryDirectory() as tmp:
            env = {
                "FACELESS_MY_MODELS_DIR": os.path.join(tmp, "my-models"),
                "FACELESS_SKETCHES_DIR": os.path.join(tmp, "sketches"),
            }
            with mock.patch.dict(os.environ, env, clear=False):
                # Stickman-exclusive character and object live in the SAME unified my_models library
                boss = my_models.add_stickman(
                    "Boss", "man", personality="strict manager",
                    stick={"character": "default", "accent_color": "#247EB8", "accessories": ["glasses", "tie"]},
                )
                chai = my_models.add_stickman("Chai Cup", "object", stick={"svg_prop": "cup"})
                self.assertEqual(boss.source, "stickman")
                self.assertTrue(os.path.exists(boss.photo))
                self.assertTrue(os.path.exists(chai.photo))
                self.assertEqual(boss.stick["accessories"], ["glasses", "tie"])
                self.assertFalse(boss.stick["use_face_photo"])

                # Edit stickman representation on an existing unified model
                boss2 = my_models.edit(boss.id, stick={"accessories": ["crown"], "use_face_photo": True})
                self.assertEqual(boss2.stick["accessories"], ["crown"])
                self.assertTrue(boss2.stick["use_face_photo"])

                # Storyboard prompt for stickman automatically includes unified models & accessories
                prompt = _build_storyboard_prompt("office morning", "en", for_stickman=True)
                self.assertIn("Boss", prompt)
                self.assertIn("crown", prompt)
                self.assertIn("Chai Cup", prompt)

                # Script asset analyzer auto-matches existing models/props and flags missing ones with JSON + prompt
                from faceless_shorts import sketch_assets
                analysis = sketch_assets.analyze_script_assets({
                    "cast": {"Boss": "strict manager", "Intern": "nervous young man"},
                    "scenes": [{
                        "speaker": "Intern",
                        "stick": {
                            "actors": [
                                {"name": "Boss", "action": "angry", "accessories": ["glasses"]},
                                {"name": "Intern", "action": "shock", "accessories": ["lanyard"], "prop": "cup"},
                            ],
                            "objects": ["biryani_pot"],
                        },
                    }],
                })
                self.assertIn(boss.id, analysis["autoFeaturing"])
                self.assertEqual([m["name"] for m in analysis["missingModels"]], ["Intern"])
                self.assertIn("suggestedJson", analysis["missingModels"][0])
                self.assertIn("suggestedPrompt", analysis["missingModels"][0])
                self.assertEqual(set(analysis["missingProps"]), {"lanyard", "biryani_pot"})
                self.assertIn("lanyard", analysis["missingPropsPrompt"])
                self.assertIn("biryani_pot", analysis["missingPropsPrompt"])

    def test_all_12_characters_16_backgrounds_and_all_builtin_svgs_render_cleanly(self):
        from PIL import Image, ImageDraw
        from faceless_shorts import sketch_assets

        self.assertGreaterEqual(len(stickman.CHARACTERS), 12)
        self.assertGreaterEqual(len(stickman.BACKGROUNDS), 16)
        self.assertGreaterEqual(len(sketch_assets.BUILTIN_SVGS), 60)

        # Every built-in SVG must parse and draw cleanly
        canvas = Image.new("RGB", (200, 200), stickman.PAPER)
        draw = ImageDraw.Draw(canvas)
        for slug in sketch_assets.BUILTIN_SVGS:
            self.assertTrue(sketch_assets.draw_svg_prop(draw, slug, 100, 100, 120), f"Failed to draw SVG: {slug}")

        # Every character silhouette + background scene must draw cleanly
        for ch in stickman.CHARACTERS:
            plan = stickman.storyboard_for("Hello!", 0, {"action": "wave", "character": ch})
            frame = stickman.draw_frame(1.0, plan, 2.0)
            self.assertEqual(frame.size, (stickman.W * stickman.S, stickman.H * stickman.S))

        for bg in stickman.BACKGROUNDS:
            plan = stickman.storyboard_for("Scene test", 0, {"action": "talk", "background": bg})
            self.assertEqual(plan["background"], bg)
            frame = stickman.draw_frame(1.0, plan, 2.0)
            self.assertEqual(frame.size, (stickman.W * stickman.S, stickman.H * stickman.S))

    def test_custom_svg_backgrounds_and_custom_character_archetypes_catalogue(self):
        from unittest import mock
        from faceless_shorts import sketch_assets

        with tempfile.TemporaryDirectory() as tmp:
            env = {
                "FACELESS_MY_MODELS_DIR": os.path.join(tmp, "my-models"),
                "FACELESS_SKETCHES_DIR": os.path.join(tmp, "sketches"),
                "FACELESS_BACKGROUNDS_DIR": os.path.join(tmp, "backgrounds"),
                "FACELESS_CHARACTERS_DIR": os.path.join(tmp, "characters"),
            }
            with mock.patch.dict(os.environ, env, clear=False):
                # 1. Missing background scene is detected with JSON + agy prompt
                analysis = sketch_assets.analyze_script_assets({
                    "cast": {"Shopkeeper": "friendly 1995 market vendor"},
                    "scenes": [{
                        "speaker": "Shopkeeper",
                        "stick": {"background": "1995_market", "actors": [{"name": "Shopkeeper", "action": "wave"}]},
                    }],
                })
                self.assertEqual(analysis["missingBackgrounds"], ["1995_market"])
                self.assertIn("1995_market", analysis["missingBackgroundsPrompt"])

                # 2. Save custom SVG background + custom Stickman character archetype permanently
                sketch_assets.save_background_svg(
                    "1995_market",
                    '<svg viewBox="0 0 1080 1260"><rect x="100" y="420" width="880" height="840" fill="bg_fill" stroke="bg_line" stroke-width="6"/></svg>',
                )
                sketch_assets.save_custom_character(
                    "shopkeeper",
                    label="Shopkeeper",
                    accent_color="#2C986C",
                    torso_svg='<svg viewBox="0 0 100 100"><rect x="24" y="18" width="52" height="68" rx="6" fill="paper" stroke="currentColor" stroke-width="6"/><line x1="24" y1="50" x2="76" y2="50" stroke="accent" stroke-width="5"/></svg>',
                    head_svg='<svg viewBox="0 0 100 100"><path d="M 16 66 C 16 28 84 28 84 66 Z" fill="accent" stroke="currentColor" stroke-width="6"/></svg>',
                )

                # 3. Stickman renders both custom background and custom archetype cleanly
                plan = stickman.storyboard_for(
                    "Welcome to 1995!",
                    0,
                    {"action": "wave", "background": "1995_market", "actors": [{"name": "Shopkeeper", "character": "shopkeeper", "action": "wave"}]},
                )
                self.assertEqual(plan["background"], "1995_market")
                self.assertEqual(plan["actors"][0]["character"], "shopkeeper")
                frame = stickman.draw_frame(1.0, plan, 2.0)
                self.assertEqual(frame.size, (stickman.W * stickman.S, stickman.H * stickman.S))

                # 4. Analyzer now marks 1995_market as ready (custom)
                analysis2 = sketch_assets.analyze_script_assets({
                    "scenes": [{"stick": {"background": "1995_market"}}],
                })
                self.assertEqual(analysis2["missingBackgrounds"], [])
                self.assertEqual(analysis2["backgrounds"][0]["source"], "custom")

    def test_non_humanoid_creature_rigs_and_custom_quadruped(self):
        from faceless_shorts import sketch_assets

        # Built-in creature rigs (quadruped, winged, prop_actor) resolve and render cleanly
        for creature, rig in (("wolf", "quadruped"), ("fox", "quadruped"), ("crow", "winged"), ("ghost", "prop_actor")):
            arch = sketch_assets.get_custom_character(creature)
            self.assertIsNotNone(arch)
            self.assertEqual(arch["rig"], rig)

        plan = stickman.storyboard_for(
            "Watch out!",
            0,
            {
                "background": "mountains",
                "actors": [
                    {"name": "Wolf", "character": "wolf", "action": "walk", "facing": 1, "prop": "cup"},
                    {"name": "Crow", "character": "crow", "action": "celebrate", "facing": -1, "prop": "key"},
                    {"name": "Ghost", "character": "ghost", "action": "wave", "facing": -1, "prop": "book"},
                ],
            },
        )
        frame = stickman.draw_frame(1.2, plan, 3.0, speaking="main", speaker_name="Wolf")
        self.assertEqual(frame.size, (stickman.W * stickman.S, stickman.H * stickman.S))

        # Saving a dynamically generated custom quadruped (e.g. dragon/lion) persists rig + SVGs
        with tempfile.TemporaryDirectory() as tmp:
            with unittest.mock.patch.object(sketch_assets, "characters_dir", lambda: os.path.join(tmp, "chars")):
                saved = sketch_assets.save_custom_character(
                    "lion",
                    label="Lion",
                    rig="quadruped",
                    accent_color="#D97706",
                    head_svg='<svg viewBox="0 0 100 100"><circle cx="50" cy="50" r="30" fill="accent" stroke="currentColor" stroke-width="5"/></svg>',
                    body_svg='<svg viewBox="0 0 100 100"><rect x="16" y="34" width="68" height="32" rx="14" fill="paper" stroke="currentColor" stroke-width="5"/></svg>',
                    tail_svg='<svg viewBox="0 0 100 100"><line x1="90" y1="50" x2="20" y2="30" stroke="currentColor" stroke-width="6"/></svg>',
                )
                self.assertEqual(saved["rig"], "quadruped")
                loaded = sketch_assets.get_custom_character("lion")
                self.assertIsNotNone(loaded)
                self.assertEqual(loaded["rig"], "quadruped")
                p_lion = stickman.storyboard_for("Roar!", 0, {"actors": [{"name": "Lion", "character": "lion", "action": "talk"}]})
                f_lion = stickman.draw_frame(0.8, p_lion, 2.0, speaking="main", speaker_name="Lion")
                self.assertEqual(f_lion.size, (stickman.W * stickman.S, stickman.H * stickman.S))

        # Reassessing after changing scene speaker/character updates suggestedJson (rig, kind, stick.character)
        with tempfile.TemporaryDirectory() as tmp:
            with unittest.mock.patch.object(sketch_assets, "characters_dir", lambda: os.path.join(tmp, "chars")), \
                 unittest.mock.patch("faceless_shorts.my_models.library_dir", lambda: os.path.join(tmp, "models")):
                a1 = sketch_assets.analyze_script_assets({
                    "scenes": [{"speaker": "Wolf", "text": "Grr!", "stick": {"character": "wolf"}}],
                })
                wolf_spec = next(m for m in a1["missingModels"] if m["name"] == "Wolf")
                self.assertEqual(wolf_spec["suggestedJson"]["rig"], "quadruped")
                self.assertEqual(wolf_spec["suggestedJson"]["stick"]["character"], "wolf")
                self.assertEqual(wolf_spec["suggestedJson"]["kind"], "object")

                a2 = sketch_assets.analyze_script_assets({
                    "scenes": [{"speaker": "Hero", "text": "Hi!", "stick": {"character": "doctor"}}],
                })
                hero_spec = next(m for m in a2["missingModels"] if m["name"] == "Hero")
                self.assertEqual(hero_spec["suggestedJson"]["rig"], "biped")
                self.assertEqual(hero_spec["suggestedJson"]["stick"]["character"], "doctor")

    def test_auto_enriches_scene_actors_objects_and_background_from_prompt(self):
        from unittest import mock
        from faceless_shorts import sketch_assets

        # Story with NO stick metadata at all (like a freshly imported or plain script)
        raw_script = {
            "cast": {"Boy": "young shepherd boy"},
            "scenes": [
                {
                    "speaker": "Boy",
                    "text": "Help! A wolf is coming!",
                    "visual_prompt": "The boy stands in a dense jungle next to a tree as a fierce wolf approaches.",
                },
                {
                    "speaker": "Narrator",
                    "text": "Nobody believed him this time.",
                    "visual_prompt": "The wolf grins near a campfire.",
                },
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            with unittest.mock.patch.object(sketch_assets, "characters_dir", lambda: os.path.join(tmp, "chars")), \
                 unittest.mock.patch.object(sketch_assets, "backgrounds_dir", lambda: os.path.join(tmp, "bgs")), \
                 unittest.mock.patch("faceless_shorts.my_models.library_dir", lambda: os.path.join(tmp, "models")):
                res = sketch_assets.analyze_script_assets(raw_script)
                sticks = res["enrichedSticks"]
                self.assertEqual(len(sticks), 2)
                # Scene 1: detected jungle background, both Boy & Wolf actors, and tree object
                self.assertEqual(sticks[0]["background"], "jungle")
                actor_names_0 = [a["name"] for a in sticks[0]["actors"]]
                self.assertIn("Boy", actor_names_0)
                self.assertIn("Wolf", actor_names_0)
                wolf_actor = next(a for a in sticks[0]["actors"] if a["name"] == "Wolf")
                self.assertEqual(wolf_actor["character"], "wolf")
                self.assertIn("tree", sticks[0].get("objects", []))
                # Scene 2: inherits jungle background and detects Wolf + campfire
                self.assertEqual(sticks[1]["background"], "jungle")
                self.assertIn("Wolf", [a["name"] for a in sticks[1]["actors"]])
                self.assertIn("campfire", sticks[1].get("objects", []))
                # Missing background 'jungle' is flagged for 1-click agy SVG generation
                self.assertIn("jungle", res["missingBackgrounds"])


if __name__ == "__main__":
    unittest.main()
