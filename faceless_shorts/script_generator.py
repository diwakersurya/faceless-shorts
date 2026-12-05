"""
Viral Script Generator & Dynamic Script Builder for Faceless Shorts.
Generates structured scene-by-scene scripts optimized for high retention on YouTube Shorts, Instagram Reels, and TikTok.
Includes 12+ pre-built viral niche templates and a Dynamic AI Script Generator for ANY custom topic.
"""

import json
import os
import re
from dataclasses import dataclass, asdict, field
from typing import List, Dict, Optional, Sequence

@dataclass
class Scene:
    index: int
    text: str
    visual_prompt: str
    motion: str = "punch_zoom_in"
    duration_estimate: float = 5.0
    # What --video-engine stickman draws for this scene (see stickman.py); None picks it from the text.
    stick: Optional[Dict] = None
    # Pro Stickman Explainer block for Remotion + RoughJS (template, theme, hostPose, icon, stat/chart/comparison/flow/checklist).
    explainer: Optional[Dict] = None
    # What --video-engine blender renders for this scene (action, camera, mood, set_name).
    blender: Optional[Dict] = None
    # Your models in this scene, by id or name (my_models.py). None: the ones the short features; []: none.
    featuring: Optional[List[str]] = None
    # Optional per-scene overrides for exact director control.
    seed: Optional[int] = None
    video_engine: Optional[str] = None
    media_path: Optional[str] = None
    headline: Optional[str] = None
    # Dialogue mode: which character speaks this scene ("main" or "other") and optional explicit voice override.
    speaker: Optional[str] = None
    voice: Optional[str] = None

@dataclass
class VideoScript:
    title: str
    niche: str
    target_duration: int
    hook: str
    scenes: List[Scene]
    cta: str
    tags: List[str]
    # Shared visual continuity guide (setting, palette, character looks) applied across all scenes.
    visual_style: str = ""
    # Speaking characters in the reel (e.g. {"Narrator": "calm"} or {"Kid": "playful", "Mom": "warm"}).
    cast: Dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> Dict:
        return {
            "title": self.title,
            "niche": self.niche,
            "target_duration": self.target_duration,
            "hook": self.hook,
            "scenes": [asdict(s) for s in self.scenes],
            "cta": self.cta,
            "tags": self.tags,
            "visual_style": self.visual_style,
            "cast": self.cast,
            "full_text": " ".join(s.text for s in self.scenes)
        }

    @classmethod
    def from_dict(cls, data: Dict) -> 'VideoScript':
        allowed = {f.name for f in Scene.__dataclass_fields__.values()}
        scenes = []
        for idx, raw in enumerate(data.get("scenes", []), start=1):
            clean = {k: v for k, v in raw.items() if k in allowed}
            clean.setdefault("index", idx)
            clean.setdefault("text", "")
            clean.setdefault("visual_prompt", "")
            scenes.append(Scene(**clean))
        raw_cast = data.get("cast")
        cast = {str(k): str(v) for k, v in raw_cast.items()} if isinstance(raw_cast, dict) else {}
        return cls(
            title=data.get("title", "Untitled Short"),
            niche=data.get("niche", "general"),
            target_duration=data.get("target_duration", 45),
            hook=data.get("hook", ""),
            scenes=scenes,
            cta=data.get("cta", ""),
            tags=data.get("tags", []),
            visual_style=str(data.get("visual_style") or ""),
            cast=cast,
        )

