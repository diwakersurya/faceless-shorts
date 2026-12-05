"""
Stickman scene engine: draws a scene as an animated stick-figure clip with Pillow and pipes
the frames to FFmpeg. No model and no network, so it is instant, free and works offline.

What a scene shows comes from its optional `stick` storyboard in the script JSON:

    {"action": "think", "other": "angry", "bubble": "?", "other_bubble": "!!", "headline": "ASK ONE QUESTION"}

    action        what the main figure does (one of ACTIONS)
    other         adds a second figure; it acts first, then the main figure reacts
    bubble        a few characters in the main figure's bubble (a thought bubble when it thinks)
    other_bubble  the same for the second figure
    headline      up to six words that pop in along the top

A scene without a storyboard gets its action from keywords in its text (storyboard_for).
"""

import math
import os
import re
import subprocess
from functools import lru_cache
from typing import Callable, Dict, Optional, Sequence, Tuple

from PIL import Image, ImageDraw, ImageFont

# Everything is laid out on a 1080x1920 design canvas and scaled to the size asked for.
W, H = 1080, 1920
S = 2                      # lines are drawn at twice the size and reduced, which smooths them
GROUND = 1260              # y of the line the figures stand on
FIG = 1.3                  # figure size
CAPTION_MARGIN_V = 400     # bottom margin (on a 1920 canvas) that puts captions under the ground line
INK, PAPER, ACCENT = (28, 28, 32), (250, 247, 240), (226, 62, 52)

TORSO, UPPER_ARM, FOREARM, THIGH, SHIN, HEAD = (n * FIG for n in (175, 88, 82, 105, 105, 58))
LEGS = (THIGH + SHIN) * 0.985          # hip height when standing
SIT = LEGS - 45                        # how far the hips drop to sit on the ground
STAND_HEAD_Y = GROUND - LEGS - TORSO - HEAD - 6 * FIG

# Hand-drawn Latin fonts, plus script-aware fallbacks so Hindi/Japanese/Arabic/Russian headlines render cleanly.
_FONTS = (
    "/System/Library/Fonts/MarkerFelt.ttc",
    "/System/Library/Fonts/Supplemental/Comic Sans MS Bold.ttf",
    "C:/Windows/Fonts/comicbd.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
)

