import unittest
from faceless_shorts.script_generator import (
    VIRAL_TEMPLATES,
    get_template,
    create_or_get_script,
    DynamicScriptBuilder,
    VideoScript
)

class TestScriptGenerator(unittest.TestCase):
    def test_viral_templates_loaded(self):
        self.assertIn("fitness", VIRAL_TEMPLATES)
        self.assertIn("dark_psychology", VIRAL_TEMPLATES)
        self.assertIn("stoicism", VIRAL_TEMPLATES)
        self.assertIn("mind_blowing_facts", VIRAL_TEMPLATES)

    def test_template_structure(self):
        script = get_template("fitness")
        self.assertIsNotNone(script)
        self.assertTrue(len(script.scenes) >= 4)
        self.assertTrue(len(script.hook) > 10)
        self.assertTrue(len(script.tags) > 0)

    def test_dynamic_script_creation(self):
        script = DynamicScriptBuilder.build("boxing psychology")
        self.assertIn("Boxing Psychology", script.title)
        self.assertEqual(len(script.scenes), 5)
        self.assertTrue("boxing psychology" in script.scenes[0].text.lower())

    def test_create_or_get_script(self):
        from unittest import mock
        from faceless_shorts import agy_cli

        script_fitness = create_or_get_script("fitness")
        self.assertEqual(script_fitness.niche, "fitness")

        fake_story = {
            "title": "Quantum Computing in 30 Seconds",
            "hook": "Imagine a coin that is heads and tails at the same time.",
            "visual_style": "Warm bright 3D studio",
            "cast": {"Ela": "friendly young female host"},
            "scenes": [
                {"index": i, "speaker": "Ela", "text": f"Scene {i} line about quantum computing.", "visual_prompt": f"Ela explains step {i}", "blender": {"action": "talk_friendly", "camera": "medium", "mood": "studio"}}
                for i in range(1, 6)
            ],
            "cta": "Follow for more!",
            "tags": ["#quantum", "#shorts"],
        }
        with mock.patch.object(agy_cli, "available", lambda: True), mock.patch.object(agy_cli, "write_json", lambda *a, **kw: fake_story):
            script_custom = create_or_get_script("quantum computing")
        self.assertEqual(len(script_custom.scenes), 5)
        self.assertEqual(script_custom.scenes[0].blender["action"], "talk_friendly")

    def test_multilingual_script_creation(self):
        script_hi = DynamicScriptBuilder.build("कसरत", language="hi")
        self.assertIn("कसरत", script_hi.title)
        self.assertEqual(len(script_hi.scenes), 5)
        self.assertIn("#hindi", script_hi.tags)

        script_es = DynamicScriptBuilder.build("boxeo", language="es")
        self.assertIn("Boxeo", script_es.title)
        self.assertIn("#parati", script_es.tags)

    def test_to_dict_and_from_dict(self):
        original = get_template("stoicism")
        data = original.to_dict()
        reconstructed = VideoScript.from_dict(data)
        self.assertEqual(original.title, reconstructed.title)
        self.assertEqual(len(original.scenes), len(reconstructed.scenes))

if __name__ == "__main__":
    unittest.main()