# Pre-built High-Retention Viral Presets (Ready out-of-the-box)
VIRAL_TEMPLATES = {
    "fitness": VideoScript(
        title="Stop Lifting Weights Like An Amateur",
        niche="fitness",
        target_duration=45,
        hook="Stop lifting weights like an amateur if you want real muscle growth.",
        scenes=[
            Scene(
                index=1,
                text="Stop lifting weights like an amateur if you want real muscle growth.",
                visual_prompt="intense muscular athlete chalking hands before a heavy deadlift, dark gritty gym, cinematic volumetric rim lighting",
                motion="punch_zoom_in"
            ),
            Scene(
                index=2,
                text="Most people fail because they change their workout routine every single week chasing soreness.",
                visual_prompt="stacks of rusted heavy iron dumbbell plates in dimly lit underground weight room, dramatic shadows",
                motion="dramatic_zoom_out"
            ),
            Scene(
                index=3,
                text="Your muscles do not care about variety. They respond strictly to mechanical tension and progressive overload.",
                visual_prompt="anatomical muscular human physique glowing with red electric power and energy, hyperrealistic medical 3d render",
                motion="pan_left"
            ),
            Scene(
                index=4,
                text="Pick three compound movements, master perfect form, and force your body to lift heavier every single month.",
                visual_prompt="loaded heavy Olympic barbell bending under extreme weight on squat rack, spotlight reflection",
                motion="punch_zoom_in"
            ),
            Scene(
                index=5,
                text="Discipline will build ten times more muscle than temporary motivation ever could. What is your current bench press?",
                visual_prompt="lone disciplined warrior standing in pouring rain, calm focused facial expression, cinematic epic shot",
                motion="pan_right"
            )
        ],
        cta="What is your current bench press? Comment below.",
        tags=["#fitness", "#gymmotivation", "#workouttips", "#bodybuilding", "#discipline", "#shorts"]
    ),

    "dark_psychology": VideoScript(
        title="3 Dark Psychology Tricks People Use On You",
        niche="dark_psychology",
        target_duration=45,
        hook="If someone stares at your forehead while you speak, they are doing this on purpose.",
        scenes=[
            Scene(
                index=1,
                text="If someone stares at your forehead while you speak, they are doing this on purpose.",
                visual_prompt="cinematic close up of mysterious shadowy eyes in dark room, intense gaze, dramatic rim lighting",
                motion="punch_zoom_in"
            ),
            Scene(
                index=2,
                text="It makes you feel deeply insecure and completely shatters your train of thought.",
                visual_prompt="silhouette of a stressed person holding their head in hands, dark moody neon lighting, psychological thriller atmosphere",
                motion="pan_left"
            ),
            Scene(
                index=3,
                text="Second is the silent pause. When they want you to over-explain a lie, they simply stay quiet and keep looking at you.",
                visual_prompt="two shadowy figures across an interrogation table, dramatic smoky lighting, cinema noir style",
                motion="dramatic_zoom_out"
            ),
            Scene(
                index=4,
                text="Humans naturally hate silence, so they rush to fill the gap with confessions.",
                visual_prompt="hourglass with glowing dark sand running out, ominous clockwork background, macro photorealistic shot",
                motion="punch_zoom_in"
            ),
            Scene(
                index=5,
                text="And the most dangerous one? Artificial scarcity of affection. They pull away to make you obsess.",
                visual_prompt="a golden glowing marionette puppet with severed strings in dark void, mystical hyperrealistic lighting",
                motion="pan_right"
            ),
            Scene(
                index=6,
                text="Remember, aware minds are impossible to control. Drop a follow if you refuse to be manipulated.",
                visual_prompt="ancient glowing marble statue of stoic philosopher, dark stormy lightning background, cinematic epic lighting",
                motion="punch_zoom_in"
            )
        ],
        cta="Drop a follow if you refuse to be manipulated.",
        tags=["#darkpsychology", "#mindtricks", "#psychologyfacts", "#manipulation", "#shorts"]
    ),

    "stoicism": VideoScript(
        title="Marcus Aurelius' Rule To Never Get Angry",
        niche="stoicism",
        target_duration=40,
        hook="Whenever you are offended by someone's lack of respect, ask yourself this one question.",
        scenes=[
            Scene(
                index=1,
                text="Whenever you are offended by someone's lack of respect, ask yourself this one question.",
                visual_prompt="majestic roman emperor marcus aurelius marble bust, cinematic moody lighting, ancient pillars and storm clouds",
                motion="punch_zoom_in",
                stick={"action": "think", "other": "angry", "bubble": "?", "other_bubble": "!!", "headline": "Ask one question"}
            ),
            Scene(
                index=2,
                text="Is it possible for shameless people not to exist in this world? Absolutely not.",
                visual_prompt="ancient roman colosseum during turbulent thunderstorm, dramatic cinematic lighting",
                motion="dramatic_zoom_out",
                stick={"action": "shrug", "bubble": "NO", "headline": "They always exist"}
            ),
            Scene(
                index=3,
                text="So why do you expect the impossible? You have encountered one of those inevitable fools.",
                visual_prompt="lone stoic warrior standing on a mountain cliff, violent wind, calm face, dramatic sunset lighting",
                motion="pan_left",
                stick={"action": "point", "other": "shrug", "headline": "Expect it"}
            ),
            Scene(
                index=4,
                text="You cannot control the storm outside, but you have absolute power over your inner stillness.",
                visual_prompt="calm glowing bonsai tree inside a raging glass sphere amidst tempest, surreal hyperrealistic lighting",
                motion="pan_right",
                stick={"action": "meditate", "other": "angry", "other_bubble": "!!", "headline": "Inner stillness"}
            ),
            Scene(
                index=5,
                text="Do not hand over the steering wheel of your emotions to people who cannot even control themselves.",
                visual_prompt="bronze ancient compass resting on old leather map, golden warm cinematic glow, macro shot",
                motion="punch_zoom_in",
                stick={"action": "point", "other": "slump", "bubble": "!", "headline": "Keep your wheel"}
            )
        ],
        cta="Subscribe to master your mind.",
        tags=["#stoicism", "#marcusaurelius", "#philosophy", "#mindset", "#discipline", "#shorts"]
    ),

    "mind_blowing_facts": VideoScript(
        title="3 Terrifying Space Facts That Keep Scientists Awake",
        niche="mind_blowing_facts",
        target_duration=45,
        hook="There are rogue planets hurtling through pitch-black space right now with no star.",
        scenes=[
            Scene(
                index=1,
                text="There are rogue planets hurtling through pitch-black space right now with no star.",
                visual_prompt="lone frozen dark rogue planet wandering through deep interstellar abyss, faint distant starlight",
                motion="punch_zoom_in"
            ),
            Scene(
                index=2,
                text="Billions of these celestial phantoms drift freely, completely undetected until they enter a solar system.",
                visual_prompt="vast majestic galaxy spiral with ominous dark nebulae, cosmic dust clouds, deep space photography",
                motion="pan_left"
            ),
            Scene(
                index=3,
                text="Even stranger, the Boötes Void is a 330 million light-year expanse of almost complete emptiness.",
                visual_prompt="a colossal terrifying cosmic void surrounded by glittering web of galaxies, James Webb style space telescope image",
                motion="dramatic_zoom_out"
            ),
            Scene(
                index=4,
                text="Scientists still cannot explain why such a massive region of the universe has virtually no galaxies.",
                visual_prompt="futuristic astronaut looking out of spacecraft window into deep dark cosmos, visor reflection of stars",
                motion="pan_right"
            ),
            Scene(
                index=5,
                text="If humanity disappeared tomorrow, the universe would not even blink. Which cosmic secret scares you the most?",
                visual_prompt="earth floating in silent infinite darkness, tiny blue dot, cinematic epic NASA style photorealistic shot",
                motion="punch_zoom_in"
            )
        ],
        cta="Which cosmic secret scares you the most?",
        tags=["#spacefacts", "#universe", "#cosmicmystery", "#astronomy", "#didyouknow", "#shorts"]
    ),

    "motivation": VideoScript(
        title="Monk Mode Will Change Your Life In 90 Days",
        niche="motivation",
        target_duration=42,
        hook="If you want to become unrecognizable in six months, you must disappear for ninety days.",
        scenes=[
            Scene(
                index=1,
                text="If you want to become unrecognizable in six months, you must disappear for ninety days.",
                visual_prompt="solitary silhouette of a man meditating on foggy mountain peak at dawn, golden sunrise rim light",
                motion="punch_zoom_in"
            ),
            Scene(
                index=2,
                text="Cut out cheap dopamine, toxic friendships, and endless mindless scrolling.",
                visual_prompt="shattered glowing smartphone screen lying on dark cold stone pavement, sparks and smoke",
                motion="dramatic_zoom_out"
            ),
            Scene(
                index=3,
                text="When you isolate yourself to master one high-income skill and train your body daily, magic happens.",
                visual_prompt="intense scholar writing notes in ancient candlelit library surrounded by towering bookshelves",
                motion="pan_left"
            ),
            Scene(
                index=4,
                text="People will wonder where you went, but you will re-emerge with unshakeable confidence and focus.",
                visual_prompt="sharp dressed confident man walking out of shadowy dark corridor into bright modern daylight",
                motion="pan_right"
            ),
            Scene(
                index=5,
                text="Are you willing to sacrifice short-term comfort for lifelong freedom? Comment YES if you are locked in.",
                visual_prompt="majestic lion looking straight into camera with fierce golden eyes, hyperrealistic cinematic portrait",
                motion="punch_zoom_in"
            )
        ],
        cta="Comment YES if you are locked in.",
        tags=["#motivation", "#monkmode", "#selfimprovement", "#discipline", "#success", "#shorts"]
    ),

    "finance_hustle": VideoScript(
        title="The Brutal Rule Wealthy People Never Break",
        niche="finance_hustle",
        target_duration=40,
        hook="Poor people trade their time for money. The wealthy buy other people's time.",
        scenes=[
            Scene(
                index=1,
                text="Poor people trade their time for money. The wealthy buy other people's time.",
                visual_prompt="luxury modern penthouse office overlooking skyline at night, glowing glass desk, sleek dark billionaire aesthetic",
                motion="punch_zoom_in"
            ),
            Scene(
                index=2,
                text="If you are the only engine generating your income, you are one illness away from absolute zero.",
                visual_prompt="golden mechanical clock gears spinning amidst dark smoke, dramatic luxury lighting, macro shot",
                motion="dramatic_zoom_out"
            ),
            Scene(
                index=3,
                text="Every single dollar you save should not sit in a bank. It must act as an employee deployed to capture more dollars.",
                visual_prompt="stacks of crisp currency neatly arranged next to glowing stock charts on dark screen, cinematic lighting",
                motion="pan_left"
            ),
            Scene(
                index=4,
                text="Build assets that print cash while you sleep, or you will work until the day you die.",
                visual_prompt="golden bullion bars gleaming under focused spotlight in high-security bank vault, hyperrealistic wallpaper",
                motion="pan_right"
            ),
            Scene(
                index=5,
                text="Drop a follow if you choose financial freedom over comfort.",
                visual_prompt="sleek black sports car driving into dark neon futuristic city sunset, cinematic reflections",
                motion="punch_zoom_in"
            )
        ],
        cta="Drop a follow if you choose financial freedom over comfort.",
        tags=["#wealthmindset", "#financialfreedom", "#moneyrules", "#investing", "#discipline", "#shorts"]
    ),

    "ai_tech": VideoScript(
        title="Humanoid Robots Are About To Replace Everyone",
        niche="ai_tech",
        target_duration=45,
        hook="In less than five years, humanoid robots will walk among us in public.",
        scenes=[
            Scene(
                index=1,
                text="In less than five years, humanoid robots will walk among us in public.",
                visual_prompt="futuristic sleek white humanoid robot standing among humans in bustling modern city street, photorealistic",
                motion="punch_zoom_in"
            ),
            Scene(
                index=2,
                text="Major tech titans are already deploying bipedal androids in factories that never tire or complain.",
                visual_prompt="automated gigafactory assembly line with robotic arms and humanoid workers under neon lights",
                motion="pan_left"
            ),
            Scene(
                index=3,
                text="Equipped with advanced multimodal neural networks, they learn physical tasks simply by watching human video.",
                visual_prompt="close up of glowing robotic android face with synthetic blue eyes and intricate micro-circuitry",
                motion="dramatic_zoom_out"
            ),
            Scene(
                index=4,
                text="The jobs of repetitive labor will vanish overnight. The only safe humans are those who know how to command the machines.",
                visual_prompt="human programmer interacting with holographic 3d AI neural code in dark cybersecurity center",
                motion="pan_right"
            ),
            Scene(
                index=5,
                text="Are you preparing for the AGI era or will you be caught off guard? Drop your thoughts below.",
                visual_prompt="cyberpunk silhouette of human and robot shaking hands against glowing skyline, dramatic concept art",
                motion="punch_zoom_in"
            )
        ],
        cta="Are you preparing for the AGI era or will you be caught off guard?",
        tags=["#aitech", "#robotics", "#futuretech", "#artificialintelligence", "#technews", "#shorts"]
    ),

    "horror_mystery": VideoScript(
        title="The Creepiest Incident In Naval History",
        niche="horror_mystery",
        target_duration=45,
        hook="In 1947, ships across the Straits of Malacca picked up a chilling Morse code SOS.",
        scenes=[
            Scene(
                index=1,
                text="In 1947, ships across the Straits of Malacca picked up a chilling Morse code SOS.",
                visual_prompt="vintage 1940s naval radio operator listening in dimly lit radio room, static green glow, cinematic dark horror aesthetic",
                motion="punch_zoom_in"
            ),
            Scene(
                index=2,
                text="The message simply read: All officers including captain are dead. I die.",
                visual_prompt="vintage typewriter printing eerie morse code on aged parchment, macro shallow depth of field, dramatic dark shadows",
                motion="pan_left"
            ),
            Scene(
                index=3,
                text="When rescue teams boarded the SS Ourang Medan, they found the entire crew deceased, eyes wide open, staring at the sky.",
                visual_prompt="ghost ship floating in silent eerie foggy ocean under moonlight, cold blue mist, chilling cinematic thriller composition",
                motion="dramatic_zoom_out"
            ),
            Scene(
                index=4,
                text="There was not a single scratch or sign of violence on any body.",
                visual_prompt="creepy abandoned ship bridge with wheel spinning slowly in wind, flickering emergency lights",
                motion="pan_right"
            ),
            Scene(
                index=5,
                text="Before investigators could search the lower deck, an unexplained fire forced them off, and the vessel sank forever.",
                visual_prompt="burning silhouette of an old cargo ship sinking into stormy dark waves, fiery orange sparks, epic atmospheric lighting",
                motion="punch_zoom_in"
            )
        ],
        cta="What do you think killed the crew?",
        tags=["#unsolvedmystery", "#ghostship", "#truehorror", "#creepyfacts", "#shorts"]
    )
}