_SCRIPT_FONTS = {
    "hi": (
        "/System/Library/Fonts/Kohinoor.ttc",
        "/System/Library/Fonts/Supplemental/DevanagariMT.ttc",
        "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf",
    ),
    "ja": (
        "/System/Library/Fonts/ヒラギノ角ゴシック W6.ttc",
        "/System/Library/Fonts/Hiragino Sans GB.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    ),
    "ar": (
        "/System/Library/Fonts/GeezaPro.ttc",
        "/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf",
    ),
    "ru": (
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ),
}


def _detect_script(text: str) -> str:
    for ch in text:
        code = ord(ch)
        if 0x0900 <= code <= 0x097F:
            return "hi"
        if 0x3040 <= code <= 0x30FF or 0x4E00 <= code <= 0x9FFF:
            return "ja"
        if 0x0600 <= code <= 0x06FF:
            return "ar"
        if 0x0400 <= code <= 0x04FF:
            return "ru"
    return "en"


@lru_cache(maxsize=None)
def _font(size: int, script: str = "en") -> ImageFont.ImageFont:
    candidates = (_SCRIPT_FONTS.get(script, ()) + _FONTS) if script != "en" else _FONTS
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    try:
        return ImageFont.load_default(size)
    except TypeError:  # Pillow before 10.1 has one fixed size
        return ImageFont.load_default()


def _clamp(x: float) -> float:
    return max(0.0, min(1.0, x))


def _smooth(x: float) -> float:
    x = _clamp(x)
    return x * x * (3 - 2 * x)


def _pop(x: float) -> float:
    """0 -> 1 with a small overshoot, for things that pop in."""
    x = _clamp(x)
    c = 1.70158
    return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


# ------------------------------------------------------------------ POSES
# Angles are degrees from straight down, positive toward the way the figure faces.
# L is the far arm/leg, R the near one. el/kn bend relative to the upper limb. dx/dy move the hips.
STAND = dict(lean=0, shL=-10, elL=8, shR=10, elR=8, hipL=-7, knL=0, hipR=7, knR=0, dx=0, dy=0)
Pose = Dict[str, float]
sin = math.sin


def _p(**changes: float) -> Pose:
    return {**STAND, **changes}


def _stride(t: float, speed: float, swing: float, lean: float, elbow: float) -> Pose:
    p = 2 * math.pi * t * speed
    return _p(
        lean=lean, shL=swing * sin(p), elL=elbow, shR=-swing * sin(p), elR=elbow,
        hipL=-swing * sin(p), knL=-swing * (0.5 + 0.5 * sin(p + 1.2)),
        hipR=swing * sin(p), knR=-swing * (0.5 + 0.5 * sin(p + math.pi + 1.2)),
        dy=-9 * abs(sin(p)),
    )


def _lift(t: float) -> Pose:
    r = 0.5 + 0.5 * sin(3 * t)  # 0 = bar at the shoulders, 1 = pressed overhead
    up, bend = 75 + 85 * r, 100 - 85 * r
    return _p(shL=-up, elL=-bend, shR=up, elR=bend, hipL=-14, hipR=14)


def _clap(t: float) -> Pose:
    c = 0.5 + 0.5 * sin(14 * t)  # 0 = hands apart, 1 = hands clapping together
    return _p(lean=3, shL=28 + 26 * c, elL=75 + 22 * c, shR=32 + 24 * c, elR=75 + 22 * c, dy=-4 * c)


def _dance(t: float) -> Pose:
    s = sin(6.5 * t)
    b = abs(sin(6.5 * t))
    return _p(
        lean=10 * s,
        shL=-110 + 45 * s, elL=-35 - 25 * s,
        shR=110 + 45 * s, elR=35 - 25 * s,
        hipL=-14 - 10 * s, knL=-18 * b,
        hipR=14 - 10 * s, knR=-18 * (1 - b),
        dx=22 * s, dy=-18 * b,
    )


def _punch(t: float) -> Pose:
    jab = max(0.0, sin(9 * t)) ** 2  # snappy forward jab
    return _p(
        lean=12 + 10 * jab,
        shL=45 - 20 * jab, elL=110,
        shR=50 + 42 * jab, elR=115 - 110 * jab,
        hipL=-22, knL=-10, hipR=20, knR=-12,
        dx=18 * jab,
    )


def _jump(t: float) -> Pose:
    air = max(0.0, sin(4.2 * t))  # 0 = on ground, 1 = peak of jump
    return _p(
        lean=-4 * air,
        shL=-30 - 125 * air, elL=-15,
        shR=30 + 125 * air, elR=15,
        hipL=-10 - 22 * air, knL=-55 * air,
        hipR=10 + 22 * air, knR=-55 * air,
        dy=-120 * air,
    )


# Each action is a pose that keeps moving: t is seconds since the action started.
ACTIONS: Dict[str, Callable[[float], Pose]] = {
    "stand": lambda t: _p(),
    "talk": lambda t: _p(lean=2, shR=38 + 6 * sin(5 * t), elR=85 + 22 * sin(5 * t)),
    "point": lambda t: _p(lean=6, shL=-18, elL=12, shR=86 + 5 * sin(9 * t), elR=4, hipL=-12, hipR=12),
    "present": lambda t: _p(lean=-3, shL=-20, elL=14, shR=115 + 10 * sin(3 * t), elR=12 + 8 * sin(3 * t), hipL=-10, hipR=10),
    "angry": lambda t: _p(lean=7 + 2 * sin(16 * t), shL=-18, elL=12, shR=86 + 7 * sin(16 * t), elR=4, hipL=-12, hipR=12),
    "think": lambda t: _p(lean=-3, shR=50, elR=125 + 4 * sin(2 * t)),
    "idea": lambda t: _p(lean=-6, shL=-16, elL=10, shR=162 + 4 * sin(6 * t), elR=6, dy=-12 * abs(sin(3 * t))),
    "shock": lambda t: _p(lean=-14, shL=55, elL=118, shR=62, elR=118, hipL=-12, hipR=12, dx=4 * sin(34 * t), dy=-10 * abs(sin(6 * t))),
    "facepalm": lambda t: _p(lean=10 + 2 * sin(2.5 * t), shL=-12, elL=10, shR=68, elR=122 + 3 * sin(5 * t)),
    "stress": lambda t: _p(lean=6 + 3 * sin(18 * t), shL=-125, elL=95, shR=125, elR=-95, hipL=-10, hipR=10, dx=5 * sin(30 * t)),
    "shrug": lambda t: _p(shL=-35, elL=-75 - 8 * sin(3 * t), shR=35, elR=75 + 8 * sin(3 * t), dy=-5 * max(0.0, sin(3 * t))),
    "celebrate": lambda t: _p(shL=-150, elL=-20, shR=150, elR=20, hipL=-12, hipR=12, dy=-60 * abs(sin(5 * t))),
    "clap": _clap,
    "laugh": lambda t: _p(lean=16 + 7 * sin(12 * t), shL=24, elL=75, shR=36, elR=88, hipL=-12, knL=-14, hipR=12, knR=-14, dy=12 - 12 * abs(sin(12 * t))),
    "cry": lambda t: _p(lean=18 + 3 * sin(5 * t), shL=58, elL=118 + 6 * sin(7 * t), shR=62, elR=118 - 6 * sin(7 * t)),
    "slump": lambda t: _p(lean=22 + 2 * sin(1.5 * t), shL=4, elL=4, shR=14, elR=4),
    "recoil": lambda t: _p(lean=-10, shL=-25, elL=20, shR=40, elR=110, dx=3 * sin(40 * t)),
    "wave": lambda t: _p(shR=150, elR=20 + 28 * sin(8 * t)),
    "dance": _dance,
    "flex": lambda t: _p(lean=-6, shL=-88, elL=-98 - 6 * sin(4 * t), shR=88, elR=98 + 6 * sin(4 * t), hipL=-16, hipR=16),
    "punch": _punch,
    "jump": _jump,
    "walk": lambda t: _stride(t, 1.6, 26, 4, 18),
    "run": lambda t: _stride(t, 3.0, 42, 12, 80),
    "sneak": lambda t: _p(**{**_stride(t, 1.0, 20, 18, 65), "dy": 26 - 6 * abs(sin(2 * math.pi * t))}),
    "lift": _lift,
    "scroll": lambda t: _p(lean=12, shL=34, elL=82, shR=38, elR=86 + 7 * sin(7 * t)),
    "work": lambda t: _p(lean=14, shL=42, elL=68 + 10 * sin(18 * t), shR=46, elR=68 - 10 * sin(18 * t), hipL=-75, knL=85, hipR=-65, knR=85, dy=SIT - 10),
    "read": lambda t: _p(lean=9 + 2 * sin(2 * t), shL=38, elL=76, shR=42, elR=76),
    "sleep": lambda t: _p(lean=24 + 2 * sin(1.4 * t), shL=-18, elL=12, shR=18, elR=20, hipL=-80, knL=150, hipR=70, knR=-145, dy=SIT + 6 * sin(1.4 * t)),
    "bow": lambda t: _p(lean=44 * (0.5 - 0.5 * math.cos(min(t, 1.6) * math.pi / 1.6)), shL=-8, elL=6, shR=8, elR=6),
    "namaste": lambda t: _p(lean=6 + 3 * sin(2.5 * t), shL=26, elL=118, shR=26, elR=118, hipL=-5, hipR=5),
    "meditate": lambda t: _p(shL=-28, elL=4, shR=28, elR=-4, hipL=-80, knL=165, hipR=80, knR=-165, dy=SIT + 4 * sin(1.6 * t)),
}
_FACES = {
    "angry": "angry",
    "punch": "angry",
    "celebrate": "happy",
    "wave": "happy",
    "clap": "happy",
    "dance": "happy",
    "jump": "happy",
    "idea": "happy",
    "present": "happy",
    "namaste": "happy",
    "laugh": "laugh",
    "flex": "smug",
    "sneak": "smug",
    "shock": "surprised",
    "recoil": "surprised",
    "stress": "worried",
    "slump": "sad",
    "cry": "sad",
    "facepalm": "closed",
    "sleep": "closed",
    "bow": "closed",
    "meditate": "closed",
}
_THOUGHT = {"think", "meditate", "idea", "sleep"}   # these get a thought bubble instead of a speech bubble
_MOVING = {"walk": 260, "run": 620, "sneak": 140}   # ground speed (px/s) shown under a figure that strides on the spot

# Stick figure character silhouettes (12 distinct, recognizable archetypes).
CHARACTERS: Dict[str, str] = {
    "default": "Classic",
    "lady": "Lady",
    "kid": "Kid",
    "girl": "Kid (girl)",
    "elder": "Elder",
    "boss": "Boss / Suit",
    "hoodie": "Hoodie / Casual",
    "chef": "Chef",
    "doctor": "Doctor / Lab Coat",
    "hero": "Superhero (Cape)",
    "royal": "Royal (Mantle)",
    "robot": "Robot / AI",
}

# Soft pencil-sketch background scenes drawn behind the actors (never obscuring speech or faces).
BACKGROUNDS: Dict[str, str] = {
    "none": "Clean Paper",
    "office": "Office / Desk",
    "home": "Cozy Home",
    "cafe": "Cafe / Chai Shop",
    "park": "Park / Outdoors",
    "street": "City Street",
    "school": "Classroom / Chalkboard",
    "stage": "Stage / Spotlight",
    "gym": "Gym / Workout",
    "hospital": "Clinic / Hospital",
    "kitchen": "Kitchen",
    "night": "Night Sky",
    "beach": "Beach / Ocean",
    "mountains": "Mountains",
    "space": "Outer Space",
    "shop": "Storefront / Market",
}
_MODEL_KIND_TO_CHARACTER = {
    "man": "default",
    "woman": "lady",
    "boy": "kid",
    "girl": "girl",
}


def _mix(a: Pose, b: Pose, k: float) -> Pose:
    return {j: a[j] + (b[j] - a[j]) * k for j in STAND}


# ------------------------------------------------------------- STORYBOARD
_ROTATION = ("talk", "point", "shrug", "think", "present")
# First rule with a word in the scene text wins: (words, action, bubble).
_RULES: Tuple[Tuple[set, str, Optional[str]], ...] = (
    ({"gym", "lift", "lifting", "muscle", "muscles", "weight", "weights", "workout", "barbell", "deadlift", "squat", "strength"}, "lift", None),
    ({"flex", "strong", "stronger", "alpha", "beast", "physique", "built"}, "flex", None),
    ({"punch", "fight", "boxing", "hit", "strike", "attack", "battle", "warrior"}, "punch", None),
    ({"run", "running", "fast", "faster", "speed", "chase", "race", "escape"}, "run", None),
    ({"sneak", "secretly", "quietly", "spy", "hidden", "stealth", "creep"}, "sneak", None),
    ({"sleep", "sleeping", "nap", "insomnia", "dream", "bed", "midnight", "exhausted"}, "sleep", None),
    ({"calm", "still", "stillness", "peace", "breathe", "meditate", "meditation", "silence", "patience"}, "meditate", None),
    ({"phone", "scroll", "scrolling", "doomscroll", "tiktok", "instagram", "app", "screen", "notification"}, "scroll", None),
    ({"code", "coding", "laptop", "computer", "office", "job", "work", "working", "hustle", "desk", "email"}, "work", None),
    ({"book", "books", "read", "reading", "study", "studying", "learn", "research", "library"}, "read", None),
    ({"idea", "eureka", "discover", "discovery", "breakthrough", "realize", "realized", "genius", "hack", "trick"}, "idea", "!"),
    ({"shocking", "shocked", "insane", "crazy", "unbelievable", "mind", "blew", "jaw", "wtf", "impossible"}, "shock", "?!"),
    ({"mistake", "wrong", "stupid", "dumb", "regret", "oops", "embarrassing", "amateur"}, "facepalm", None),
    ({"stress", "stressed", "anxiety", "anxious", "panic", "overwhelmed", "burnout", "overthinking"}, "stress", None),
    ({"funny", "laugh", "laughing", "hilarious", "joke", "comedy", "humor", "ridiculous"}, "laugh", "HA"),
    ({"cry", "crying", "tears", "heartbreak", "depressed", "grief"}, "cry", None),
    ({"dance", "dancing", "party", "vibe", "music", "groove", "fun"}, "dance", None),
    ({"clap", "applause", "bravo", "respect", "props", "congrats"}, "clap", None),
    ({"jump", "leap", "skyrocket", "soar", "explode", "boost"}, "jump", None),
    ({"namaste", "pranam", "welcome", "greetings"}, "namaste", None),
    ({"thank", "thanks", "grateful", "humble", "honor", "respectful"}, "bow", None),
    ({"money", "cash", "rich", "wealth", "dollar", "dollars", "income", "profit", "millionaire", "billionaire"}, "celebrate", "$"),
    ({"win", "winner", "success", "victory", "achieve", "champion", "unstoppable"}, "celebrate", None),
    ({"fear", "afraid", "danger", "dangerous", "scary", "terrifying", "horror", "ghost", "death"}, "recoil", "!"),
    ({"sad", "fail", "failure", "lose", "lost", "tired", "weak", "lonely", "pain", "broke"}, "slump", None),
    ({"angry", "anger", "offended", "hate", "rage", "disrespect"}, "angry", "!!"),
    ({"stop", "never", "don't", "avoid", "quit", "warning", "rule"}, "point", "!"),
    ({"follow", "subscribe", "share", "comment"}, "wave", None),
    ({"why", "how", "what", "question", "wonder", "secret", "mystery", "think", "brain", "imagine"}, "think", "?"),
)


_ACTION_ALIASES = {
    "surprised": "shock",
    "scared": "shock",
    "shocked": "shock",
    "happy": "celebrate",
    "excited": "celebrate",
    "cheer": "celebrate",
    "sad": "slump",
    "tired": "slump",
    "mad": "angry",
    "furious": "angry",
    "run": "walk",
    "running": "walk",
}


def _resolve_action_name(raw: object) -> Optional[str]:
    a = str(raw or "").strip().lower()
    a = _ACTION_ALIASES.get(a, a)
    return a if a in ACTIONS else None


def storyboard_for(text: str, index: int = 0, stick: Optional[Dict] = None) -> Dict[str, Optional[str]]:
    """What to draw for a scene: the script's own storyboard when it has one, else keywords in its text.
    Always returns a plan the renderer can draw (an unknown action never raises)."""
    plan: Dict[str, Optional[str]] = {
        "action": _ROTATION[index % len(_ROTATION)],
        "other": None,
        "character": None,
        "other_character": None,
        "bubble": None,
        "other_bubble": None,
        "headline": None,
    }
    stick = stick if isinstance(stick, dict) else {}
    if not stick.get("action"):
        words = set(re.findall(r"[a-z']+", (text or "").lower()))
        for keys, action, bubble in _RULES:
            if words & keys:
                plan.update(action=action, bubble=bubble)
                break
        else:
            if "?" in (text or ""):
                plan.update(action="think", bubble="?")
    for key in plan:
        if stick.get(key) is not None:
            plan[key] = str(stick[key]).strip()[:12 if "bubble" in key else 60] or None  # a bubble only has room for a few characters
    if plan["action"] not in ACTIONS:
        plan["action"] = "talk"
    if plan["other"] not in ACTIONS:
        plan["other"] = None
    from faceless_shorts import sketch_assets
    if plan["character"] not in CHARACTERS and not (plan["character"] and sketch_assets.get_custom_character(plan["character"])):
        plan["character"] = None
    if plan["other_character"] not in CHARACTERS and not (plan["other_character"] and sketch_assets.get_custom_character(plan["other_character"])):
        plan["other_character"] = None

    # Multi-actor list (1-4 actors): [{"name": "Ravi", "action": "talk", "character": "default", "model": "ravi", "bubble": "Hi", "accessories": [...], "prop": "cup"}]
    raw_actors = stick.get("actors")
    if isinstance(raw_actors, list) and raw_actors:
        actors_out = []
        for idx, item in enumerate(raw_actors[:4]):
            if not isinstance(item, dict):
                continue
            act = _resolve_action_name(item.get("action")) or (plan["action"] if idx == 0 else "stand")
            react = _resolve_action_name(item.get("reaction"))
            ch = str(item.get("character") or "").strip().lower()
            if ch not in CHARACTERS and not (ch and sketch_assets.get_custom_character(ch)):
                ch = None
            raw_acc = item.get("accessories")
            accs = [str(a).strip().lower() for a in raw_acc if str(a).strip()][:4] if isinstance(raw_acc, list) else []
            actors_out.append({
                "name": str(item.get("name") or f"Actor {idx + 1}").strip()[:24],
                "model": str(item.get("model") or item.get("name") or "").strip()[:40] or None,
                "action": act,
                "reaction": react,
                "character": ch,
                "bubble": str(item.get("bubble")).strip()[:12] if item.get("bubble") else None,
                "reaction_bubble": str(item.get("reaction_bubble")).strip()[:12] if item.get("reaction_bubble") else None,
                "accessories": accs,
                "prop": str(item.get("prop") or "").strip()[:32] or None,
                "prop_mode": str(item.get("prop_mode") or "").strip().lower() if str(item.get("prop_mode") or "").strip().lower() in ("held", "ground", "callout") else None,
                "trigger_word": str(item.get("trigger_word") or "").strip().lower()[:32] or None,
                "accent_color": str(item.get("accent_color") or "").strip()[:16] or None,
            })
        if actors_out:
            plan["actors"] = actors_out

    if stick.get("trigger_word"):
        plan["trigger_word"] = str(stick.get("trigger_word")).strip().lower()[:32]
    if stick.get("callout"):
        plan["callout"] = str(stick.get("callout")).strip().lower()[:32]

    # Scene props / objects (reusable code-drawn SVG sketches)
    raw_objects = stick.get("objects") if stick.get("objects") is not None else stick.get("props")
    if isinstance(raw_objects, list) and raw_objects:
        objs = [str(o).strip().lower() for o in raw_objects if str(o).strip()][:4]
        if objs:
            plan["objects"] = objs
    else:
        # Auto-compose up to 2 relevant built-in/custom SVG props from the scene text if none were specified
        has_actor_prop = any(isinstance(a, dict) and a.get("prop") for a in (plan.get("actors") or []))
        if not has_actor_prop and text:
            from faceless_shorts import sketch_assets
            text_words = re.findall(r"[a-z]+", text.lower())
            auto_objs: List[str] = []
            for w in text_words:
                canon = sketch_assets.canonical_prop_name(w)
                if canon not in sketch_assets.ACCESSORY_SLOTS and sketch_assets.has_prop(canon) and canon not in auto_objs:
                    auto_objs.append(canon)
                    if len(auto_objs) >= 2:
                        break
            if auto_objs:
                plan["objects"] = auto_objs

    # Optional code-drawn background scene (built-in or permanently saved custom SVG background)
    raw_bg = str(stick.get("background") or stick.get("setting") or "").strip().lower()
    bg_slug = sketch_assets.slugify(raw_bg) if raw_bg else ""
    if raw_bg in BACKGROUNDS:
        plan["background"] = raw_bg
    elif bg_slug and sketch_assets.get_background_svg(bg_slug) is not None:
        plan["background"] = bg_slug
    else:
        plan["background"] = "none"

    return plan


# ---------------------------------------------------------------- DRAWING
def _draw_creature_rig(
    d: ImageDraw.ImageDraw,
    x: float,
    pose: Pose,
    facing: int,
    arch: Dict,
    face: str = "neutral",
    talking: float = 0.0,
    scale: float = 1.0,
    accent: Tuple[int, int, int] = ACCENT,
    t: float = 0.0,
    dark_bg: bool = False,
) -> Dict[str, object]:
    """Draw a non-humanoid articulated creature rig (`quadruped`, `winged`, or `prop_actor`)
    using modular SVG parts from `arch`, returning the same joint dict as `_figure` so speech bubbles,
    voice waves, props, and action extras work identically."""
    from faceless_shorts import sketch_assets

    rig = arch.get("rig", "quadruped")
    props = arch.get("proportions") or {}
    arch_scale = float(arch.get("scale", 1.0))
    bs = max(0.55, min(1.35, float(scale) * arch_scale))
    limb_col = (245, 245, 250) if dark_bg else INK
    shadow_col = (12, 16, 36) if dark_bg else (188, 178, 162)
    w = max(4, int(13 * FIG * bs * S))

    def line(points, colour=limb_col, width=w):
        pts = [(px * S, py * S) for px, py in points]
        d.line(pts, fill=colour, width=width, joint="curve")
        for px, py in pts:
            d.ellipse([px - width / 2, py - width / 2, px + width / 2, py + width / 2], fill=colour)

    def draw_eyes_and_mouth(ex_c: float, ey_c: float, mx_c: float, my_c: float, er: float):
        blink_phase = (t + (x * 0.007)) % 3.4
        is_blinking = (blink_phase > 3.26) and face not in ("closed", "laugh", "surprised")
        eff_face = "closed" if is_blinking else face
        eye_col = INK
        if eff_face == "closed":
            line([(ex_c - er * 1.6, ey_c), (ex_c + er * 1.6, ey_c)], colour=eye_col, width=max(3, int(er * 0.8 * S)))
        else:
            d.ellipse([(ex_c - er) * S, (ey_c - er) * S, (ex_c + er) * S, (ey_c + er) * S], fill=eye_col)
            d.ellipse([(ex_c - er * 0.35) * S, (ey_c - er * 0.45) * S, (ex_c + er * 0.2) * S, (ey_c + er * 0.05) * S], fill=PAPER)
        if talking > 0.05:
            mr_x = max(5.0, er * 1.45)
            mr_y = max(3.5, er * (0.45 + 1.15 * talking))
            d.ellipse([(mx_c - mr_x) * S, (my_c - mr_y) * S, (mx_c + mr_x) * S, (my_c + mr_y) * S], fill=INK)
            # Subtle comic voice waves near mouth
            for wi in range(2):
                wr = (14 + wi * 12) * bs * (0.85 + 0.25 * talking)
                wx = mx_c + facing * (12 * bs + wi * 10 * bs)
                d.arc(
                    [(wx - wr) * S, (my_c - wr * 0.6) * S, (wx + wr) * S, (my_c + wr * 0.6) * S],
                    start=-35 if facing > 0 else 145,
                    end=35 if facing > 0 else 215,
                    fill=accent,
                    width=max(2, int(4 * S)),
                )

    air_lift = max(0.0, -pose["dy"])
    cx = x + pose["dx"] * bs
    body_len_mul = float(props.get("body_len", 1.1))
    leg_len_mul = float(props.get("leg_len", 1.0))
    head_mul = float(props.get("head_scale", 1.0))

    if rig == "quadruped":
        # Grounded contact shadow wide enough for 4 paws
        sh_rx = max(46.0, (116.0 * body_len_mul - air_lift * 0.22) * bs)
        sh_ry = max(7.0, 15.0 * bs)
        d.ellipse([(cx - sh_rx) * S, (GROUND - sh_ry * 0.4) * S, (cx + sh_rx) * S, (GROUND + sh_ry * 1.2) * S], fill=shadow_col)

        leg_h = 112.0 * FIG * leg_len_mul * bs
        body_half = 82.0 * FIG * body_len_mul * bs
        bob = pose["dy"] * bs * 0.6 + (3.0 * bs * abs(sin(7.0 * t)) if talking > 0.05 else 0.0)
        body_y = GROUND - leg_h + bob

        rear_hip = (cx - facing * body_half, body_y + 4.0 * bs)
        chest = (cx + facing * body_half, body_y - 4.0 * bs)
        stride_a = math.radians(pose.get("hipL", 0.0) * 0.9)
        stride_b = math.radians(pose.get("hipR", 0.0) * 0.9)

        def draw_quad_leg(anchor, swing_rad, col):
            upper_len = leg_h * 0.54
            lower_len = leg_h * 0.50
            knee = (anchor[0] + facing * math.sin(swing_rad) * upper_len, anchor[1] + math.cos(swing_rad) * upper_len)
            paw_x = knee[0] + facing * math.sin(swing_rad * 0.55) * lower_len
            paw_y = min(GROUND, knee[1] + math.cos(swing_rad * 0.55) * lower_len)
            line([anchor, knee, (paw_x, paw_y)], colour=col, width=max(4, int(w * 0.88)))
            pr = max(5, int(10 * bs * S))
            d.ellipse([paw_x * S - pr, paw_y * S - pr * 0.6, paw_x * S + pr * 1.2, paw_y * S + pr * 0.6], fill=col)

        # Far legs behind body
        far_col = (180, 184, 198) if dark_bg else (85, 85, 92)
        draw_quad_leg((rear_hip[0] + facing * 12 * bs, rear_hip[1]), stride_b, far_col)
        draw_quad_leg((chest[0] - facing * 12 * bs, chest[1]), stride_a, far_col)

        # Wagging tail behind rear hip
        wag = 10.0 * bs * sin(7.5 * t)
        tail_cx = rear_hip[0] - facing * 56.0 * bs
        tail_cy = rear_hip[1] - 10.0 * bs + wag
        if arch.get("tail_svg"):
            sketch_assets.draw_svg_text(
                d, arch["tail_svg"], tail_cx * S, tail_cy * S,
                118 * bs * S, 96 * bs * S,
                ink=limb_col, accent=accent, paper=PAPER, flip_x=(facing < 0),
            )
        else:
            line([rear_hip, (tail_cx, tail_cy)], colour=limb_col)

        # Horizontal torso SVG
        mid_x = (rear_hip[0] + chest[0]) * 0.5
        mid_y = (rear_hip[1] + chest[1]) * 0.5
        if arch.get("body_svg"):
            sketch_assets.draw_svg_text(
                d, arch["body_svg"], mid_x * S, mid_y * S,
                (body_half * 2.55) * S, (124 * FIG * bs) * S,
                ink=limb_col, accent=accent, paper=PAPER, flip_x=(facing < 0),
            )
        else:
            line([rear_hip, chest], colour=limb_col, width=int(w * 1.4))

        # Near legs in front of body
        draw_quad_leg(rear_hip, stride_a, limb_col)
        draw_quad_leg(chest, stride_b, limb_col)

        # Neck + Head with talking bob
        neck_len = 56.0 * FIG * float(props.get("neck_len", 0.72)) * bs
        head_bob = -6.0 * bs * talking
        head = (chest[0] + facing * (neck_len * 0.85), chest[1] - neck_len * 0.72 + head_bob)
        line([chest, head], colour=limb_col, width=int(w * 1.1))
        head_r = HEAD * 0.92 * head_mul * bs
        if arch.get("head_svg"):
            sketch_assets.draw_svg_text(
                d, arch["head_svg"], (head[0] + facing * head_r * 0.15) * S, head[1] * S,
                head_r * 2.55 * S, head_r * 2.35 * S,
                ink=limb_col, accent=accent, paper=PAPER, flip_x=(facing < 0),
            )
        else:
            d.ellipse([(head[0] - head_r) * S, (head[1] - head_r) * S, (head[0] + head_r) * S, (head[1] + head_r) * S], fill=PAPER, outline=limb_col, width=w)

        draw_eyes_and_mouth(
            head[0] + facing * head_r * 0.22,
            head[1] - head_r * 0.16,
            head[0] + facing * head_r * 0.78,
            head[1] + head_r * 0.24,
            max(4.5, 6.2 * FIG * bs),
        )
        return {
            "head": head,
            "neck": chest,
            "hip": rear_hip,
            "L": (chest[0] + facing * 18 * bs, GROUND - 10 * bs),
            "R": (chest[0] + facing * 28 * bs, chest[1] + 24 * bs),
            "head_r": head_r,
        }

    if rig == "winged":
        flap = sin(9.5 * t) * (18.0 if air_lift > 4 or talking > 0.1 else 7.0) * bs
        hover = -18.0 * bs * (0.5 + 0.5 * sin(4.2 * t)) if air_lift > 2 else 0.0
        sh_rx = max(32.0, (66.0 - abs(hover) * 0.4) * bs)
        sh_ry = max(6.0, 12.0 * bs)
        d.ellipse([(cx - sh_rx) * S, (GROUND - sh_ry * 0.4) * S, (cx + sh_rx) * S, (GROUND + sh_ry * 1.1) * S], fill=shadow_col)

        body_y = GROUND - 106.0 * FIG * bs + pose["dy"] * bs * 0.5 + hover
        body = (cx, body_y)

        # Perched stick legs & claws
        for off in (-16.0, 16.0):
            lx = cx + off * bs
            foot_y = GROUND if hover > -6 else body_y + 72.0 * FIG * bs
            line([(lx, body_y + 26 * bs), (lx, foot_y)], colour=limb_col, width=max(3, int(w * 0.65)))
            line([(lx - 10 * bs, foot_y), (lx + 14 * bs, foot_y)], colour=limb_col, width=max(3, int(w * 0.55)))

        # Tail behind body
        if arch.get("tail_svg"):
            sketch_assets.draw_svg_text(
                d, arch["tail_svg"], (cx - facing * 58 * bs) * S, (body_y + 12 * bs) * S,
                94 * bs * S, 76 * bs * S,
                ink=limb_col, accent=accent, paper=PAPER, flip_x=(facing < 0),
            )

        # Body SVG
        if arch.get("body_svg"):
            sketch_assets.draw_svg_text(
                d, arch["body_svg"], cx * S, body_y * S,
                138 * FIG * bs * S, 118 * FIG * bs * S,
                ink=limb_col, accent=accent, paper=PAPER, flip_x=(facing < 0),
            )

        # Flapping wing SVG
        if arch.get("wing_svg"):
            sketch_assets.draw_svg_text(
                d, arch["wing_svg"], (cx - facing * 8 * bs) * S, (body_y - 16 * bs + flap) * S,
                132 * FIG * bs * S, 108 * FIG * bs * S,
                ink=limb_col, accent=accent, paper=PAPER, flip_x=(facing < 0),
            )

        # Head + beak
        head = (cx + facing * 46 * FIG * bs, body_y - 52 * FIG * bs - 5.0 * bs * talking)
        head_r = HEAD * 0.78 * head_mul * bs
        if arch.get("head_svg"):
            sketch_assets.draw_svg_text(
                d, arch["head_svg"], head[0] * S, head[1] * S,
                head_r * 2.5 * S, head_r * 2.3 * S,
                ink=limb_col, accent=accent, paper=PAPER, flip_x=(facing < 0),
            )
        draw_eyes_and_mouth(
            head[0] + facing * head_r * 0.14,
            head[1] - head_r * 0.12,
            head[0] + facing * head_r * 0.82,
            head[1] + head_r * 0.10,
            max(4.0, 5.5 * FIG * bs),
        )
        return {
            "head": head,
            "neck": body,
            "hip": body,
            "L": (cx - facing * 24 * bs, body_y),
            "R": (cx + facing * 28 * bs, body_y),
            "head_r": head_r,
        }

    # rig == "prop_actor": expressive living/talking object or limbless creature (ghost, car, cloud, tree...)
    squash = 1.0 + 0.04 * sin(6.5 * t) + 0.05 * talking
    float_y = -14.0 * bs * (0.5 + 0.5 * sin(3.5 * t))
    sh_rx = max(36.0, 80.0 * bs)
    sh_ry = max(6.0, 13.0 * bs)
    d.ellipse([(cx - sh_rx) * S, (GROUND - sh_ry * 0.4) * S, (cx + sh_rx) * S, (GROUND + sh_ry * 1.1) * S], fill=shadow_col)

    body_w = 185.0 * FIG * bs / squash
    body_h = 225.0 * FIG * bs * squash
    cy = GROUND - body_h * 0.52 + pose["dy"] * bs * 0.6 + float_y

    if arch.get("body_svg"):
        sketch_assets.draw_svg_text(
            d, arch["body_svg"], cx * S, cy * S,
            body_w * S, body_h * S,
            ink=limb_col, accent=accent, paper=PAPER, flip_x=(facing < 0),
        )
    else:
        d.rounded_rectangle(
            [(cx - body_w * 0.45) * S, (cy - body_h * 0.45) * S, (cx + body_w * 0.45) * S, (cy + body_h * 0.45) * S],
            radius=int(24 * bs * S), fill=PAPER, outline=limb_col, width=w,
        )

    handL = (cx - body_w * 0.48, cy + 12 * bs)
    handR = (cx + body_w * 0.48, cy + 12 * bs)
    if arch.get("has_arms"):
        shL = (cx - body_w * 0.36, cy + 6 * bs)
        shR = (cx + body_w * 0.36, cy + 6 * bs)
        handL = (shL[0] - 48 * bs, shL[1] - 12 * bs + 14 * bs * sin(4 * t))
        handR = (shR[0] + 48 * bs, shR[1] - 18 * bs - 14 * bs * sin(4 * t))
        line([shL, handL], colour=limb_col, width=max(3, int(w * 0.72)))
        line([shR, handR], colour=limb_col, width=max(3, int(w * 0.72)))

    head = (cx, cy - body_h * 0.16)
    head_r = HEAD * 0.85 * bs
    eye_r = max(5.0, 6.8 * FIG * bs)
    # Draw a pair of expressive comic eyes shifted slightly toward facing direction
    eye_near_x = cx + facing * 22 * bs
    eye_far_x = cx - facing * 4 * bs
    eye_y = cy - body_h * 0.14
    d.ellipse([(eye_far_x - eye_r) * S, (eye_y - eye_r) * S, (eye_far_x + eye_r) * S, (eye_y + eye_r) * S], fill=INK)
    d.ellipse([(eye_far_x - eye_r * 0.35) * S, (eye_y - eye_r * 0.45) * S, (eye_far_x + eye_r * 0.2) * S, (eye_y + eye_r * 0.05) * S], fill=PAPER)
    draw_eyes_and_mouth(
        eye_near_x,
        eye_y,
        cx + facing * 12 * bs,
        cy + body_h * 0.04,
        eye_r,
    )
    return {
        "head": head,
        "neck": (cx, cy),
        "hip": (cx, cy + body_h * 0.3),
        "L": handL,
        "R": handR,
        "head_r": head_r,
    }


def _figure(
    d: ImageDraw.ImageDraw,
    x: float,
    pose: Pose,
    facing: int,
    face: str = "neutral",
    character: str = "default",
    has_photo_head: bool = False,
    talking: float = 0.0,
    scale: float = 1.0,
    accent: Tuple[int, int, int] = ACCENT,
    accessories: Sequence[str] = (),
    t: float = 0.0,
    dark_bg: bool = False,
) -> Dict[str, object]:
    """Draw one expressive comic figure standing at x on the ground line with contact shadow, feet, hands, and blink."""
    if character not in CHARACTERS:
        from faceless_shorts import sketch_assets
        arch = sketch_assets.get_custom_character(character)
        if arch and arch.get("rig") in ("quadruped", "winged", "prop_actor"):
            return _draw_creature_rig(
                d, x, pose, facing, arch, face=face, talking=talking,
                scale=scale, accent=accent, t=t, dark_bg=dark_bg,
            )
    is_kid = character in ("kid", "girl")
    has_dress = character in ("lady", "girl")
    bs = (0.72 if is_kid else 1.0) * max(0.65, min(1.25, float(scale)))  # body limb scale anchored cleanly on GROUND
    hs = (0.88 if is_kid else 1.0) * max(0.75, min(1.2, float(scale)))   # head scale
    head_r = HEAD * hs
    limb_col = (245, 245, 250) if dark_bg else INK
    outline_col = (196, 206, 232) if dark_bg else INK
    shadow_col = (12, 16, 36) if dark_bg else (188, 178, 162)

    def limb_end(start, angle, length):
        a = math.radians(angle)
        return (start[0] + facing * math.sin(a) * length, start[1] + math.cos(a) * length)

    w = max(4, int(15 * FIG * (0.88 if is_kid else 1.0) * max(0.75, min(1.15, float(scale))) * S))

    def line(points, colour=limb_col, width=w):
        pts = [(px * S, py * S) for px, py in points]
        d.line(pts, fill=colour, width=width, joint="curve")
        for px, py in pts:  # round ends and joints
            d.ellipse([px - width / 2, py - width / 2, px + width / 2, py + width / 2], fill=colour)

    # Soft grounded contact shadow under feet (shrinks slightly when jumping)
    air_lift = max(0.0, -pose["dy"])
    sh_rx = max(24.0, (74.0 - air_lift * 0.25) * bs)
    sh_ry = max(6.0, 14.0 * bs)
    sh_cx = x + pose["dx"] * bs
    d.ellipse(
        [(sh_cx - sh_rx) * S, (GROUND + 2 - sh_ry * 0.4) * S, (sh_cx + sh_rx) * S, (GROUND + 2 + sh_ry) * S],
        fill=shadow_col,
    )

    # Subtle energetic head-bob while speaking
    talk_bob = -4.5 * talking if talking > 0.1 else 0.0
    hip = (x + pose["dx"] * bs, GROUND - LEGS * bs + pose["dy"] * bs)
    neck = limb_end(hip, 180 - pose["lean"], TORSO * bs)
    head = limb_end(neck, 180 - pose["lean"], head_r + (6 * FIG + talk_bob) * bs)
    hands = {}
    for side in "LR":
        knee = limb_end(hip, pose["hip" + side], THIGH * bs)
        ankle = limb_end(knee, pose["hip" + side] + pose["kn" + side], SHIN * bs)
        line([hip, knee, ankle])
        # Expressive cartoon foot/shoe pointing in facing direction
        shoe_toe = (ankle[0] + facing * 28 * bs, ankle[1] + 2 * bs)
        line([ankle, shoe_toe], colour=limb_col, width=int(w * 0.92))
    line([hip, neck])

    # A-line dress/skirt for lady and kid-girl variants (drawn over lower torso, aligned with torso lean)
    if has_dress:
        waist = (hip[0] + (neck[0] - hip[0]) * 0.48, hip[1] + (neck[1] - hip[1]) * 0.48)
        hem_center = limb_end(waist, pose["lean"], TORSO * bs * 0.62)
        hem_half = (66 if character == "lady" else 56) * bs
        waist_half = 16 * bs
        dress_pts = [
            ((waist[0] - waist_half) * S, waist[1] * S),
            ((waist[0] + waist_half) * S, waist[1] * S),
            ((hem_center[0] + hem_half) * S, hem_center[1] * S),
            ((hem_center[0] - hem_half) * S, hem_center[1] * S),
        ]
        d.polygon(dress_pts, fill=PAPER, outline=INK, width=int(w * 0.8))
        # Subtle accent hem stripe
        d.line([dress_pts[3], dress_pts[2]], fill=accent, width=int(w * 0.55))
    elif character in ("hero", "royal"):
        # Flowing dynamic cape behind the torso
        cape_top = (neck[0] - facing * 10 * bs, neck[1] + 8 * bs)
        cape_out = (hip[0] - facing * (92 if character == "hero" else 76) * bs, hip[1] + (36 if character == "hero" else 70) * bs)
        cape_in = (hip[0] - facing * 16 * bs, hip[1] + (28 if character == "hero" else 64) * bs)
        d.polygon(
            [(cape_top[0] * S, cape_top[1] * S), (cape_out[0] * S, cape_out[1] * S), (cape_in[0] * S, cape_in[1] * S)],
            fill=accent, outline=INK, width=max(3, int(w * 0.65)),
        )
    elif character == "boss":
        # Crisp tailored blazer/suit torso with V-lapel and accent tie
        sh_half = 44 * bs
        waist_half = 34 * bs
        suit_pts = [
            ((neck[0] - sh_half) * S, (neck[1] + 8 * bs) * S),
            ((neck[0] + sh_half) * S, (neck[1] + 8 * bs) * S),
            ((hip[0] + waist_half) * S, (hip[1] + 8 * bs) * S),
            ((hip[0] - waist_half) * S, (hip[1] + 8 * bs) * S),
        ]
        d.polygon(suit_pts, fill=PAPER, outline=outline_col, width=max(3, int(w * 0.72)))
        v_bot = (neck[0] + (hip[0] - neck[0]) * 0.45, neck[1] + (hip[1] - neck[1]) * 0.45)
        d.line([((neck[0] - 18 * bs) * S, (neck[1] + 8 * bs) * S), (v_bot[0] * S, v_bot[1] * S), ((neck[0] + 18 * bs) * S, (neck[1] + 8 * bs) * S)], fill=INK, width=max(3, int(w * 0.5)))
        d.line([(neck[0] * S, (neck[1] + 12 * bs) * S), (v_bot[0] * S, (v_bot[1] + 28 * bs) * S)], fill=accent, width=max(4, int(w * 0.58)))
    elif character == "hoodie":
        # Cozy rounded hoodie torso + hood bump behind neck + drawstrings
        sh_half = 46 * bs
        waist_half = 42 * bs
        hoodie_pts = [
            ((neck[0] - sh_half) * S, (neck[1] + 10 * bs) * S),
            ((neck[0] + sh_half) * S, (neck[1] + 10 * bs) * S),
            ((hip[0] + waist_half) * S, (hip[1] + 10 * bs) * S),
            ((hip[0] - waist_half) * S, (hip[1] + 10 * bs) * S),
        ]
        d.polygon(hoodie_pts, fill=PAPER, outline=outline_col, width=max(3, int(w * 0.72)))
        hx0 = neck[0] - facing * 44 * bs
        d.ellipse([(hx0 - 18 * bs) * S, (neck[1] - 12 * bs) * S, (hx0 + 26 * bs) * S, (neck[1] + 28 * bs) * S], fill=accent, outline=outline_col, width=max(3, int(w * 0.55)))
        for dx_s in (-9, 9):
            d.line([((neck[0] + dx_s * bs) * S, (neck[1] + 14 * bs) * S), ((neck[0] + dx_s * bs) * S, (neck[1] + 58 * bs) * S)], fill=accent, width=max(3, int(w * 0.36)))
    elif character == "doctor":
        # Long white lab coat + collar + accent pocket badge
        coat_pts = [
            ((neck[0] - 40 * bs) * S, (neck[1] + 8 * bs) * S),
            ((neck[0] + 40 * bs) * S, (neck[1] + 8 * bs) * S),
            ((hip[0] + 52 * bs) * S, (hip[1] + 68 * bs) * S),
            ((hip[0] - 52 * bs) * S, (hip[1] + 68 * bs) * S),
        ]
        d.polygon(coat_pts, fill=PAPER, outline=outline_col, width=max(3, int(w * 0.72)))
        d.line([(neck[0] * S, (neck[1] + 14 * bs) * S), (hip[0] * S, (hip[1] + 66 * bs) * S)], fill=INK, width=max(3, int(w * 0.45)))
        px0, px1 = sorted([(neck[0] + facing * 12 * bs) * S, (neck[0] + facing * 28 * bs) * S])
        d.rectangle([px0, ((neck[1] + 44 * bs) * S), px1, ((neck[1] + 58 * bs) * S)], fill=accent)
    elif character == "chef":
        apron_pts = [
            ((neck[0] - 34 * bs) * S, (neck[1] + 26 * bs) * S),
            ((neck[0] + 34 * bs) * S, (neck[1] + 26 * bs) * S),
            ((hip[0] + 42 * bs) * S, (hip[1] + 54 * bs) * S),
            ((hip[0] - 42 * bs) * S, (hip[1] + 54 * bs) * S),
        ]
        d.polygon(apron_pts, fill=PAPER, outline=outline_col, width=max(3, int(w * 0.65)))
        d.line([((hip[0] - 38 * bs) * S, hip[1] * S), ((hip[0] + 38 * bs) * S, hip[1] * S)], fill=accent, width=max(3, int(w * 0.55)))
    elif character == "robot":
        d.rounded_rectangle(
            [((neck[0] - 38 * bs) * S), ((neck[1] + 14 * bs) * S), ((neck[0] + 38 * bs) * S), ((hip[1] - 8 * bs) * S)],
            radius=int(14 * bs * S), fill=PAPER, outline=outline_col, width=max(3, int(w * 0.72)),
        )
        d.ellipse([((neck[0] - 11 * bs) * S), ((neck[1] + 46 * bs) * S), ((neck[0] + 11 * bs) * S), ((neck[1] + 68 * bs) * S)], fill=accent, outline=INK, width=max(2, int(w * 0.35)))
    elif character not in CHARACTERS:
        # Custom permanently saved Stickman Character Archetype outfit SVG
        from faceless_shorts import sketch_assets
        arch = sketch_assets.get_custom_character(character)
        if arch and arch.get("torso_svg"):
            tcx = (neck[0] + hip[0]) * 0.5
            tcy = (neck[1] + hip[1]) * 0.52
            sketch_assets.draw_svg_text(
                d, arch["torso_svg"], tcx * S, tcy * S, 130 * bs * S, (TORSO * 1.05) * bs * S,
                ink=INK, accent=accent, paper=PAPER, flip_x=(facing < 0),
            )

    for side in "LR":
        elbow = limb_end(neck, pose["sh" + side], UPPER_ARM * bs)
        hands[side] = limb_end(elbow, pose["sh" + side] + pose["el" + side], FOREARM * bs)
        line([neck, elbow, hands[side]])
        # Crisp round cartoon hand at wrist
        hr = max(6, int(11 * bs * S))
        hx_s, hy_s = hands[side][0] * S, hands[side][1] * S
        d.ellipse([hx_s - hr, hy_s - hr, hx_s + hr, hy_s + hr], fill=PAPER, outline=limb_col, width=max(3, int(w * 0.42)))

    # Hair silhouettes behind/around the head (skipped if a photo face covers the head)
    if not has_photo_head:
        if character == "lady":
            # Smooth, tapered S-curve flowing ponytail at back of head + accent hair tie
            tie = (head[0] - facing * (head_r * 0.90), head[1] - head_r * 0.20)
            p0 = tie
            p1 = (tie[0] - facing * 52 * bs, tie[1] - 18 * bs)   # arches up & out from tie
            p2 = (tie[0] - facing * 14 * bs, tie[1] + 58 * bs)   # swoops gracefully inward
            p3 = (tie[0] - facing * 56 * bs, tie[1] + 104 * bs)  # gentle outward flick at tip
            steps = 16
            curve = []
            for k in range(steps + 1):
                u = k / steps
                mu = 1.0 - u
                cx = mu**3 * p0[0] + 3 * mu**2 * u * p1[0] + 3 * mu * u**2 * p2[0] + u**3 * p3[0]
                cy = mu**3 * p0[1] + 3 * mu**2 * u * p1[1] + 3 * mu * u**2 * p2[1] + u**3 * p3[1]
                curve.append((cx, cy))
            for k in range(steps):
                u = k / steps
                # Fuller near the middle-top, tapering smoothly toward the tip
                taper = 1.25 * (1.0 - 0.62 * (u ** 1.3)) + 0.18 * math.sin(math.pi * u)
                seg_w = max(4, int(w * taper))
                line([curve[k], curve[k + 1]], colour=INK, width=seg_w)
            d.ellipse([(tie[0] - 11 * bs) * S, (tie[1] - 11 * bs) * S, (tie[0] + 11 * bs) * S, (tie[1] + 11 * bs) * S], fill=accent)
        elif character == "girl":
            # Two cute curved side pigtails with accent ribbons
            for side_dir in (-1, 1):
                tie = (head[0] + side_dir * (head_r * 0.90), head[1] - head_r * 0.18)
                p0 = tie
                p1 = (tie[0] + side_dir * 34 * bs, tie[1] - 6 * bs)
                p2 = (tie[0] + side_dir * 16 * bs, tie[1] + 34 * bs)
                p3 = (tie[0] + side_dir * 40 * bs, tie[1] + 62 * bs)
                steps = 10
                curve = []
                for k in range(steps + 1):
                    u = k / steps
                    mu = 1.0 - u
                    cx = mu**3 * p0[0] + 3 * mu**2 * u * p1[0] + 3 * mu * u**2 * p2[0] + u**3 * p3[0]
                    cy = mu**3 * p0[1] + 3 * mu**2 * u * p1[1] + 3 * mu * u**2 * p2[1] + u**3 * p3[1]
                    curve.append((cx, cy))
                for k in range(steps):
                    u = k / steps
                    seg_w = max(4, int(w * (1.05 - 0.45 * u)))
                    line([curve[k], curve[k + 1]], colour=INK, width=seg_w)
                d.ellipse([(tie[0] - 10 * bs) * S, (tie[1] - 10 * bs) * S, (tie[0] + 10 * bs) * S, (tie[1] + 10 * bs) * S], fill=accent)
        elif character == "kid":
            # Playful spiky hair tuft on top of head
            top_x, top_y = head[0], head[1] - head_r + 2
            line([(top_x - 16 * bs, top_y + 4), (top_x - 24 * bs, top_y - 24 * bs)], colour=INK, width=int(w * 0.7))
            line([(top_x, top_y), (top_x + facing * 6 * bs, top_y - 30 * bs)], colour=INK, width=int(w * 0.7))
            line([(top_x + 16 * bs, top_y + 4), (top_x + 28 * bs, top_y - 20 * bs)], colour=INK, width=int(w * 0.7))
        elif character == "elder":
            # Soft curly hair bun at back + gentle brow wisps
            bun = (head[0] - facing * (head_r * 0.96), head[1] - head_r * 0.25)
            d.ellipse([(bun[0] - 20 * bs) * S, (bun[1] - 20 * bs) * S, (bun[0] + 20 * bs) * S, (bun[1] + 20 * bs) * S], fill=PAPER, outline=INK, width=max(3, int(w * 0.75)))
        elif character == "chef":
            # Puffy pleated chef toque hat on top of head
            ty = head[1] - head_r * 0.85
            d.rounded_rectangle([(head[0] - head_r * 0.78) * S, (ty - 42 * bs) * S, (head[0] + head_r * 0.78) * S, (ty + 8 * bs) * S], radius=int(12 * bs * S), fill=PAPER, outline=INK, width=max(3, int(w * 0.65)))
            for cx_off in (-28, 0, 28):
                d.ellipse([((head[0] + cx_off * bs - 24 * bs) * S), ((ty - 66 * bs) * S), ((head[0] + cx_off * bs + 24 * bs) * S), ((ty - 20 * bs) * S)], fill=PAPER, outline=INK, width=max(3, int(w * 0.65)))
        elif character == "robot":
            # Glowing antenna above mechanical head
            top_y = head[1] - head_r
            line([(head[0], top_y), (head[0], top_y - 34 * bs)], colour=INK, width=max(3, int(w * 0.6)))
            d.ellipse([(head[0] - 11 * bs) * S, (top_y - 48 * bs) * S, (head[0] + 11 * bs) * S, (top_y - 26 * bs) * S], fill=accent, outline=INK, width=max(2, int(w * 0.4)))

    if character == "robot" and not has_photo_head:
        d.rounded_rectangle(
            [(head[0] - head_r * 1.05) * S, (head[1] - head_r * 0.95) * S, (head[0] + head_r * 1.05) * S, (head[1] + head_r * 0.95) * S],
            radius=int(18 * bs * S), fill=PAPER, outline=outline_col, width=w,
        )
    else:
        d.ellipse([(head[0] - head_r) * S, (head[1] - head_r) * S, (head[0] + head_r) * S, (head[1] + head_r) * S], fill=PAPER, outline=outline_col, width=w)
    if not has_photo_head and character not in CHARACTERS:
        from faceless_shorts import sketch_assets
        arch = sketch_assets.get_custom_character(character)
        if arch and arch.get("head_svg"):
            sketch_assets.draw_svg_text(
                d, arch["head_svg"], head[0] * S, (head[1] - head_r * 0.82) * S,
                head_r * 2.1 * S, head_r * 1.9 * S,
                ink=INK, accent=accent, paper=PAPER, flip_x=(facing < 0),
            )
    thin = int(7 * FIG * hs * S)
    # Natural periodic eye-blink (~0.13s every 3.4s, offset slightly by actor x so actors don't blink in unison)
    blink_phase = (t + (x * 0.007)) % 3.4
    is_blinking = (blink_phase > 3.26) and face not in ("closed", "laugh", "surprised")
    eff_face = "closed" if is_blinking else face
    for near, off in ((False, 8), (True, 36)):  # both eyes sit toward the side the figure faces
        ex, ey, r = head[0] + facing * off * FIG * hs, head[1] - 6 * FIG * hs, 6 * FIG * hs
        if eff_face == "closed":
            line([(ex - r * 1.6, ey), (ex + r * 1.6, ey)], colour=INK, width=thin)
        elif eff_face == "laugh":
            line([(ex - r * 1.5, ey + r * 0.4), (ex, ey - r * 1.1), (ex + r * 1.5, ey + r * 0.4)], colour=INK, width=thin)
        elif eff_face == "surprised":
            d.ellipse([(ex - r * 1.35) * S, (ey - r * 1.35) * S, (ex + r * 1.35) * S, (ey + r * 1.35) * S], fill=INK)
        else:
            d.ellipse([(ex - r) * S, (ey - r) * S, (ex + r) * S, (ey + r) * S], fill=INK)
            # Tiny eye glint for warmth & life
            d.ellipse([(ex - r * 0.35) * S, (ey - r * 0.45) * S, (ex + r * 0.15) * S, (ey + r * 0.05) * S], fill=PAPER)
        if character == "lady" and face != "closed" and not has_photo_head:
            # Subtle outer eyelash flick
            lash_dir = facing if near else -facing
            line([(ex + lash_dir * r * 0.9, ey - r * 0.6), (ex + lash_dir * r * 1.8, ey - r * 1.4)], width=max(2, int(thin * 0.7)))
        if face == "angry":  # brows slanting down toward the middle
            inner, outer = (-facing if near else facing) * 13 * FIG * hs, (facing if near else -facing) * 13 * FIG * hs
            line([(ex + outer, ey - 25 * FIG * hs), (ex + inner, ey - 15 * FIG * hs)], width=thin)
        elif face == "worried":  # brows slanting up toward the middle
            inner, outer = (-facing if near else facing) * 13 * FIG * hs, (facing if near else -facing) * 13 * FIG * hs
            line([(ex + outer, ey - 15 * FIG * hs), (ex + inner, ey - 25 * FIG * hs)], width=thin)
        elif face == "smug" and near:  # one confident raised brow
            line([(ex - 11 * FIG * hs, ey - 22 * FIG * hs), (ex + 11 * FIG * hs, ey - 26 * FIG * hs)], width=thin)

    mx, my = head[0] + facing * 22 * FIG * hs, head[1] + 20 * FIG * hs
    if talking > 0.08:
        # Word-synced speaking mouth + subtle animated voice-wave ticks beside the mouth
        rx = (9 + 8 * talking) * FIG * hs
        ry = (2.5 + 11.5 * talking) * FIG * hs
        d.ellipse([(mx - rx) * S, (my - ry + 4 * FIG * hs) * S, (mx + rx) * S, (my + ry + 4 * FIG * hs) * S], fill=INK, outline=INK, width=thin)
        if talking > 0.32 and not has_photo_head:
            wx = head[0] + facing * (head_r + 18)
            wy = head[1] + 10 * hs
            for dy_w, ang_w in ((-18, -18), (0, 0), (18, 18)):
                rad = math.radians(ang_w)
                l1 = 10 + 12 * talking
                d.line(
                    [(wx * S, (wy + dy_w) * S), ((wx + facing * math.cos(rad) * l1) * S, (wy + dy_w + math.sin(rad) * l1) * S)],
                    fill=accent, width=max(4, int(5 * S)),
                )
    elif face in ("happy", "sad"):
        my = head[1] + (16 if face == "happy" else 30) * FIG * hs
        box = [(mx - 20 * FIG * hs) * S, (my - 12 * FIG * hs) * S, (mx + 20 * FIG * hs) * S, (my + 12 * FIG * hs) * S]
        start, end = (20, 160) if face == "happy" else (200, 340)  # lower half of the box smiles, upper half frowns
        d.arc(box, start, end, fill=INK, width=thin)
    elif face == "laugh":
        box = [(mx - 20 * FIG * hs) * S, (my - 10 * FIG * hs) * S, (mx + 20 * FIG * hs) * S, (my + 16 * FIG * hs) * S]
        d.chord(box, 0, 180, fill=INK, outline=INK, width=thin)
    elif face == "surprised":
        or_ = 11 * FIG * hs
        d.ellipse([(mx - or_) * S, (my - or_ + 4 * FIG * hs) * S, (mx + or_) * S, (my + or_ + 4 * FIG * hs) * S], fill=PAPER, outline=INK, width=thin)
    elif face == "smug":
        line([(mx - 14 * FIG * hs, my + 4 * FIG * hs), (mx + 6 * FIG * hs, my + 4 * FIG * hs), (mx + 18 * FIG * hs, my - 4 * FIG * hs)], width=thin)
    elif face == "worried":
        line([
            (mx - 16 * FIG * hs, my + 6 * FIG * hs), (mx - 6 * FIG * hs, my),
            (mx + 6 * FIG * hs, my + 6 * FIG * hs), (mx + 16 * FIG * hs, my),
        ], width=thin)

    # Wearable code-drawn SVG accessories (glasses, cap, crown, tie, scarf, headphones, etc.)
    if accessories:
        from faceless_shorts import sketch_assets
        for acc in accessories:
            slug = sketch_assets.canonical_prop_name(acc)
            slot = sketch_assets.ACCESSORY_SLOTS.get(slug, "head_top")
            if slot == "eyes" and not has_photo_head:
                ax = head[0] + facing * 22 * FIG * hs
                ay = head[1] - 6 * FIG * hs
                sketch_assets.draw_svg_prop(d, slug, ax * S, ay * S, head_r * 1.45 * S, ink=INK, accent=accent, paper=PAPER, flip_x=(facing < 0))
            elif slot == "mouth" and not has_photo_head:
                ax = head[0] + facing * 22 * FIG * hs
                ay = head[1] + 15 * FIG * hs
                sketch_assets.draw_svg_prop(d, slug, ax * S, ay * S, head_r * 0.95 * S, ink=INK, accent=accent, paper=PAPER, flip_x=(facing < 0))
            elif slot == "head_top":
                ax = head[0]
                ay = head[1] - head_r * 1.05
                sketch_assets.draw_svg_prop(d, slug, ax * S, ay * S, head_r * 1.75 * S, ink=INK, accent=accent, paper=PAPER, flip_x=(facing < 0))
            elif slot == "head_sides":
                sketch_assets.draw_svg_prop(d, slug, head[0] * S, (head[1] - head_r * 0.08) * S, head_r * 2.25 * S, ink=INK, accent=accent, paper=PAPER, flip_x=(facing < 0))
            elif slot == "neck":
                ax = neck[0]
                ay = neck[1] + 42 * bs
                sketch_assets.draw_svg_prop(d, slug, ax * S, ay * S, 92 * bs * S, ink=INK, accent=accent, paper=PAPER, flip_x=(facing < 0))

    return {"head": head, "neck": neck, "head_r": head_r, "L": hands["L"], "R": hands["R"]}


def _barbell(d: ImageDraw.ImageDraw, hands: Dict[str, Tuple[float, float]]) -> None:
    (lx, ly), (rx, ry) = sorted((hands["L"], hands["R"]))
    y = (ly + ry) / 2
    d.line([((lx - 95) * S, y * S), ((rx + 95) * S, y * S)], fill=INK, width=int(12 * S))
    for end in (lx - 95, rx + 95):
        d.rounded_rectangle([(end - 16) * S, (y - 62) * S, (end + 16) * S, (y + 62) * S], radius=int(10 * S), fill=ACCENT)


def _action_extras(d: ImageDraw.ImageDraw, action: str, parts: Dict[str, Tuple[float, float]], facing: int, t: float) -> None:
    """Draw expressive comic props and motion accents (lightbulb, shock lines, phone, laptop, book, Zzz, tears)."""
    hx, hy = parts["head"]
    thin = int(7 * S)
    gold = (242, 186, 46)
    tear_blue = (72, 154, 224)

    if action == "lift":
        _barbell(d, parts)
    elif action == "idea":
        # Glowing comic lightbulb popping above head with pulsing rays
        bx, by = hx, hy - HEAD - 105
        r = 34 * (0.94 + 0.08 * sin(8 * t))
        d.ellipse([(bx - r) * S, (by - r) * S, (bx + r) * S, (by + r) * S], fill=gold, outline=INK, width=thin)
        d.rounded_rectangle([(bx - 14) * S, (by + r - 4) * S, (bx + 14) * S, (by + r + 18) * S], radius=int(5 * S), fill=INK)
        for deg in (-140, -100, -60, -20, 200, 220):
            a = math.radians(deg)
            r1, r2 = r + 14, r + 32 + 6 * sin(10 * t)
            d.line([((bx + math.cos(a) * r1) * S, (by + math.sin(a) * r1) * S),
                    ((bx + math.cos(a) * r2) * S, (by + math.sin(a) * r2) * S)], fill=gold, width=int(8 * S))
    elif action == "shock":
        # Radiating comic shock bursts around head
        for deg in (-150, -120, -60, -30, 10, 170):
            a = math.radians(deg)
            pulse = 10 * sin(20 * t + deg)
            r1, r2 = HEAD + 28, HEAD + 68 + pulse
            d.line([((hx + math.cos(a) * r1) * S, (hy + math.sin(a) * r1) * S),
                    ((hx + math.cos(a) * r2) * S, (hy + math.sin(a) * r2) * S)], fill=ACCENT, width=int(8 * S))
    elif action == "stress":
        # Scribbly dark stress cloud + animated sweat drop
        cx, cy = hx, hy - HEAD - 70
        pts = [((cx + 38 * math.cos(k * 1.4 + t * 5)) * S, (cy + 18 * math.sin(k * 2.1 + t * 4)) * S) for k in range(10)]
        d.line(pts, fill=ACCENT, width=int(6 * S), joint="curve")
        dy = (t * 65) % 42
        sx, sy = hx - facing * (HEAD + 24), hy - 18 + dy
        d.ellipse([(sx - 9) * S, (sy - 13) * S, (sx + 9) * S, (sy + 13) * S], fill=tear_blue, outline=INK, width=int(4 * S))
    elif action == "cry":
        # Falling teardrops from eyes
        for offset in (0.0, 0.5):
            drop = ((t * 1.8 + offset) % 1.0)
            tx = hx + facing * (20 + 18 * offset)
            ty = hy + 10 + drop * 110
            d.ellipse([(tx - 8) * S, (ty - 12) * S, (tx + 8) * S, (ty + 12) * S], fill=tear_blue, outline=INK, width=int(3 * S))
    elif action == "sleep":
        # Floating rising "Z z z"
        for i, ch in enumerate(("z", "Z", "Z")):
            phase = (t * 0.65 + i * 0.33) % 1.0
            zx = hx + facing * (40 + phase * 85)
            zy = hy - HEAD - 20 - phase * 145
            sz = int((34 + i * 10) * S)
            d.text((zx * S, zy * S), ch, font=_font(sz), fill=INK, anchor="mm")
    elif action == "dance":
        # Floating musical notes
        for i, dx_off in enumerate((-115, 115)):
            bob = 18 * sin(6 * t + i * 2.0)
            nx, ny = hx + dx_off, hy - HEAD - 45 + bob
            d.text((nx * S, ny * S), "♪", font=_font(int(64 * S)), fill=ACCENT if i else INK, anchor="mm")
    elif action == "clap":
        # Little impact sparks when hands come together
        if sin(14 * t) > 0.65:
            mx = (parts["L"][0] + parts["R"][0]) / 2
            my = (parts["L"][1] + parts["R"][1]) / 2
            for deg in (-60, 0, 60, 120, 180, 240):
                a = math.radians(deg)
                d.line([((mx + math.cos(a) * 20) * S, (my + math.sin(a) * 20) * S),
                        ((mx + math.cos(a) * 44) * S, (my + math.sin(a) * 44) * S)], fill=ACCENT, width=int(6 * S))
    elif action == "punch":
        # Comic impact burst at the extended fist on jab peak
        if sin(9 * t) > 0.72:
            fx, fy = parts["R"]
            for deg in range(0, 360, 45):
                a = math.radians(deg)
                r2 = 52 if deg % 90 == 0 else 32
                d.line([((fx + math.cos(a) * 14) * S, (fy + math.sin(a) * 14) * S),
                        ((fx + math.cos(a) * r2) * S, (fy + math.sin(a) * r2) * S)], fill=ACCENT, width=int(7 * S))
    elif action == "scroll":
        # Smartphone in hands with subtle screen glow lines
        px, py = parts["R"]
        d.rounded_rectangle([(px - 14) * S, (py - 32) * S, (px + 14) * S, (py + 22) * S], radius=int(6 * S), fill=INK)
        d.rectangle([(px - 9) * S, (py - 24) * S, (px + 9) * S, (py + 12) * S], fill=(210, 232, 255))
    elif action == "work":
        # Minimal desk + open laptop in front of seated figure
        rx, ry = parts["R"]
        desk_y = ry + 18
        d.line([((rx - 45) * S, desk_y * S), ((rx + 120) * S, desk_y * S)], fill=INK, width=int(10 * S))
        d.line([((rx + 85) * S, desk_y * S), ((rx + 85) * S, GROUND * S)], fill=INK, width=int(10 * S))
        # Laptop base + angled screen
        d.line([((rx - 5) * S, (desk_y - 6) * S), ((rx + 65) * S, (desk_y - 6) * S)], fill=INK, width=int(9 * S))
        d.line([((rx + 60) * S, (desk_y - 6) * S), ((rx + 82) * S, (desk_y - 68) * S)], fill=ACCENT, width=int(9 * S))
    elif action == "read":
        # Open book held in hands
        rx, ry = parts["R"]
        d.polygon([((rx - 32) * S, (ry - 24) * S), (rx * S, (ry - 10) * S), (rx * S, (ry + 28) * S), ((rx - 32) * S, (ry + 16) * S)], fill=PAPER, outline=INK, width=int(6 * S))
        d.polygon([((rx + 32) * S, (ry - 24) * S), (rx * S, (ry - 10) * S), (rx * S, (ry + 28) * S), ((rx + 32) * S, (ry + 16) * S)], fill=PAPER, outline=INK, width=int(6 * S))
    elif action == "angry":
        # Comic anger cross-vein near forehead
        vx, vy = hx - facing * (HEAD - 8), hy - HEAD + 12
        pulse = 1.0 + 0.15 * sin(18 * t)
        s_ = 12 * pulse
        d.line([((vx - s_) * S, (vy - s_) * S), ((vx - 3) * S, (vy - 3) * S)], fill=ACCENT, width=int(5 * S))
        d.line([((vx + s_) * S, (vy - s_) * S), ((vx + 3) * S, (vy - 3) * S)], fill=ACCENT, width=int(5 * S))
        d.line([((vx - s_) * S, (vy + s_) * S), ((vx - 3) * S, (vy + 3) * S)], fill=ACCENT, width=int(5 * S))
        d.line([((vx + s_) * S, (vy + s_) * S), ((vx + 3) * S, (vy + 3) * S)], fill=ACCENT, width=int(5 * S))


def _fit(text: str, size: int, room: float, smallest: int, script: str = "en") -> int:
    """The largest font size (stepping down from size) at which text is no wider than room."""
    while size > smallest and _font(size * S, script).getlength(text) > room * S:
        size -= 6
    return size


def _bubble(d: ImageDraw.ImageDraw, cx: float, cy: float, k: float, text: str, head: Tuple[float, float], thought: bool, colour) -> None:
    if k <= 0.03:
        return
    script = _detect_script(text)
    size = _fit(text, 78, 195, 36, script)
    font = _font(max(1, int(size * k * S)), script)
    tw = font.getlength(text) / S
    rx = max(64.0, min(145.0, tw * 0.56 + 34.0)) * k
    ry = max(46.0, min(68.0, size * 0.68 + 20.0)) * k
    # Clamp cx inside safe frame margins so bubbles never clip off-screen
    cx = max(rx + 28.0, min(W - rx - 28.0, cx))
    tail = (head[0], head[1] - HEAD - 16)
    sh = 7 * k
    if thought:  # trail of crisp thought bubbles
        for i, r in enumerate((9, 14, 20)):
            f = 0.22 + 0.25 * i
            px, py = tail[0] + (cx - tail[0]) * f, tail[1] + (cy + ry - tail[1]) * f
            d.ellipse([(px - r * k) * S, (py - r * k) * S, (px + r * k) * S, (py + r * k) * S], fill=PAPER, outline=colour, width=int(6 * S))
    else:
        d.polygon([((cx - 22 * k) * S, (cy + ry * 0.65) * S), ((cx + 22 * k) * S, (cy + ry * 0.65) * S), (tail[0] * S, tail[1] * S)], fill=colour)
    # Soft comic drop shadow behind rounded speech pill
    d.rounded_rectangle([(cx - rx + sh) * S, (cy - ry + sh) * S, (cx + rx + sh) * S, (cy + ry + sh) * S], radius=int(36 * k * S), fill=(40, 38, 44))
    d.rounded_rectangle([(cx - rx) * S, (cy - ry) * S, (cx + rx) * S, (cy + ry) * S], radius=int(36 * k * S), fill=PAPER, outline=colour, width=int(7 * S))
    d.text((cx * S, (cy - 2) * S), text, font=font, fill=colour, anchor="mm")


def _headline(d: ImageDraw.ImageDraw, text: str, t: float, start: float, dark_bg: bool = False) -> None:
    script = _detect_script(text)
    display = text if script in ("hi", "ja", "ar") else text.upper()
    words = display.split()[:6]
    if not words:
        return
    size = _fit(" ".join(words), 104, 920, 50, script)
    font = _font(size * S, script)
    total_w = font.getlength(" ".join(words))
    x = (W * S - total_w) / 2
    main_col = (248, 246, 240) if dark_bg else INK
    shadow_col = (12, 14, 28) if dark_bg else (220, 212, 198)
    for i, word in enumerate(words):
        k = _pop((t - start - i * 0.18) / 0.28)
        width = font.getlength(word)
        if k > 0.03:
            wf = _font(max(1, int(size * k * S)), script)
            col = ACCENT if i == len(words) - 1 and len(words) > 1 else main_col
            d.text((x + width / 2 + 4 * S, 184 * S + 4 * S), word, font=wf, fill=shadow_col, anchor="mm")
            d.text((x + width / 2, 184 * S), word, font=wf, fill=col, anchor="mm")
        x += width + font.getlength(" ")
    # Crisp comic accent underline bar
    bar_k = _smooth((t - start) / 0.35)
    if bar_k > 0.05:
        half = (min(total_w * 0.32, 190 * S)) * bar_k
        d.rounded_rectangle([W * S / 2 - half, 244 * S, W * S / 2 + half, 252 * S], radius=int(4 * S), fill=ACCENT)


PHOTO_HEAD = 1.35  # a face from a photo is drawn this much bigger than a plain head, so it can be recognised
PROP_SIDE = 260    # an object model's card, on the design canvas


def _photo_head(img: Image.Image, d: ImageDraw.ImageDraw, head: Tuple[float, float], photo: Image.Image) -> None:
    """Put a round face cut from a model's photo over a figure's head, with the same ink outline."""
    r = HEAD * PHOTO_HEAD
    box = [int((head[0] - r) * S), int((head[1] - r) * S)]
    img.paste(photo, box, photo)
    d.ellipse([box[0], box[1], box[0] + photo.width, box[1] + photo.height], outline=INK, width=int(12 * FIG * S))


def _prop(img: Image.Image, d: ImageDraw.ImageDraw, cx: float, k: float, photo: Image.Image) -> None:
    """An object model as a framed card standing on the ground, popping in with k (0 to 1)."""
    if k <= 0.03:
        return
    side = int(photo.width * k)
    card = photo.resize((side, side), Image.LANCZOS)
    left, top = int(cx * S - side / 2), int((GROUND + 2) * S - side)
    img.paste(card, (left, top))
    d.rounded_rectangle([left, top, left + side, top + side], radius=int(14 * S * k), outline=INK, width=int(9 * S))


def _syllable_count(word: str) -> int:
    """Rough syllable count for lip-sync modulation across Latin and non-Latin scripts."""
    cleaned = re.sub(r"[^a-zA-Z]", "", word)
    if cleaned:
        groups = re.findall(r"[aeiouyAEIOUY]+", cleaned)
        count = len(groups)
        if cleaned.lower().endswith("e") and count > 1:
            count -= 1
        return max(1, min(count, 5))
    # Non-Latin scripts (Hindi, Japanese, Arabic, etc.): estimate ~1 syllable per 2-3 chars
    alnum = re.sub(r"\W+", "", word)
    return max(1, min((len(alnum) + 1) // 2, 5)) if alnum else 1


def _mouth_openness(t: float, speech_words: Optional[Sequence[Tuple[float, float, str]]]) -> float:
    """Return mouth openness in [0, 1] synchronized to actual spoken word intervals and syllables."""
    if speech_words is None:
        return 0.5 + 0.5 * sin(22 * t)
    for start, end, word in speech_words:
        if start <= t <= end:
            dur = max(end - start, 0.04)
            u = _clamp((t - start) / dur)
            syls = _syllable_count(word)
            env = math.sin(math.pi * u) ** 0.5
            pulse = abs(math.sin(math.pi * u * syls))
            return _clamp(0.22 + 0.78 * env * (0.35 + 0.65 * pulse))
    return 0.0


BG_LINE = (182, 172, 156)
BG_FILL = (242, 236, 224)
BG_SOFT = (228, 220, 204)
BG_NIGHT_SKY = (24, 30, 56)
_DARK_BACKGROUNDS = {"night", "space", "stage"}


def _is_dark_bg(bg: Optional[str]) -> bool:
    return (bg or "").strip().lower() in _DARK_BACKGROUNDS


def _draw_background(d: ImageDraw.ImageDraw, bg: Optional[str], t: float) -> None:
    """Draw a rich illustrated storybook comic backdrop + grounded floor plane behind the actors."""
    bg = (bg or "none").strip().lower()
    # Grounded warm floor plane below GROUND so the bottom of the 9:16 frame feels purposeful, never a dead void.
    if bg in _DARK_BACKGROUNDS:
        floor_col = (34, 42, 72) if bg != "stage" else (58, 36, 32)
        sky_col = (20, 26, 52) if bg == "space" else ((26, 34, 64) if bg == "night" else (42, 24, 28))
        d.rectangle([0, 0, W * S, GROUND * S], fill=sky_col)
        d.rectangle([0, GROUND * S, W * S, H * S], fill=floor_col)
    else:
        wall_tints = {
            "cafe": ((252, 245, 234), (236, 224, 206)),
            "office": ((243, 247, 251), (226, 231, 238)),
            "home": ((252, 247, 238), (238, 228, 210)),
            "park": ((226, 242, 252), (214, 234, 204)),
            "street": ((244, 240, 236), (224, 222, 218)),
            "school": ((249, 246, 236), (234, 228, 212)),
            "gym": ((242, 244, 246), (222, 226, 230)),
            "hospital": ((240, 249, 250), (222, 238, 240)),
            "kitchen": ((252, 248, 238), (236, 230, 216)),
            "beach": ((222, 244, 254), (246, 232, 198)),
            "mountains": ((230, 242, 252), (224, 232, 218)),
            "shop": ((252, 245, 236), (236, 228, 214)),
        }
        wall, floor = wall_tints.get(bg, (PAPER, (238, 233, 222)))
        d.rectangle([0, 0, W * S, GROUND * S], fill=wall)
        d.rectangle([0, GROUND * S, W * S, H * S], fill=floor)
        # Subtle warm floor texture stripes
        for fy in (GROUND + 165, GROUND + 340, GROUND + 510):
            d.line([(60 * S, fy * S), ((W - 60) * S, fy * S)], fill=(floor[0] - 10, floor[1] - 10, floor[2] - 10), width=int(3 * S))

    if bg == "none":
        return

    # Check permanently saved custom SVG backgrounds first
    from faceless_shorts import sketch_assets
    if sketch_assets.draw_svg_background(d, bg, W * S, GROUND * S):
        return
    lw = int(5 * S)
    thin = int(3 * S)

    def rect(x0, y0, x1, y1, fill=BG_FILL, outline=BG_LINE, r=0):
        box = [x0 * S, y0 * S, x1 * S, y1 * S]
        if r > 0:
            d.rounded_rectangle(box, radius=int(r * S), fill=fill, outline=outline, width=lw)
        else:
            d.rectangle(box, fill=fill, outline=outline, width=lw)

    def ln(x0, y0, x1, y1, col=BG_LINE, width=lw):
        d.line([(x0 * S, y0 * S), (x1 * S, y1 * S)], fill=col, width=width)

    def circ(cx, cy, r, fill=BG_FILL, outline=BG_LINE):
        d.ellipse([(cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S], fill=fill, outline=outline, width=lw)

    if bg == "office":
        # Daylight window with blue sky & clouds + sleek wall clock + distant desk + potted plant
        rect(70, 320, 390, 680, fill=(220, 238, 252), outline=(156, 170, 186), r=10)
        for y in range(365, 670, 48):
            ln(78, y, 382, y, col=(196, 214, 230), width=thin)
        circ(860, 410, 56, fill=PAPER, outline=(150, 162, 176))
        ln(860, 410, 860, 374, col=(120, 132, 148), width=lw)
        ln(860, 410, 892, 418, col=ACCENT, width=lw)
        # Subtle corkboard in middle-right
        rect(480, 380, 720, 540, fill=(238, 222, 198), outline=(186, 166, 138), r=8)
        rect(510, 410, 580, 470, fill=(252, 246, 200), outline=(196, 186, 140), r=4)
        rect(610, 425, 690, 495, fill=(214, 236, 248), outline=(160, 186, 204), r=4)
        # Baseboard
        rect(0, GROUND - 38, W, GROUND, fill=(212, 218, 226), outline=(176, 184, 194))
    elif bg == "home":
        # Warm sunlit window + framed landscape painting + bookshelf + wainscoting
        rect(0, GROUND - 260, W, GROUND, fill=(244, 234, 218), outline=(210, 196, 174))
        rect(90, 340, 360, 670, fill=(224, 242, 252), outline=(168, 152, 132), r=10)
        ln(225, 340, 225, 670, col=(168, 152, 132))
        ln(90, 505, 360, 505, col=(168, 152, 132))
        rect(460, 400, 640, 550, fill=(248, 242, 228), outline=(162, 140, 116), r=8)
        d.polygon([(485 * S, 530 * S), (545 * S, 455 * S), (615 * S, 530 * S)], fill=(182, 208, 180), outline=(146, 170, 144))
        rect(770, 540, 995, GROUND, fill=(224, 204, 178), outline=(166, 144, 118), r=8)
        for y in (690, 840, 990, 1130):
            ln(770, y, 995, y, col=(166, 144, 118))
    elif bg == "cafe":
        # Warm glowing pendant lamps + dark chalkboard menu + terracotta brick wainscoting + wooden counter
        rect(0, GROUND - 260, W, GROUND, fill=(232, 210, 186), outline=(194, 166, 138))
        for lx in (230, 540, 850):
            ln(lx, 260, lx, 395, col=(148, 130, 114), width=thin)
            # Soft warm glow halo under lamp
            circ(lx, 460, 74, fill=(254, 242, 210), outline=(254, 242, 210))
            d.polygon([((lx - 46) * S, 445 * S), (lx * S, 390 * S), ((lx + 46) * S, 445 * S)], fill=(214, 120, 92), outline=(148, 92, 74))
        rect(300, 490, 780, 700, fill=(68, 78, 74), outline=(156, 130, 102), r=12)
        for y in (550, 600, 650):
            ln(350, y, 640, y, col=(220, 224, 216), width=thin)
            circ(710, y, 10, fill=(236, 198, 120), outline=(236, 198, 120))
    elif bg == "park":
        # Warm golden sun, fluffy clouds, lush sage-green rolling hills, leafy trees
        circ(880, 350, 64, fill=(254, 226, 138), outline=(232, 188, 86))
        drift = (t * 14) % 140
        for cx, cy in ((200 + drift, 400), (610 - drift * 0.5, 365)):
            circ(cx, cy, 44, fill=PAPER, outline=(196, 214, 228))
            circ(cx + 38, cy + 8, 34, fill=PAPER, outline=(196, 214, 228))
            circ(cx - 34, cy + 10, 32, fill=PAPER, outline=(196, 214, 228))
        d.pieslice([-180 * S, 960 * S, 760 * S, 1620 * S], 180, 360, fill=(192, 222, 178), outline=(148, 184, 134), width=lw)
        d.pieslice([400 * S, 930 * S, 1280 * S, 1620 * S], 180, 360, fill=(176, 212, 162), outline=(136, 176, 122), width=lw)
        for tx in (130, 950):
            ln(tx, 930, tx, GROUND, col=(144, 114, 88), width=int(14 * S))
            circ(tx, 855, 76, fill=(158, 200, 146), outline=(120, 162, 108))
    elif bg == "street":
        # Pastel city skyline + streetlamp glow
        buildings = [
            (40, 560, 220, (226, 232, 240)),
            (220, 430, 410, (238, 226, 216)),
            (410, 610, 590, (224, 236, 232)),
            (590, 480, 780, (238, 232, 218)),
            (780, 580, 1040, (228, 226, 238)),
        ]
        for bx0, by0, bx1, bcol in buildings:
            rect(bx0, by0, bx1, GROUND, fill=bcol, outline=(172, 170, 166))
            for wy in range(by0 + 50, GROUND - 100, 82):
                for wx in range(bx0 + 28, bx1 - 38, 56):
                    rect(wx, wy, wx + 28, wy + 40, fill=(252, 249, 238), outline=(188, 184, 176))
        ln(955, 620, 955, GROUND, col=(120, 124, 132), width=int(9 * S))
        ln(885, 620, 955, 620, col=(120, 124, 132), width=int(7 * S))
        circ(885, 640, 22, fill=(254, 236, 170), outline=(224, 192, 104))
    elif bg == "school":
        # Classic green chalkboard with chalk doodles + wooden frame
        rect(100, 350, 980, 810, fill=(76, 114, 92), outline=(168, 132, 92), r=14)
        ln(170, 455, 480, 455, col=(226, 234, 226), width=thin)
        ln(170, 520, 400, 520, col=(226, 234, 226), width=thin)
        circ(770, 560, 66, fill=(76, 114, 92), outline=(226, 234, 226))
        ln(100, 822, 980, 822, col=(168, 132, 92), width=int(10 * S))
    elif bg == "stage":
        # Rich crimson theater curtains + warm golden spotlight cones
        d.polygon([(220 * S, 240 * S), (420 * S, 240 * S), (740 * S, GROUND * S), (120 * S, GROUND * S)], fill=(68, 52, 46))
        d.polygon([(660 * S, 240 * S), (860 * S, 240 * S), (960 * S, GROUND * S), (340 * S, GROUND * S)], fill=(68, 52, 46))
        d.polygon([(0, 240 * S), (190 * S, 240 * S), (110 * S, GROUND * S), (0, GROUND * S)], fill=(128, 36, 42), outline=(88, 22, 28))
        d.polygon([(W * S, 240 * S), ((W - 190) * S, 240 * S), ((W - 110) * S, GROUND * S), (W * S, GROUND * S)], fill=(128, 36, 42), outline=(88, 22, 28))
    elif bg == "gym":
        rect(160, 400, 920, 1080, fill=(228, 236, 242), outline=(166, 176, 186), r=12)
        ln(210, 440, 330, 560, col=PAPER, width=int(6 * S))
        ln(260, 440, 355, 535, col=PAPER, width=int(4 * S))
        ln(130, 330, 950, 330, col=(132, 140, 150), width=int(10 * S))
    elif bg == "hospital":
        circ(540, 450, 74, fill=PAPER, outline=(154, 198, 204))
        rect(520, 402, 560, 498, fill=(224, 96, 90), outline=(224, 96, 90))
        rect(492, 430, 588, 470, fill=(224, 96, 90), outline=(224, 96, 90))
        rect(110, 570, 330, 840, fill=PAPER, outline=(158, 192, 198), r=10)
        for y in (630, 690, 750, 810):
            ln(140, y, 300, y, col=(184, 212, 216), width=thin)
        ln(770, 310, 1010, 310, col=(148, 184, 190))
        for cx in range(795, 1005, 48):
            ln(cx, 310, cx, GROUND, col=(198, 224, 228), width=thin)
    elif bg == "kitchen":
        rect(90, 330, 990, 510, fill=(244, 234, 214), outline=(182, 166, 142), r=8)
        ln(390, 330, 390, 510, col=(182, 166, 142))
        ln(690, 330, 690, 510, col=(182, 166, 142))
        ln(110, 650, 970, 650, col=(176, 156, 130), width=int(8 * S))
        rect(0, GROUND - 250, W, GROUND, fill=(238, 226, 206), outline=(190, 174, 150))
    elif bg == "night":
        # Rich deep twilight indigo + glowing crescent moon + twinkling stars + hills
        circ(860, 370, 58, fill=(254, 242, 192), outline=(254, 242, 192))
        circ(886, 358, 50, fill=(26, 34, 64), outline=(26, 34, 64))
        for sx, sy in ((150, 330), (310, 405), (490, 315), (650, 385), (235, 520), (740, 495), (420, 470)):
            r = 6 + 3 * sin(4 * t + sx)
            ln(sx - r, sy, sx + r, sy, col=(244, 242, 226), width=int(3 * S))
            ln(sx, sy - r, sx, sy + r, col=(244, 242, 226), width=int(3 * S))
        d.pieslice([-120 * S, 1000 * S, 760 * S, 1560 * S], 180, 360, fill=(34, 44, 78), outline=(48, 60, 98), width=lw)
        d.pieslice([420 * S, 960 * S, 1260 * S, 1560 * S], 180, 360, fill=(38, 50, 86), outline=(54, 68, 108), width=lw)
    elif bg == "beach":
        circ(860, 360, 64, fill=(254, 222, 128), outline=(234, 184, 76))
        d.rectangle([0, 920 * S, W * S, GROUND * S], fill=(176, 222, 244))
        for wy in (980, 1060):
            for wx in range(80, W - 120, 130):
                d.arc([wx * S, wy * S, (wx + 90) * S, (wy + 34) * S], 0, 180, fill=PAPER, width=thin)
        ln(140, 720, 185, GROUND, col=(156, 122, 86), width=int(14 * S))
        for ang in (-150, -115, -65, -25):
            a = math.radians(ang)
            ln(140, 720, 140 + math.cos(a) * 145, 720 + math.sin(a) * 95, col=(112, 168, 108), width=int(9 * S))
    elif bg == "mountains":
        circ(860, 355, 58, fill=(254, 228, 148), outline=(232, 192, 94))
        d.polygon([(20 * S, GROUND * S), (330 * S, 520 * S), (650 * S, GROUND * S)], fill=(198, 212, 224), outline=(156, 174, 190))
        d.polygon([(430 * S, GROUND * S), (760 * S, 460 * S), (1060 * S, GROUND * S)], fill=(182, 198, 214), outline=(144, 162, 180))
        d.polygon([(210 * S, GROUND * S), (540 * S, 660 * S), (870 * S, GROUND * S)], fill=(210, 222, 232), outline=(168, 184, 198))
    elif bg == "space":
        # Rich deep cosmos with soft nebula glow, golden Saturn, and twinkling stars
        circ(740, 540, 180, fill=(34, 42, 84), outline=(34, 42, 84))
        circ(220, 430, 62, fill=(238, 196, 124), outline=(196, 152, 86))
        d.arc([104 * S, 405 * S, 336 * S, 462 * S], 0, 360, fill=(248, 226, 176), width=int(6 * S))
        circ(860, 395, 42, fill=(142, 184, 234), outline=(112, 154, 206))
        for sx, sy in ((120, 315), (380, 345), (540, 415), (690, 310), (940, 520), (460, 560), (780, 610), (160, 640), (910, 720)):
            r = 4 + 2 * sin(5 * t + sx)
            circ(sx, sy, r, fill=(248, 248, 255), outline=(248, 248, 255))
    elif bg == "shop":
        rect(80, 420, 1000, GROUND, fill=(248, 240, 224), outline=(176, 158, 134), r=10)
        # Red-and-cream striped storefront awning
        for idx_s, sx in enumerate(range(60, 960, 96)):
            col_a = (224, 98, 84) if idx_s % 2 == 0 else (252, 247, 236)
            rect(sx, 330, sx + 96, 430, fill=col_a, outline=(168, 110, 96))
        rect(140, 510, 520, 950, fill=(224, 242, 252), outline=(162, 178, 190), r=8)
        rect(620, 550, 860, 670, fill=(252, 247, 236), outline=(172, 148, 122), r=10)
        ln(740, 480, 740, 550, col=(162, 144, 120), width=thin)


def _draw_name_pill(d: ImageDraw.ImageDraw, cx: float, name: str, active: bool, accent: Tuple[int, int, int]) -> None:
    """Subtle label under an actor's feet so multi-actor scenes are immediately clear."""
    if not name:
        return
    script = _detect_script(name)
    font = _font(int(34 * S), script)
    tw = font.getlength(name)
    pad_x, pad_y = 22 * S, 10 * S
    cy = (GROUND + 62) * S
    x0, x1 = cx * S - tw / 2 - pad_x, cx * S + tw / 2 + pad_x
    y0, y1 = cy - 22 * S - pad_y / 2, cy + 22 * S + pad_y / 2
    fill = accent if active else PAPER
    txt_col = PAPER if active else INK
    d.rounded_rectangle([x0, y0, x1, y1], radius=int(24 * S), fill=fill, outline=accent if active else INK, width=int(5 * S))
    d.text((cx * S, cy), name, font=font, fill=txt_col, anchor="mm")


_FLOATING_PROPS = {"sun", "cloud", "moon", "star", "bulb", "clock", "heart", "broken_heart", "chart", "airplane", "rocket", "music_note", "warning", "ghost", "target"}
_TABLETOP_PROPS = {"cup", "laptop", "book", "phone", "tablet", "pizza", "cake", "plate", "apple", "bottle", "camera", "piggy_bank", "envelope", "clipboard", "gift", "trophy", "money", "globe"}


def _draw_scene_svg_props(
    d: ImageDraw.ImageDraw,
    objects: Sequence[str],
    t: float,
    start: float,
    actor_xs: Sequence[float],
    dark_bg: bool = False,
) -> None:
    """Compose up to 4 reusable code-drawn SVG objects cleanly into open zones (ZERO overlap with actors or bubbles)."""
    if not objects:
        return
    from faceless_shorts import sketch_assets

    shadow_col = (14, 18, 36) if dark_bg else (210, 200, 184)
    # Candidate ground X positions sorted by maximum clearance from all actors
    candidates = [115.0, 965.0, 540.0, 340.0, 740.0]

    def clearance(cx: float) -> float:
        return min((abs(cx - ax) for ax in actor_xs), default=999.0)

    open_ground_xs = sorted([c for c in candidates if clearance(c) >= 175.0], key=clearance, reverse=True)
    # Upper-corner comic callout slots (above speech bubbles at y=365, never colliding with heads or bubbles!)
    sky_slots = [(128.0, 365.0), (952.0, 365.0), (540.0, 355.0), (330.0, 365.0)]
    g_idx, s_idx = 0, 0
    fg_idx = 0
    fg_xs = [200.0, 880.0, 540.0]

    for i, obj_name in enumerate(objects[:4]):
        k = _pop((t - start - i * 0.12) / 0.35)
        if k <= 0.03:
            continue
        canon = sketch_assets.canonical_prop_name(obj_name)
        if canon in _FLOATING_PROPS:
            cx, cy = sky_slots[s_idx % len(sky_slots)]
            s_idx += 1
            r = 82.0 * k
            # Crisp comic callout badge with soft shadow so floating props always pop cleanly
            d.ellipse([(cx - r + 6) * S, (cy - r + 6) * S, (cx + r + 6) * S, (cy + r + 6) * S], fill=shadow_col)
            d.ellipse([(cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S], fill=PAPER, outline=ACCENT if s_idx == 1 else INK, width=int(6 * S))
            sketch_assets.draw_svg_prop(d, obj_name, cx * S, cy * S, (124.0 * k) * S, ink=INK, accent=ACCENT, paper=PAPER)
        elif g_idx < len(open_ground_xs):
            cx = open_ground_xs[g_idx]
            g_idx += 1
            size = 178.0 * k
            if canon in _TABLETOP_PROPS:
                tw, th = 84.0 * k, 118.0 * k
                ty = GROUND - th
                d.ellipse([(cx - tw * 0.9) * S, (GROUND - 4) * S, (cx + tw * 0.9) * S, (GROUND + 14) * S], fill=shadow_col)
                d.rounded_rectangle([(cx - tw) * S, (ty - 6) * S, (cx + tw) * S, (ty + 10) * S], radius=int(5 * S), fill=(214, 186, 148), outline=INK, width=int(5 * S))
                d.line([((cx - tw * 0.72) * S, (ty + 10) * S), ((cx - tw * 0.72) * S, GROUND * S)], fill=INK, width=int(6 * S))
                d.line([((cx + tw * 0.72) * S, (ty + 10) * S), ((cx + tw * 0.72) * S, GROUND * S)], fill=INK, width=int(6 * S))
                cy = ty - (size * 0.43)
                sketch_assets.draw_svg_prop(d, obj_name, cx * S, cy * S, (size * 0.84) * S, ink=INK, accent=ACCENT, paper=PAPER)
            else:
                d.ellipse([(cx - 68 * k) * S, (GROUND - 4) * S, (cx + 68 * k) * S, (GROUND + 14) * S], fill=shadow_col)
                cy = GROUND - (size * 0.48)
                sketch_assets.draw_svg_prop(d, obj_name, cx * S, cy * S, size * S, ink=INK, accent=ACCENT, paper=PAPER)
        else:
            # Stage ground is full (3-4 actors): place cleanly as a foreground comic prop card below name pills!
            cx = fg_xs[fg_idx % len(fg_xs)]
            fg_idx += 1
            cy = GROUND + 225.0
            r = 84.0 * k
            d.rounded_rectangle([(cx - r + 6) * S, (cy - r + 6) * S, (cx + r + 6) * S, (cy + r + 6) * S], radius=int(24 * S), fill=shadow_col)
            d.rounded_rectangle([(cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S], radius=int(24 * S), fill=PAPER, outline=INK, width=int(6 * S))
            sketch_assets.draw_svg_prop(d, obj_name, cx * S, cy * S, (132.0 * k) * S, ink=INK, accent=ACCENT, paper=PAPER)


def _apply_camera(
    img: Image.Image,
    t: float,
    duration: float,
    focus_x: float = W / 2,
    shake: float = 0.0,
) -> Image.Image:
    """Apply subtle cinematic camera push-in (1.00x -> 1.045x) biased toward active speaker + optional impact shake."""
    prog = _clamp(t / max(duration, 0.5))
    zoom = 1.0 + 0.045 * _smooth(prog)
    if zoom <= 1.001 and shake <= 0.01:
        return img
    cw, ch = img.size
    crop_w = cw / zoom
    crop_h = ch / zoom
    # Bias camera center gently toward focus_x
    target_cx = cw * 0.5 + ((focus_x * S) - cw * 0.5) * 0.22 * _smooth(prog)
    target_cy = ch * 0.48
    if shake > 0.01:
        target_cx += math.sin(58 * t) * shake * S
        target_cy += math.cos(67 * t) * shake * 0.6 * S
    left = max(0.0, min(cw - crop_w, target_cx - crop_w / 2.0))
    top = max(0.0, min(ch - crop_h, target_cy - crop_h / 2.0))
    cropped = img.crop((left, top, left + crop_w, top + crop_h))
    return cropped.resize((cw, ch), Image.BILINEAR)


# Auto-spaced horizontal positions and default facing for 1..4 actors on the 1080px stage.
_ACTOR_LAYOUTS: Dict[int, Tuple[Tuple[float, int], ...]] = {
    1: ((W / 2, 1),),
    2: ((315.0, 1), (765.0, -1)),
    3: ((215.0, 1), (540.0, 1), (865.0, -1)),
    4: ((155.0, 1), (410.0, 1), (670.0, -1), (925.0, -1)),
}
_ACTOR_ACCENTS: Tuple[Tuple[int, int, int], ...] = (
    (226, 62, 52),   # coral red
    (36, 126, 184),  # cobalt blue
    (44, 152, 108),  # emerald green
    (168, 92, 196),  # violet
)


# Physical prop placement tiers so impossible staging (e.g. wolf holding a car) never happens.
GROUNDED_PROPS = frozenset({
    "car", "truck", "bus", "scooter", "bicycle", "bike", "tree", "house", "home",
    "building", "table", "desk", "chair", "bed", "sofa", "couch", "campfire", "fire",
    "bridge", "fence", "well", "hut", "tent", "throne", "cart", "barrel", "chest",
    "rocket", "boat", "ship", "train", "plane", "bench", "door", "window", "mountain",
    "shop", "stall", "counter", "tv", "monitor", "whiteboard", "chalkboard",
})


def _resolve_trigger_time(
    trigger_word: Optional[str],
    prop_slug: Optional[str],
    speech_words: Optional[Sequence[Tuple[float, float, str]]],
    duration: float,
    default_t: float,
) -> float:
    """Find the exact timestamp when `trigger_word` (or `prop_slug`) is spoken so props & reactions sync to narration."""
    if not speech_words:
        return default_t
    targets = []
    if trigger_word:
        targets.append(re.sub(r"[^a-z0-9]", "", trigger_word.lower()))
    if prop_slug:
        targets.append(re.sub(r"[^a-z0-9]", "", prop_slug.replace("_", "").lower()))
    targets = [tw for tw in targets if len(tw) >= 2]
    if not targets:
        return default_t
    for w_start, _w_end, raw_w in speech_words:
        clean = re.sub(r"[^a-z0-9]", "", raw_w.lower())
        if not clean:
            continue
        if any(clean == tw or clean.startswith(tw) or tw.startswith(clean) for tw in targets):
            return max(0.05, min(max(0.2, duration - 0.35), float(w_start) - 0.08))
    return default_t


def _draw_callout_bubble(
    d: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    k: float,
    prop_slug: str,
    head: Tuple[float, float],
    accent: Tuple[int, int, int],
    dark_bg: bool = False,
) -> None:
    """Draw a comic thought/callout cloud above an actor containing an SVG prop icon (great for things being talked about)."""
    if k <= 0.03:
        return
    from faceless_shorts import sketch_assets

    rx = 94.0 * k
    ry = 76.0 * k
    bx = max(rx + 28.0, min(W - rx - 28.0, cx))
    by = max(ry + 110.0, cy)
    outline = (232, 238, 252) if dark_bg else INK
    fill = (28, 34, 58) if dark_bg else (255, 253, 248)

    # Trailing thought dots from head to cloud
    for i, frac in enumerate((0.28, 0.56)):
        tx = head[0] + (bx - head[0]) * frac
        ty = (head[1] - 48) + ((by + ry * 0.72) - (head[1] - 48)) * frac
        tr = (7.0 + i * 4.5) * k
        d.ellipse([(tx - tr) * S, (ty - tr) * S, (tx + tr) * S, (ty + tr) * S], fill=fill, outline=outline, width=max(2, int(4 * S)))

    # Soft cloud body
    d.rounded_rectangle(
        [(bx - rx) * S, (by - ry) * S, (bx + rx) * S, (by + ry) * S],
        radius=int(38 * k * S),
        fill=fill,
        outline=accent,
        width=max(3, int(6 * S)),
    )
    sketch_assets.draw_svg_prop(
        d, prop_slug, bx * S, by * S, 118.0 * k * S,
        ink=outline, accent=accent, paper=fill,
    )


def _draw_multi_actor_frame(
    img: Image.Image,
    d: ImageDraw.ImageDraw,
    t: float,
    plan: Dict,
    duration: float,
    walk_in: bool,
    cast: Dict[str, Optional[Image.Image]],
    speaking: Optional[str],
    speech_words: Optional[Sequence[Tuple[float, float, str]]],
    speaker_name: Optional[str],
) -> Image.Image:
    """Render a 1..4 actor stickman scene using Stickman Models + reusable SVG props/accessories."""
    from faceless_shorts import sketch_assets

    actors = plan["actors"][:4]
    n = len(actors)
    layout = _ACTOR_LAYOUTS[n]
    crowd_scale = 1.0 if n <= 2 else (0.86 if n == 3 else 0.76)

    arrive = min(1.0, 0.25 * duration) if walk_in else 0.0
    start = arrive + 0.12
    blend = _smooth((t - start) / 0.35)
    breathe = 2.5 * sin(2.4 * t)

    dark_bg = _is_dark_bg(plan.get("background"))
    _draw_background(d, plan.get("background"), t)
    ground_col = (196, 204, 230) if dark_bg else INK
    d.line([(60 * S, (GROUND + 6) * S), ((W - 60) * S, (GROUND + 6) * S)], fill=ground_col, width=int(7 * S))

    # Determine which actor index is currently speaking (by speaker_name, or speaking="main"/"other").
    active_idx = -1
    sp_norm = (speaker_name or "").strip().lower()
    if sp_norm:
        for idx, ac in enumerate(actors):
            if ac["name"].strip().lower() == sp_norm or (ac.get("model") or "").strip().lower() == sp_norm:
                active_idx = idx
                break
    if active_idx < 0 and speaking:
        if speaking == "main":
            active_idx = 0
        elif speaking == "other" and n > 1:
            active_idx = 1

    talk_pulse = _mouth_openness(t, speech_words) if (active_idx >= 0 or speaking) else 0.0

    # Scene-level SVG props first (collision-free placement, synced to narration when mentioned)
    scene_objs = list(plan.get("objects") or [])
    if scene_objs:
        obj_start = _resolve_trigger_time(plan.get("trigger_word"), scene_objs[0], speech_words, duration, start)
        _draw_scene_svg_props(d, scene_objs, t, obj_start, [pos[0] for pos in layout], dark_bg=dark_bg)

    for idx, ac in enumerate(actors):
        base_x, default_facing = layout[idx]
        # Face toward the active speaker if another actor is talking
        if active_idx >= 0 and active_idx != idx:
            facing = 1 if layout[active_idx][0] >= base_x else -1
        else:
            facing = default_facing

        # Resolve from unified my_models library first (falling back to legacy sketch_assets stick models)
        from faceless_shorts import my_models
        um = my_models.get(ac.get("model") or ac["name"])
        sm = None if um else sketch_assets.get_stick_model(ac.get("model") or ac["name"])

        if um:
            u_stick = um.stick or {}
            char_variant = ac.get("character") or u_stick.get("character") or _MODEL_KIND_TO_CHARACTER.get(um.kind, "default")
            model_scale = float(u_stick.get("scale", 1.0)) * crowd_scale
            default_acc = sketch_assets.hex_to_rgb(u_stick.get("accent_color", ""), _ACTOR_ACCENTS[idx % len(_ACTOR_ACCENTS)])
            saved_accessories = list(u_stick.get("accessories") or [])
        elif sm:
            char_variant = ac.get("character") or sm.character
            model_scale = sm.scale * crowd_scale
            default_acc = sketch_assets.hex_to_rgb(sm.accent_color, _ACTOR_ACCENTS[idx % len(_ACTOR_ACCENTS)])
            saved_accessories = list(sm.accessories or [])
        else:
            name_arch = sketch_assets.get_custom_character(ac["name"])
            char_variant = ac.get("character") or (name_arch["id"] if name_arch else "default")
            model_scale = float(name_arch.get("scale", 1.0)) * crowd_scale if name_arch and not ac.get("character") else crowd_scale
            default_acc = (
                sketch_assets.hex_to_rgb(name_arch.get("accent_color", ""), _ACTOR_ACCENTS[idx % len(_ACTOR_ACCENTS)])
                if name_arch
                else _ACTOR_ACCENTS[idx % len(_ACTOR_ACCENTS)]
            )
            saved_accessories = []

        if char_variant not in CHARACTERS and not sketch_assets.get_custom_character(char_variant):
            char_variant = "default"
        char_arch = sketch_assets.get_custom_character(char_variant) if char_variant not in CHARACTERS else None
        is_creature_rig = bool(char_arch and char_arch.get("rig") in ("quadruped", "winged", "prop_actor"))
        can_hold_in_hand = (not is_creature_rig) or bool(char_arch and char_arch.get("has_arms"))
        accent = (
            sketch_assets.hex_to_rgb(ac["accent_color"], default_acc)
            if ac.get("accent_color")
            else default_acc
        )
        accessories = list(dict.fromkeys(saved_accessories + (ac.get("accessories") or [])))

        # Word-synced beat transition: switch from setup action -> reaction at the trigger word timestamp!
        beat_t = _resolve_trigger_time(
            ac.get("trigger_word") or plan.get("trigger_word"),
            ac.get("prop") or plan.get("callout"),
            speech_words,
            duration,
            max(start + 0.2, duration * 0.45) if ac.get("reaction") else start,
        )
        base_act = ac["action"] if ac["action"] in ACTIONS else "stand"
        reaction_act = ac.get("reaction") if ac.get("reaction") in ACTIONS else None
        in_reaction = bool(reaction_act and t >= beat_t)
        act = reaction_act if in_reaction else base_act

        # Resolve physical prop placement tier (never glue a car/tree or creature prop to a hand!)
        raw_prop = ac.get("prop")
        prop_canon = sketch_assets.canonical_prop_name(raw_prop) if raw_prop else ""
        prop_mode = ac.get("prop_mode")
        if raw_prop and not prop_mode:
            if prop_canon in GROUNDED_PROPS:
                prop_mode = "ground"
            elif not can_hold_in_hand:
                prop_mode = "ground"
            else:
                prop_mode = "held"
        elif raw_prop and prop_mode == "held":
            if prop_canon in GROUNDED_PROPS or not can_hold_in_hand:
                prop_mode = "ground"

        if idx == 0 and t < arrive:
            k = t / arrive
            pose = ACTIONS["walk"](t)
            x = -120.0 + (base_x + 120.0) * (1 - (1 - k) ** 2)
        else:
            phase = 1.0 if idx % 2 == 0 else -1.0
            act_t = max(t - (beat_t if in_reaction else start), 0.0)
            base_pose = ACTIONS[act](act_t)
            if raw_prop and prop_mode == "held" and act == "stand":
                # Naturally lift the near arm so a biped character visibly holds the handheld prop
                base_pose = {**base_pose, "shR": 34.0, "elR": 68.0 + 4.0 * sin(3 * t)}
            if in_reaction:
                prev_pose = ACTIONS[base_act](max(beat_t - start, 0.0))
                pose = _mix(prev_pose, base_pose, _smooth((t - beat_t) / 0.25))
            else:
                pose = _mix(_p(dy=breathe * phase), base_pose, blend)
            x = base_x

        photo_head = cast.get(ac["name"].lower()) or (cast.get("main") if idx == 0 else (cast.get("other") if idx == 1 else None))
        is_talking = idx == active_idx and (speech_words is not None or t >= arrive)
        parts = _figure(
            d, x, pose, facing,
            _FACES.get(act, "neutral") if blend > 0.5 else "neutral",
            character=char_variant,
            has_photo_head=photo_head is not None,
            talking=talk_pulse if is_talking else 0.0,
            scale=model_scale,
            accent=accent,
            accessories=accessories,
            t=t,
            dark_bg=dark_bg,
        )
        if photo_head is not None:
            _photo_head(img, d, parts["head"], photo_head)
        if blend > 0.5:
            _action_extras(d, act, parts, facing, max(t - (beat_t if in_reaction else start), 0.0))

        # Render actor prop according to physical rules: held (biped small items), grounded (large/creature items), or callout cloud
        if raw_prop:
            prop_trigger = _resolve_trigger_time(ac.get("trigger_word") or plan.get("trigger_word"), raw_prop, speech_words, duration, start + 0.08)
            kp = _pop((t - prop_trigger) / 0.30)
            if kp > 0.03:
                if prop_mode == "callout":
                    _draw_callout_bubble(
                        d, x + facing * 32, parts["head"][1] - 215.0 * crowd_scale,
                        kp, raw_prop, parts["head"], accent, dark_bg=dark_bg,
                    )
                elif prop_mode == "ground":
                    # Grounded cleanly on GROUND beside the actor with generous clearance (never overlapping paws!)
                    is_large = prop_canon in GROUNDED_PROPS
                    prop_sz = (240.0 if is_large else 118.0) * crowd_scale * kp
                    base_clearance = (295.0 if is_creature_rig else 225.0) if is_large else (185.0 if is_creature_rig else 135.0)
                    offset_x = base_clearance * crowd_scale
                    px = max(140.0, min(W - 140.0, x + facing * offset_x))
                    py = GROUND - prop_sz * (0.34 if is_large else 0.44)
                    sh_col = (14, 18, 38) if dark_bg else (188, 178, 162)
                    d.ellipse(
                        [(px - prop_sz * 0.36) * S, (GROUND - 5) * S, (px + prop_sz * 0.36) * S, (GROUND + 10) * S],
                        fill=sh_col,
                    )
                    sketch_assets.draw_svg_prop(
                        d, raw_prop, px * S, py * S, prop_sz * S,
                        ink=(235, 240, 252) if dark_bg else INK, accent=accent, paper=PAPER, flip_x=(facing < 0),
                    )
                else:
                    hx, hy = parts["R"]
                    sketch_assets.draw_svg_prop(
                        d, raw_prop, (hx + facing * 34 * model_scale) * S, (hy - 22 * model_scale) * S,
                        138.0 * model_scale * kp * S, ink=INK, accent=accent, paper=PAPER, flip_x=(facing < 0),
                    )

        # Scene-level callout icon above active speaker when specified
        if plan.get("callout") and idx == (active_idx if active_idx >= 0 else 0) and not (raw_prop and prop_mode == "callout"):
            kc = _pop((t - beat_t) / 0.32)
            _draw_callout_bubble(
                d, x + facing * 32, parts["head"][1] - 215.0 * crowd_scale,
                kc, plan["callout"], parts["head"], accent, dark_bg=dark_bg,
            )

        active_bubble = ac.get("reaction_bubble") if (in_reaction and ac.get("reaction_bubble")) else ac.get("bubble")
        if active_bubble:
            b_start = beat_t if (in_reaction and ac.get("reaction_bubble")) else (start + 0.25)
            kb = _pop((t - b_start) / 0.32)
            bx = max(160.0, min(W - 160.0, x + facing * 28))
            head_clear = 205.0 if char_variant in ("robot", "chef") else 185.0
            _bubble(d, bx, parts["head"][1] - head_clear * crowd_scale, kb, active_bubble, parts["head"], act in _THOUGHT, accent if idx == active_idx else INK)

        if n > 1 and ac.get("name"):
            _draw_name_pill(d, x, ac["name"], active=(idx == active_idx), accent=accent)

    if plan.get("headline"):
        _headline(d, plan["headline"], t, start + 0.35, dark_bg=dark_bg)

    focus_x = layout[active_idx][0] if active_idx >= 0 else W / 2
    active_act = actors[active_idx]["action"] if active_idx >= 0 else actors[0]["action"]
    impact_shake = 7.0 * max(0.0, 1.0 - (t - start) / 0.45) if (active_act in ("shock", "angry", "punch") and t >= start) else 0.0
    return _apply_camera(img, t, duration, focus_x=focus_x, shake=impact_shake)


def draw_frame(t: float, plan: Dict[str, Optional[str]], duration: float, walk_in: bool = False,
               cast: Optional[Dict[str, Optional[Image.Image]]] = None,
               speaking: Optional[str] = None,
               speech_words: Optional[Sequence[Tuple[float, float, str]]] = None,
               speaker_name: Optional[str] = None) -> Image.Image:
    """One frame of a scene, t seconds in, on the supersampled design canvas. *cast* (from your models):
    "main" and "other" are round faces for the two figures, "prop" an object's square photo."""
    cast = cast or {}
    img = Image.new("RGB", (W * S, H * S), PAPER)
    d = ImageDraw.Draw(img)

    if plan.get("actors"):
        return _draw_multi_actor_frame(img, d, t, plan, duration, walk_in, cast, speaking, speech_words, speaker_name)

    action, other = plan["action"], plan["other"]

    # Timeline: (walk in) -> the second figure acts -> the main figure acts and holds to the end.
    arrive = min(1.3, 0.3 * duration) if walk_in else 0.0
    first = arrive + 0.15
    main_start = first + 0.45 * max(duration - first, 0.0) if other else first
    blend = _smooth((t - main_start) / 0.35)

    dark_bg = _is_dark_bg(plan.get("background"))
    _draw_background(d, plan.get("background"), t)
    ground_col = (196, 204, 230) if dark_bg else INK
    d.line([(80 * S, (GROUND + 6) * S), ((W - 80) * S, (GROUND + 6) * S)], fill=ground_col, width=int(7 * S))
    if action in _MOVING and blend > 0:  # ground marks sliding back under a figure striding on the spot
        for i in range(6):
            mx = (i * 230 - _MOVING[action] * (t - main_start)) % (W + 230) - 115
            d.line([(mx * S, (GROUND + 52) * S), ((mx + 70) * S, (GROUND + 52) * S)], fill=ground_col, width=int(7 * S))

    breathe = 2.5 * sin(2.4 * t)
    main_x = 330 if other else W / 2
    if plan.get("objects"):
        _draw_scene_svg_props(d, plan["objects"], t, first, [main_x, 790] if other else [main_x], dark_bg=dark_bg)
    if cast.get("prop") is not None:
        _prop(img, d, W / 2 + 20 if other else 860, _pop((t - first - 0.1) / 0.4), cast["prop"])
    if t < arrive:
        k = t / arrive
        pose, x = ACTIONS["walk"](t), -150 + (main_x + 150) * (1 - (1 - k) ** 2)
    else:
        pose, x = _mix(_p(dy=breathe), ACTIONS[action](max(t - main_start, 0.0)), blend), main_x
    main_char = plan.get("character") or "default"
    other_char = plan.get("other_character") or "default"
    talk_pulse = _mouth_openness(t, speech_words) if speaking else 0.0
    main = _figure(
        d, x, pose, 1,
        _FACES.get(action, "neutral") if blend > 0.5 else "neutral",
        character=main_char,
        has_photo_head=cast.get("main") is not None,
        talking=talk_pulse if speaking == "main" and (speech_words is not None or t >= arrive) else 0.0,
    )
    if cast.get("main") is not None:
        _photo_head(img, d, main["head"], cast["main"])
    if blend > 0.5:
        _action_extras(d, action, main, 1, max(t - main_start, 0.0))

    if other:
        k_other = _smooth((t - first) / 0.35) * (1 - _smooth((t - main_start + 0.3) / 0.35))
        second = _figure(
            d, 790, _mix(_p(dy=-breathe), ACTIONS[other](max(t - first, 0.0)), k_other), -1,
            _FACES.get(other, "neutral") if k_other > 0.5 else "neutral",
            character=other_char,
            has_photo_head=cast.get("other") is not None,
            talking=talk_pulse if speaking == "other" else 0.0,
        )
        if cast.get("other") is not None:
            _photo_head(img, d, second["head"], cast["other"])
        if k_other > 0.5:
            _action_extras(d, other, second, -1, max(t - first, 0.0))
        if plan["other_bubble"]:
            k = _pop((t - first - 0.2) / 0.35) * (1 - _smooth((t - main_start + 0.3) / 0.3))
            _bubble(d, 750, second["head"][1] - 235, k, plan["other_bubble"], second["head"], other in _THOUGHT, ACCENT)
    if plan["bubble"]:
        _bubble(d, main_x + (30 if other else 190), main["head"][1] - 235, _pop((t - main_start - 0.35) / 0.35),
                plan["bubble"], main["head"], action in _THOUGHT, INK)
    if plan["headline"]:
        _headline(d, plan["headline"], t, main_start + 0.5 if not other else first + 0.4)
    return img


def render_clip(
    text: str,
    output_video_path: str,
    duration: float,
    fps: int,
    width: int,
    height: int,
    storyboard: Optional[Dict] = None,
    index: int = 0,
    models: Sequence = (),
    speaking: Optional[str] = None,
    speech_words: Optional[Sequence[Tuple[float, float, str]]] = None,
    speaker_name: Optional[str] = None,
) -> Optional[str]:
    """
    Draw scene number index (0-based) as a stick-figure clip of the given length and size.
    The figure walks in on the first scene. *models* (my_models.Model): the first person's face goes
    on the main figure, a second person's on the other figure, the first object stands beside them.
    Returns None on any failure so the caller can fall back to the image + Ken Burns path.
    """
    from faceless_shorts import my_models

    plan = storyboard_for(text, index, storyboard)
    people = [m for m in models if m.is_person]
    things = [m for m in models if not m.is_person]
    if len(people) > 1 and not plan["other"] and not plan.get("actors"):
        plan["other"] = "talk"  # two people featured: both are in the scene
    # If the storyboard didn't pick a character variant, match the featured model's kind (woman -> lady, boy -> kid, girl -> girl).
    if not plan["character"] and people:
        plan["character"] = (people[0].stick or {}).get("character") or _MODEL_KIND_TO_CHARACTER.get(people[0].kind, "default")
    if not plan["other_character"] and len(people) > 1:
        plan["other_character"] = (people[1].stick or {}).get("character") or _MODEL_KIND_TO_CHARACTER.get(people[1].kind, "default")

    # Featured object models automatically contribute their SVG prop slug when available
    from faceless_shorts import sketch_assets
    svg_thing_slugs = []
    photo_things = []
    for th in things:
        slug = (th.stick or {}).get("svg_prop") or th.id
        if sketch_assets.has_prop(slug):
            svg_thing_slugs.append(slug)
        elif th.source != "stickman":
            photo_things.append(th)
    if svg_thing_slugs:
        existing_objs = list(plan.get("objects") or [])
        for slug in svg_thing_slugs:
            if slug not in existing_objs:
                existing_objs.append(slug)
        plan["objects"] = existing_objs[:4]

    size = int(2 * HEAD * PHOTO_HEAD * S)

    def _want_face(person) -> bool:
        return person.source != "stickman" and bool((person.stick or {}).get("use_face_photo", False))

    try:
        cast: Dict[str, Optional[Image.Image]] = {
            "main": my_models.head(people[0], size) if (people and _want_face(people[0])) else None,
            "other": my_models.head(people[1], size) if (len(people) > 1 and (plan["other"] or plan.get("actors")) and _want_face(people[1])) else None,
            "prop": my_models.card(photo_things[0], PROP_SIDE * S) if photo_things else None,
        }
        # Also map person models by lowercase name/id when they opt in to photo face in stickman mode.
        for person in people:
            if _want_face(person):
                face_img = my_models.head(person, size)
                cast[person.name.strip().lower()] = face_img
                cast[person.id.strip().lower()] = face_img
    except OSError as e:  # the photo went missing since the model was chosen
        print(f"    [!] A model's photo could not be read ({e}); drawing plain figures.")
        cast = {}
    frames = max(math.ceil(duration * fps), 1)
    os.makedirs(os.path.dirname(os.path.abspath(output_video_path)), exist_ok=True)
    cmd = [
        "ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{width}x{height}", "-r", str(fps), "-i", "-",
        "-c:v", "libx264", "-preset", "faster", "-pix_fmt", "yuv420p", output_video_path,
    ]
    try:
        ffmpeg = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        # ponytail: one frame at a time on one core, about 15 frames a second; draw scenes in
        # parallel processes if a 60 fps render gets too slow.
        for i in range(frames):
            frame = draw_frame(
                i / fps, plan, duration, walk_in=index == 0, cast=cast,
                speaking=speaking, speech_words=speech_words, speaker_name=speaker_name,
            )
            frame = frame.reduce(S) if (width, height) == (W, H) else frame.resize((width, height), Image.LANCZOS)
            ffmpeg.stdin.write(frame.tobytes())
        ffmpeg.stdin.close()
        if ffmpeg.wait() != 0:
            raise OSError("ffmpeg could not encode the frames")
    except (OSError, ValueError) as e:  # ffmpeg missing, or it closed the pipe
        print(f"    [!] Could not draw the stickman clip ({e}).")
        return None
    return output_video_path