LLM_SYSTEM_PROMPT = """You are an elite short-form video scriptwriter who crafts viral YouTube Shorts, Instagram Reels, and TikTok scripts with over 70% average percentage viewed (APV).

RULES:
1. Pacing: Total spoken words must be between 90 and 140 words (~40-55 seconds).
2. The Hook (0-3s): Must trigger intense curiosity, fear of missing out, or a pattern interrupt. Never start with "Hello" or "Today we will discuss".
3. Scene Breakdown: Split the script into 4-7 punchy scenes.
4. Visual Prompts: For each scene, create a hyper-descriptive prompt for AI image generation (vertical 9:16, photorealistic, dramatic lighting, 8k).
5. Seamless Ending: End with an open-ended engagement question or a seamless loop phrase.

Output ONLY valid JSON formatted as follows:
{
  "title": "Viral Click-Worthy Title",
  "niche": "niche_name",
  "target_duration": 45,
  "hook": "Opening hook sentence",
  "scenes": [
    {
      "index": 1,
      "text": "First punchy spoken sentence.",
      "visual_prompt": "Cinematic visual prompt for image generator, photorealistic 8k vertical wallpaper",
      "motion": "punch_zoom_in"
    }
  ],
  "cta": "Final call to action or question",
  "tags": ["#shorts", "#viral", "#niche"]
}
"""

class DynamicScriptBuilder:
    """
    Offline fallback builder when no LLM is reachable.
    - If the user provides a brief multi-line / multi-sentence story (2+ beats), splits their
      actual story directly into scenes without injecting generic clickbait lines.
    - If the user provides a short topic phrase, builds 5 clean, direct scenes around it.
    """
    @staticmethod
    def build(topic: str, niche: Optional[str] = None, language: str = "en") -> VideoScript:
        from faceless_shorts.config import SCENE_MOTIONS

        clean_topic = topic.strip()
        lang = (language or "en").lower()

        # Check if the input is already a multi-line / multi-sentence story brief.
        raw_lines = [ln.strip(" -•\t") for ln in clean_topic.splitlines() if ln.strip(" -•\t")]
        if len(raw_lines) >= 2:
            beats = raw_lines
        else:
            sentences = [s.strip() for s in re.split(r"(?<=[.!?।])\s+", clean_topic) if s.strip()]
            beats = sentences if len(sentences) >= 2 else []

        if beats:
            first_words = " ".join(beats[0].split()[:7]).rstrip(".,!?;:।")
            title = first_words or "Custom Story"
            niche_key = (niche or re.sub(r"[^\w\s]", "", title).replace(" ", "_")).lower()[:60].strip("_") or "custom"
            scenes = [
                Scene(
                    index=i + 1,
                    text=beat,
                    visual_prompt=f"cinematic vertical scene depicting: {beat}, expressive composition, volumetric lighting, 8k",
                    motion=SCENE_MOTIONS[i % len(SCENE_MOTIONS)],
                )
                for i, beat in enumerate(beats[:12])
            ]
            lang_tag = {"hi": "#hindi", "es": "#parati", "fr": "#pourtoi"}.get(lang)
            tags = [f"#{niche_key}", "#shorts", *([lang_tag] if lang_tag else [])]
            return VideoScript(
                title=title,
                niche=niche_key,
                target_duration=max(15, len(scenes) * 6),
                hook=scenes[0].text,
                scenes=scenes,
                cta="",
                tags=tags,
            )

        niche_key = (niche or re.sub(r"[^\w\s]", "", clean_topic).replace(" ", "_")).lower()[:60].strip("_") or "custom"

        if lang == "hi":
            title = f"{clean_topic}"
            texts = [
                f"आइए {clean_topic} को करीब से समझते हैं।",
                f"{clean_topic} की शुरुआत हमेशा एक छोटे लेकिन सही कदम से होती है।",
                f"जब आप {clean_topic} की बारीकियों पर ध्यान देते हैं, तो फर्क साफ दिखने लगता है।",
                f"लगातार अभ्यास ही {clean_topic} को आसान और असरदार बनाता है।",
                f"आप {clean_topic} के बारे में क्या सोचते हैं? कमेंट में बताएं।",
            ]
            cta = "कमेंट में अपनी राय बताएं।"
            tags = [f"#{niche_key}", "#shorts", "#hindi"]
        elif lang == "es":
            title = clean_topic.title()
            texts = [
                f"Veamos {clean_topic} de una forma más clara.",
                f"Todo en {clean_topic} empieza con un paso pequeño pero constante.",
                f"Cuando prestas atención a los detalles de {clean_topic}, todo cambia.",
                f"Con práctica diaria, {clean_topic} se vuelve natural.",
                f"¿Qué opinas sobre {clean_topic}? Cuéntalo en los comentarios.",
            ]
            cta = "Cuéntalo en los comentarios."
            tags = [f"#{niche_key}", "#shorts", "#parati"]
        elif lang == "fr":
            title = clean_topic.title()
            texts = [
                f"Regardons {clean_topic} de plus près.",
                f"Tout commence dans {clean_topic} par un premier pas simple.",
                f"En observant les détails de {clean_topic}, tout devient plus clair.",
                f"Avec de la régularité, {clean_topic} porte vite ses fruits.",
                f"Qu'en pensez-vous sur {clean_topic} ? Dites-le en commentaire.",
            ]
            cta = "Dites-le en commentaire."
            tags = [f"#{niche_key}", "#shorts", "#pourtoi"]
        else:
            title = clean_topic.title()
            texts = [
                f"Let's take a closer look at {clean_topic}.",
                f"Everything about {clean_topic} starts with one clear moment.",
                f"Once you see how {clean_topic} really works, the whole picture shifts.",
                f"Small, steady steps turn {clean_topic} into something memorable.",
                f"What's your take on {clean_topic}?",
            ]
            cta = f"What's your take on {clean_topic}?"
            tags = [f"#{niche_key}", "#shorts"]

        prompts = [
            f"cinematic opening shot about {clean_topic}, vivid atmosphere, natural lighting, 8k vertical",
            f"close-up storytelling moment showing {clean_topic} in action, expressive depth of field, 8k vertical",
            f"clear visual reveal illustrating the heart of {clean_topic}, crisp composition, 8k vertical",
            f"dynamic progression scene of {clean_topic} unfolding, warm cinematic light, 8k vertical",
            f"memorable closing frame for {clean_topic}, clean composition, golden hour light, 8k vertical",
        ]
        scenes = [
            Scene(i + 1, texts[i], prompts[i], SCENE_MOTIONS[i % len(SCENE_MOTIONS)])
            for i in range(len(texts))
        ]

        return VideoScript(
            title=title,
            niche=niche_key,
            target_duration=35,
            hook=texts[0],
            scenes=scenes,
            cta=cta,
            tags=tags,
        )

def get_template(niche: str, language: str = "en") -> Optional[VideoScript]:
    """Retrieve a pre-built viral script template by niche, or check presets folder.
    Checks language-suffixed presets first (e.g. presets/blackhole_en.json), then
    the plain preset file (e.g. presets/stoicism.json)."""
    lang = (language or "en").lower()
    if niche in VIRAL_TEMPLATES and lang == "en":
        return VIRAL_TEMPLATES[niche]

    # Language-suffixed preset first (blackhole_en.json / blackhole_hi.json);
    # the plain preset only applies to English so non-English voices never get
    # handed an English script. Also try the underscore-stripped key so that
    # `--topic "Black Hole"` (key: black_hole) resolves presets/blackhole_en.json.
    variants = [niche]
    stripped = niche.replace("_", "")
    if stripped != niche:
        variants.append(stripped)

    candidates = []
    for variant in variants:
        candidates.append(os.path.join("presets", f"{variant}_{lang}.json"))
    if lang == "en":
        for variant in variants:
            candidates.append(os.path.join("presets", f"{variant}.json"))

    for candidate in candidates:
        if os.path.exists(candidate):
            with open(candidate, "r", encoding="utf-8") as f:
                data = json.load(f)
            return VideoScript.from_dict(data)

    return None

# --------------------------------------------------------------------------- #
# Curated topic knowledge packs: factual, high-retention scene scripts for
# popular custom topics. Matched by keyword against --topic / --niche.
# --------------------------------------------------------------------------- #
TOPIC_KNOWLEDGE = {
    "human_brain": {
        "match": ["human brain", "brain", "neuroscience", "memory", "mind"],
        "title": "Your Brain Is Lying To You Every Single Day",
        "hook": "Your brain deletes ninety-nine percent of what you see and shows you a comfortable fiction.",
        "scenes": [
            {
                "text": "Your brain deletes ninety-nine percent of what you see and shows you a comfortable fiction.",
                "visual_prompt": "glowing translucent human brain floating in dark laboratory, synapses firing electric blue and gold, cinematic macro lighting, 8k vertical",
                "motion": "punch_zoom_in"
            },
            {
                "text": "It fills gaps with prediction, so you are literally seeing the past roughly half a second before it arrives.",
                "visual_prompt": "human eye extreme close up reflecting a cascade of glowing data streams, deep cinematic reflections, 8k vertical",
                "motion": "dramatic_zoom_out"
            },
            {
                "text": "Every time you remember something, your brain rewrites it. Memory is editing, not playback.",
                "visual_prompt": "old cassette tape unwinding into glowing neural fibers being rewritten, surreal dark studio lighting, 8k vertical",
                "motion": "pan_left"
            },
            {
                "text": "That is why eyewitnesses disagree and why your happiest days feel different each time you recall them.",
                "visual_prompt": "three silhouetted witnesses seeing three different glowing versions of the same event, dramatic noir lighting, 8k vertical",
                "motion": "whip_zoom"
            },
            {
                "text": "But the same glitch is a feature: focus on one skill for sixty days and your brain physically rewires around it.",
                "visual_prompt": "neural pathways restructuring into a bright golden highway of myelin, hyperreal microscopic render, 8k vertical",
                "motion": "pan_right"
            },
            {
                "text": "Your software can be updated. What will you choose to install?",
                "visual_prompt": "silhouette of a person with glowing upgrade interface hologram emerging from their mind, dark cinematic, 8k vertical",
                "motion": "pulse_heartbeat"
            }
        ],
        "cta": "What will you choose to install? Comment below.",
        "tags": ["#neuroscience", "#brainfacts", "#psychology", "#memory", "#mindset", "#shorts"]
    },
    "sleep": {
        "match": ["sleep", "insomnia", "rest", "circadian"],
        "title": "What Happens If You Stop Sleeping For 7 Days",
        "hook": "After just three sleepless nights, your brain starts seeing things that are not there.",
        "scenes": [
            {
                "text": "After just three sleepless nights, your brain starts seeing things that are not there.",
                "visual_prompt": "exhausted person staring at glowing clock at 3am in pitch dark room, cold blue light, cinematic horror lighting, 8k vertical",
                "motion": "punch_zoom_in"
            },
            {
                "text": "During sleep your brain flushes toxic waste through a cleansing system that only opens at night.",
                "visual_prompt": "glowing cerebrospinal fluid waves washing through translucent brain channels, scientific macro render, 8k vertical",
                "motion": "dramatic_zoom_out"
            },
            {
                "text": "Skip that wash and proteins pile up exactly where Alzheimer's disease begins.",
                "visual_prompt": "dark plaque proteins accumulating between glowing neurons, ominous medical visualization, 8k vertical",
                "motion": "pan_left"
            },
            {
                "text": "One all-nighter cuts your daytime focus by forty percent, worse than being legally drunk.",
                "visual_prompt": "blurry office worker with double vision ghosting, motion blur portraits, cold clinical light, 8k vertical",
                "motion": "whip_zoom"
            },
            {
                "text": "Protect the eight hours. It is the only upgrade your body cannot buy or skip.",
                "visual_prompt": "peaceful silhouette sleeping under a glowing protective dome of stars, serene cinematic night, 8k vertical",
                "motion": "orbit_sway"
            }
        ],
        "cta": "Are you getting eight hours? Be honest below.",
        "tags": ["#sleep", "#healthfacts", "#brainhealth", "#insomnia", "#science", "#shorts"]
    },
    "deep_ocean": {
        "match": ["ocean", "sea", "deep sea", "mariana", "underwater"],
        "title": "The Deep Ocean Hides Something Terrifying",
        "hook": "Ninety-five percent of our ocean has never been seen by human eyes.",
        "scenes": [
            {
                "text": "Ninety-five percent of our ocean has never been seen by human eyes.",
                "visual_prompt": "deep dark ocean abyss with a lone submarine light beam vanishing into blackness, cinematic scale, 8k vertical",
                "motion": "punch_zoom_in"
            },
            {
                "text": "Below one thousand meters there is zero sunlight, crushing pressure, and temperatures near freezing.",
                "visual_prompt": "deep sea trench walls under immense pressure, single bioluminescent glow, photorealistic, 8k vertical",
                "motion": "dramatic_zoom_out"
            },
            {
                "text": "Yet creatures here generate their own light, hunt with living lasers, and survive being frozen solid.",
                "visual_prompt": "bioluminescent anglerfish glowing electric blue in absolute darkness, macro deep sea photography, 8k vertical",
                "motion": "pan_left"
            },
            {
                "text": "We have mapped Mars in more detail than our own seafloor.",
                "visual_prompt": "split composition: red Mars surface above, dark unexplored ocean trench below, epic concept art, 8k vertical",
                "motion": "whip_zoom"
            },
            {
                "text": "The next giant discovery will not come from the stars. It will come from the deep.",
                "visual_prompt": "massive unknown glowing silhouette beneath deep ocean surface, awe and dread, cinematic, 8k vertical",
                "motion": "rise_up"
            }
        ],
        "cta": "Would you dive into the unknown? Comment below.",
        "tags": ["#deepocean", "#oceanfacts", "#scifi", "#nature", "#didyouknow", "#shorts"]
    },
    "mars": {
        "match": ["mars", "red planet", "space colonization"],
        "title": "Why Mars Will Kill The First Colonists",
        "hook": "The first people to live on Mars will die in ways nobody on Earth is ready for.",
        "scenes": [
            {
                "text": "The first people to live on Mars will die in ways nobody on Earth is ready for.",
                "visual_prompt": "lone astronaut standing before a giant rust-red Martian dust storm approaching a habitat dome, cinematic epic, 8k vertical",
                "motion": "punch_zoom_in"
            },
            {
                "text": "Martian dust is like ground glass. It poisons your lungs, jams your suits, and it gets everywhere.",
                "visual_prompt": "extreme macro of jagged red Martian dust particles under microscope light, scientific render, 8k vertical",
                "motion": "dramatic_zoom_out"
            },
            {
                "text": "There is no magnetic field, so solar radiation silently shreds your DNA every single day.",
                "visual_prompt": "glowing radiation waves striking a small red planet surface, dangerous violet glow, 8k vertical",
                "motion": "pan_left"
            },
            {
                "text": "And the soil is laced with toxic perchlorates that would poison any crop you try to grow.",
                "visual_prompt": "astronaut hands in toxic red Martian soil with wilting green sprout, shallow depth of field, 8k vertical",
                "motion": "pan_right"
            },
            {
                "text": "Mars does not want us. And that is exactly why some people will go anyway.",
                "visual_prompt": "rocket lifting off from red Martian surface toward a distant blue Earth in the sky, epic cinematic, 8k vertical",
                "motion": "shockwave_out"
            }
        ],
        "cta": "Would you risk it? Comment below.",
        "tags": ["#mars", "#space", "#astronomy", "#spacex", "#science", "#shorts"]
    }
}

def _knowledge_lookup(topic: str) -> Optional[VideoScript]:
    """Find a curated knowledge pack matching this topic, if any."""
    clean = topic.strip().lower()
    for pack in TOPIC_KNOWLEDGE.values():
        if any(keyword in clean for keyword in pack["match"]):
            scenes = [
                Scene(index=i + 1, text=s["text"], visual_prompt=s["visual_prompt"], motion=s["motion"])
                for i, s in enumerate(pack["scenes"])
            ]
            return VideoScript(
                title=pack["title"],
                niche=re.sub(r"[^\w\s]", "", topic).replace(" ", "_").lower(),
                target_duration=45,
                hook=pack["hook"],
                scenes=scenes,
                cta=pack["cta"],
                tags=pack["tags"],
            )
    return None

def _llm_lookup(
    topic: str,
    language: str,
    scene_count: Optional[int] = None,
    tone: str = "",
    for_stickman: bool = False,
    model: Optional[str] = None,
    models: Sequence = (),
) -> Optional[VideoScript]:
    """Ask a free local LLM (Ollama / OpenAI-compatible) for a fresh script.
    Returns None instantly when no LLM is reachable."""
    try:
        from faceless_shorts.integrations import LLMScriptWriter
        writer = LLMScriptWriter()
        if not writer.available():
            return None
        extra_prompt = LLM_SYSTEM_PROMPT + _direction_instructions(scene_count, tone, for_stickman, models=models)
        data = writer.write_script(
            topic=topic,
            language=language,
            system_prompt=extra_prompt,
            model=model or None,
        )
        return _script_from_data(data, topic)
    except Exception:
        return None


def _direction_instructions(
    scene_count: Optional[int],
    tone: str,
    for_stickman: bool,
    dialogue_mode: bool = False,
    models: Sequence = (),
) -> str:
    notes = []
    if scene_count:
        notes.append(f"Write exactly {max(2, min(12, int(scene_count)))} scenes.")
    if tone and tone.strip():
        notes.append(f"Tone and creative direction: {tone.strip()}.")
    if models:
        from faceless_shorts import my_models
        brief = my_models.script_brief(models, for_stickman=for_stickman)
        notes.append(
            "RECURRING CHARACTER / OBJECT MODELS (keep them 100% consistent across every scene and multipart episodes):\n"
            f"{brief}\n"
            "  Use their exact names in 'cast', 'speaker' (when speaking), and every scene where they appear. "
            "Optionally set each scene's 'featuring' array to the model id(s) visible in that specific shot (or omit to feature all of them)."
        )
    if dialogue_mode:
        notes.append(
            "CHARACTER DIALOGUE MODE (Characters speak directly; Narrator is OPTIONAL): Write engaging spoken dialogue "
            "said aloud by on-screen characters (set 'speaker' to the character's name like 'Kabir', 'Chacha', 'Boss', 'Mom'). "
            "You MAY optionally include 'Narrator' for a brief 1-line setup, time-skip, or closing punchline if it helps the story, "
            "or omit 'Narrator' completely for pure character dialogue. List every speaking role in 'cast'."
        )
    else:
        notes.append(
            "NARRATOR MODE: Write the spoken lines as a cohesive narrator telling the story (set 'speaker' to 'Narrator')."
        )
    if for_stickman:
        from faceless_shorts import my_models, sketch_assets, stickman
        actions = ", ".join(stickman.ACTIONS.keys())
        custom_chars = [c["id"] for c in sketch_assets.list_custom_characters()]
        chars = ", ".join(list(stickman.CHARACTERS.keys()) + custom_chars)
        custom_bgs = [b["id"] for b in sketch_assets.list_custom_backgrounds()]
        bgs = ", ".join(list(stickman.BACKGROUNDS.keys()) + custom_bgs)
        accessories = ", ".join(sorted(sketch_assets.ACCESSORY_SLOTS.keys()))
        builtin_props = ", ".join(sorted(k for k in sketch_assets.BUILTIN_SVGS.keys() if k not in sketch_assets.ACCESSORY_SLOTS))
        unified_models = my_models.all_models()
        model_note = ""
        if unified_models:
            lines = []
            for m in unified_models[:16]:
                m_char = (m.stick or {}).get("character") or ""
                is_actor = m.is_person or (m_char in stickman.CHARACTERS) or (sketch_assets.get_custom_character(m_char or m.id) is not None)
                if is_actor:
                    accs = list((m.stick or {}).get("accessories") or [])
                    lines.append(
                        f"  - {m.name} (id={m.id}, character={m_char or 'default'}, "
                        f"accessories={accs}, personality={m.personality or 'general'})"
                    )
                else:
                    lines.append(
                        f"  - {m.name} (object, svg_prop={(m.stick or {}).get('svg_prop') or m.id})"
                    )
            model_note = (
                "\n  UNIFIED MODELS & OBJECTS LIBRARY (reuse by exact name/id when they fit; their saved stickman look & accessories are applied automatically):\n"
                + "\n".join(lines)
            )
        notes.append(
            "STICKMAN EXPLAINER MODE (monetizable YouTube Shorts / Reels whiteboard explainer — like Casually Explained / CGP Grey / whiteboard finance):\n"
            "  1. SHORT PUNCHY BEATS: Write 6–8 crisp explainer scenes (8–15 spoken words each, ~3.5–5s per scene). ONE clear concept per scene.\n"
            "  2. MONETIZABLE EXPLAINER VISUALS: For EVERY scene include an 'explainer' object with:\n"
            "     - 'template': rotate cleanly across: 'stat', 'comparison', 'chart', 'flow', 'checklist', 'callout'\n"
            "     - 'theme': 'paper' (warm whiteboard), 'slate' (modern dark), or 'chalkboard' (pick ONE consistent theme across the whole video)\n"
            "     - 'hostPose': one of 'explain', 'point', 'think', 'shock', 'celebrate', 'shrug'\n"
            "     - 'icon': one Lucide icon slug from: brain, trending-up, wallet, clock, flame, target, shield, zap, lightbulb, rocket, alert-triangle, check-circle, dollar-sign, heart, users, trophy, lock, book-open, bar-chart\n"
            "     - 'headline': punchy 2–4 word top title\n"
            "     - 'triggerWord': exact word from 'text' where the main diagram/stat punches in\n"
            "     - Template payload (include the matching key for 'template'):\n"
            "       * stat: 'stat': {'value': '93%', 'label': 'short 3-5 word caption'}\n"
            "       * comparison: 'comparison': {'leftTitle': '99%', 'leftPoints': ['A', 'B'], 'rightTitle': '1%', 'rightPoints': ['C', 'D']}\n"
            "       * chart: 'chart': {'kind': 'bar' or 'line', 'label': 'Chart Title', 'points': [{'label': 'Y1', 'value': 15}, {'label': 'Y3', 'value': 42}, {'label': 'Y5', 'value': 95}]}\n"
            "       * flow: 'flow': {'items': ['Step 1', 'Step 2', 'Step 3']}\n"
            "       * checklist: 'checklist': {'items': ['Point 1', 'Point 2', 'Point 3']}\n"
            "       * callout: 'callout': {'keyword': 'COMPOUNDING', 'subtext': 'Small daily wins multiply'}\n"
            "  3. Also include a concise 'stick' fallback object ('background', 'actors', 'headline') for compatibility."
            f"{model_note}"
        )
    return ("\n\nAdditional direction:\n- " + "\n- ".join(notes)) if notes else ""


def _script_from_data(data: Optional[Dict], topic: str, for_stickman: bool = False) -> Optional[VideoScript]:
    """Turn the JSON a language model wrote (the shape LLM_SYSTEM_PROMPT asks for) into a script.
    None when it is not usable: no scenes, or fewer than two with spoken text."""
    try:
        if not data or not data.get("scenes"):
            return None
        enriched_sticks = None
        if for_stickman:
            from faceless_shorts import sketch_assets
            enriched_sticks = sketch_assets.enrich_script_stick_scenes(data)
        scenes = [
            Scene(
                index=s.get("index", i + 1),
                text=s.get("text", ""),
                visual_prompt=s.get("visual_prompt", ""),
                motion=s.get("motion", "punch_zoom_in"),
                stick=(
                    enriched_sticks[i]
                    if enriched_sticks is not None and i < len(enriched_sticks)
                    else (s.get("stick") if isinstance(s.get("stick"), dict) else None)
                ),
                explainer=s.get("explainer") if isinstance(s.get("explainer"), dict) else None,
                blender=s.get("blender") if isinstance(s.get("blender"), dict) else None,
                featuring=list(s["featuring"]) if isinstance(s.get("featuring"), list) else None,
                headline=s.get("headline") or None,
                speaker=str(s.get("speaker")).strip() if s.get("speaker") else None,
            )
            for i, s in enumerate(data["scenes"])
            if s.get("text")
        ]
        if len(scenes) < 1:
            return None
        key = re.sub(r"[^\w\s]", "", topic).replace(" ", "_").lower()[:60].strip("_") or "custom"
        raw_cast = data.get("cast")
        cast = {str(k): str(v) for k, v in raw_cast.items()} if isinstance(raw_cast, dict) else {}
        if not cast:
            speakers = [sc.speaker for sc in scenes if sc.speaker]
            cast = {sp: "character voice" for sp in dict.fromkeys(speakers)} if speakers else {"Narrator": "main narrator"}
        return VideoScript(
            title=data.get("title", f"{topic.title()[:60]}"),
            niche=key,
            target_duration=int(data.get("target_duration", 45)),
            hook=data.get("hook", scenes[0].text),
            scenes=scenes,
            cta=data.get("cta", ""),
            tags=data.get("tags", [f"#{key}", "#shorts"]),
            visual_style=str(data.get("visual_style") or ""),
            cast=cast,
        )
    except Exception:
        return None

def _build_storyboard_prompt(
    topic: str,
    language: str,
    scene_count: Optional[int] = None,
    tone: str = "",
    for_stickman: bool = False,
    dialogue_mode: bool = False,
    models: Sequence = (),
) -> str:
    """Build a rich storyboard-generation prompt that turns even a short 1-line idea into a complete vertical short."""
    from faceless_shorts.config import LANGUAGES, SCENE_MOTIONS

    spoken = LANGUAGES.get(language, {}).get("name", language)
    if for_stickman:
        visual_rules = (
            "- Stick-figure comic mode: DO NOT write hyper-realistic, photorealistic, lighting, or camera-movement descriptions. "
            "Keep 'visual_style' brief (e.g. 'Clean hand-drawn stickman comic') and each scene's 'visual_prompt' to a plain 1-line staging summary.\n"
        )
    else:
        visual_rules = (
            "- Include a top-level 'visual_style' describing the shared setting, lighting, color palette, and recurring character appearance so every scene feels like ONE cohesive film.\n"
            "- Write vivid, specific, self-contained 'visual_prompt' descriptions for every scene (framing, lighting, camera move, exact character appearance & clothing).\n"
            f"- Give each scene a varied 'motion' from: {', '.join(SCENE_MOTIONS)}.\n"
        )
    return (
        f"You are an expert vertical short-form video director & storyteller (YouTube Shorts / Reels / TikTok).\n"
        f"Turn the following idea (even if it is just a brief one-liner!) into a complete, engaging, original scene-by-scene storyboard:\n"
        f"IDEA: {topic}\n\n"
        f"STORYTELLING RULES:\n"
        f"- Even if the user gave only a 1-line premise, expand it into a vivid, memorable mini-story with a real 3-second hook, clear progression, emotional/curious middle, and satisfying payoff or punchline.\n"
        f"- NEVER use generic clickbait filler like 'Nobody tells you the brutal truth', '99% of people don't know', or vague motivational fluff.\n"
        f"- Keep each scene's spoken 'text' crisp, natural, and easy to say aloud (1–2 punchy sentences, ~10–20 words per scene).\n"
        f"- Write the title, hook, every scene's text, and cta in {spoken}. Write visual_prompt and visual_style in English.\n"
        f"{visual_rules}"
        f"- Include a top-level 'cast' object mapping each speaking role (e.g. 'Narrator' or character names like 'Ela', 'Kid', 'Mom') to a concise description stating gender, age group (child/young/adult/older), and tone, and set 'speaker' on every scene."
        f"{_direction_instructions(scene_count, tone, for_stickman, dialogue_mode=dialogue_mode, models=models)}"
    )


def _agy_lookup(
    topic: str,
    language: str,
    scene_count: Optional[int] = None,
    tone: str = "",
    for_stickman: bool = False,
    dialogue_mode: bool = False,
    models: Sequence = (),
) -> Optional[VideoScript]:
    """Ask local `agy` CLI to expand even a 1-line idea into a rich multi-scene storyboard JSON."""
    from faceless_shorts import agy_cli

    if not agy_cli.available():
        return None
    prompt = _build_storyboard_prompt(
        topic=topic,
        language=language,
        scene_count=scene_count,
        tone=tone,
        for_stickman=for_stickman,
        dialogue_mode=dialogue_mode,
        models=models,
    )
    try:
        data = agy_cli.write_json(prompt, system=LLM_SYSTEM_PROMPT)
    except Exception:
        return None
    return _script_from_data(data, topic, for_stickman=for_stickman)


def _gemini_lookup(
    topic: str,
    language: str,
    scene_count: Optional[int] = None,
    tone: str = "",
    for_stickman: bool = False,
    model: Optional[str] = None,
    dialogue_mode: bool = False,
    models: Sequence = (),
) -> Optional[VideoScript]:
    """Ask Gemini (online) for a fresh script. None when there is no key or no usable script comes back."""
    from faceless_shorts.integrations import GeminiClient

    prompt = _build_storyboard_prompt(
        topic=topic,
        language=language,
        scene_count=scene_count,
        tone=tone,
        for_stickman=for_stickman,
        dialogue_mode=dialogue_mode,
        models=models,
    )
    return _script_from_data(GeminiClient().write_json(prompt, system=LLM_SYSTEM_PROMPT, model=model), topic)


def revise_script(
    script: VideoScript,
    feedback: str,
    language: str = "en",
    script_engine: str = "agy",
    script_model: Optional[str] = None,
    for_stickman: bool = False,
    dialogue_mode: bool = False,
    models: Sequence = (),
) -> Optional[VideoScript]:
    """Revise an existing storyboard JSON using user feedback exclusively via local `agy` CLI."""
    from faceless_shorts import agy_cli
    from faceless_shorts.config import LANGUAGES, SCENE_MOTIONS

    if not agy_cli.available():
        raise ValueError("Local `agy` CLI was not found. Install `agy` to revise storyboards.")

    spoken = LANGUAGES.get(language, {}).get("name", language)
    prompt = (
        f"Here is the current storyboard JSON for a short vertical reel:\n"
        f"{json.dumps(script.to_dict(), ensure_ascii=False, indent=2)}\n\n"
        f"User feedback to apply:\n{feedback.strip()}\n\n"
        f"Return the updated complete storyboard JSON in the exact same structure (title, niche, target_duration, hook, visual_style, cast, scenes, cta, tags). "
        f"Keep spoken text in {spoken} and visual_prompt/visual_style in English. "
        f"Preserve visual continuity across all scenes, keep 'speaker' and 'blender' (action, camera, mood) on every scene. "
        f"Motions must come from: {', '.join(SCENE_MOTIONS)}."
        f"{_direction_instructions(None, '', for_stickman, dialogue_mode=dialogue_mode, models=models)}"
    )
    data = agy_cli.write_json(prompt, system=LLM_SYSTEM_PROMPT)
    return _script_from_data(data, script.title or script.niche)


def create_or_get_script(
    niche_or_topic: str,
    language: str = "en",
    use_llm: bool = True,
    script_engine: str = "agy",
    scene_count: Optional[int] = None,
    tone: str = "",
    for_stickman: bool = False,
    script_model: Optional[str] = None,
    dialogue_mode: bool = False,
    models: Sequence = (),
) -> VideoScript:
    """
    Unified script resolver:
      1. Explicit pre-built preset (when `niche_or_topic` matches a preset file)
      2. Local `agy` CLI (sole script writer for all custom ideas — turns even a 1-liner into a complete script & storyboard)
      3. Offline fallback (`use_llm=False` only, used by offline tests)
    """
    key = niche_or_topic.lower().replace(" ", "_")
    lang = (language or "en").lower()

    # 1. Explicit pre-built preset (language aware)
    template = get_template(key, language=lang)
    if template:
        return template

    # 2. Local `agy` CLI is the sole script writer for custom ideas
    if use_llm:
        from faceless_shorts import agy_cli

        if not agy_cli.available():
            raise ValueError("Local `agy` CLI was not found. Install `agy` to generate scripts from ideas.")
        agy_script = _agy_lookup(
            niche_or_topic,
            lang,
            scene_count=scene_count,
            tone=tone,
            for_stickman=for_stickman,
            dialogue_mode=dialogue_mode,
            models=models,
        )
        if agy_script:
            return agy_script
        raise ValueError("agy CLI did not return a valid storyboard JSON. Check View agy Logs and try regenerating.")

    # 3. Offline fallback (only when use_llm=False)
    if len(niche_or_topic.split()) <= 6:
        knowledge = _knowledge_lookup(niche_or_topic)
        if knowledge:
            return knowledge
    script = DynamicScriptBuilder.build(topic=niche_or_topic, niche=key, language=lang)
    if scene_count and 2 <= scene_count < len(script.scenes):
        script.scenes = script.scenes[:scene_count]
    return script
