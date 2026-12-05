"""
Reusable code-drawn SVG props, accessories, and Stickman Character Models.

Everything here is lightweight text/code (SVG paths + JSON presets) stored outside the repo
so props, accessories, and stick-figure characters can be created once and reused across every video:
  - ~/.config/faceless-shorts/sketches/<slug>.svg       (custom reusable SVG props/accessories)
  - ~/.config/faceless-shorts/stick-models/<slug>.json  (reusable stickman character models)

Built-in SVGs cover ~25 common storytelling props and wearable accessories out of the box with zero
external dependencies, rendered directly onto Pillow canvases in the exact stickman ink palette.
Missing props can be batch-generated in ONE local `agy` CLI call and cached forever as SVG files.
"""

from __future__ import annotations

import json
import math
import os
import re
import time
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass, field
from functools import lru_cache
from typing import Dict, List, Optional, Sequence, Tuple

from PIL import Image, ImageDraw

ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_-]{0,39}$")

# Wearable accessories attach to specific body anchors on a stick figure.
ACCESSORY_SLOTS: Dict[str, str] = {
    "glasses": "eyes",
    "sunglasses": "eyes",
    "monocle": "eyes",
    "mustache": "mouth",
    "beard": "mouth",
    "mask": "mouth",
    "cap": "head_top",
    "hat": "head_top",
    "crown": "head_top",
    "bow": "head_top",
    "beanie": "head_top",
    "turban": "head_top",
    "grad_cap": "head_top",
    "helmet": "head_top",
    "halo": "head_top",
    "horns": "head_top",
    "headphones": "head_sides",
    "tie": "neck",
    "scarf": "neck",
    "bowtie": "neck",
    "stethoscope": "neck",
    "medal": "neck",
}

PROP_ALIASES: Dict[str, str] = {
    "chai": "cup",
    "coffee": "cup",
    "tea": "cup",
    "mug": "cup",
    "idea": "bulb",
    "lightbulb": "bulb",
    "cash": "money",
    "coin": "money",
    "dollar": "money",
    "rupee": "money",
    "smartphone": "phone",
    "mobile": "phone",
    "computer": "laptop",
    "notebook": "book",
    "diary": "book",
    "microphone": "mic",
    "briefcase": "bag",
    "backpack": "bag",
    "watch": "clock",
    "time": "clock",
    "home": "house",
    "award": "trophy",
    "present": "gift",
    "specs": "glasses",
    "shades": "sunglasses",
    "bike": "bicycle",
    "scooty": "scooter",
    "plane": "airplane",
    "flight": "airplane",
    "letter": "envelope",
    "mail": "envelope",
    "graph": "chart",
    "stocks": "chart",
    "flame": "fire",
    "pen": "pencil",
    "puppy": "dog",
    "kitty": "cat",
    "food": "plate",
    "meal": "plate",
    "graduation_cap": "grad_cap",
    "bow_tie": "bowtie",
}

# Built-in clean outline SVGs on a 100x100 viewBox.
# stroke="currentColor" maps to the stickman INK color; stroke="accent" / fill="accent" maps to ACCENT.
BUILTIN_SVGS: Dict[str, str] = {
    # --- Wearable accessories ---
    "glasses": (
        '<svg viewBox="0 0 100 100">'
        '<circle cx="28" cy="50" r="18" fill="none" stroke="currentColor" stroke-width="6"/>'
        '<circle cx="72" cy="50" r="18" fill="none" stroke="currentColor" stroke-width="6"/>'
        '<line x1="46" y1="50" x2="54" y2="50" stroke="currentColor" stroke-width="6"/>'
        '<line x1="4" y1="48" x2="10" y2="48" stroke="currentColor" stroke-width="5"/>'
        '<line x1="90" y1="48" x2="96" y2="48" stroke="currentColor" stroke-width="5"/>'
        '</svg>'
    ),
    "sunglasses": (
        '<svg viewBox="0 0 100 100">'
        '<rect x="10" y="34" width="34" height="24" rx="6" fill="currentColor" stroke="currentColor" stroke-width="5"/>'
        '<rect x="56" y="34" width="34" height="24" rx="6" fill="currentColor" stroke="currentColor" stroke-width="5"/>'
        '<line x1="44" y1="42" x2="56" y2="42" stroke="currentColor" stroke-width="6"/>'
        '<line x1="16" y1="40" x2="26" y2="40" stroke="paper" stroke-width="3"/>'
        '<line x1="62" y1="40" x2="72" y2="40" stroke="paper" stroke-width="3"/>'
        '</svg>'
    ),
    "cap": (
        '<svg viewBox="0 0 100 100">'
        '<path d="M 16 66 C 16 30 82 30 82 66 Z" fill="accent" stroke="currentColor" stroke-width="6"/>'
        '<path d="M 10 66 L 96 66 C 92 74 74 75 56 72 L 10 66 Z" fill="currentColor" stroke="currentColor" stroke-width="5"/>'
        '</svg>'
    ),
    "hat": (
        '<svg viewBox="0 0 100 100">'
        '<rect x="24" y="22" width="52" height="44" rx="6" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<rect x="24" y="52" width="52" height="12" fill="accent" stroke="currentColor" stroke-width="4"/>'
        '<line x1="8" y1="68" x2="92" y2="68" stroke="currentColor" stroke-width="7"/>'
        '</svg>'
    ),
    "crown": (
        '<svg viewBox="0 0 100 100">'
        '<polygon points="12,74 16,32 38,52 50,22 62,52 84,32 88,74" fill="accent" stroke="currentColor" stroke-width="6"/>'
        '<circle cx="50" cy="20" r="5" fill="accent" stroke="currentColor" stroke-width="4"/>'
        '<circle cx="16" cy="30" r="4" fill="accent" stroke="currentColor" stroke-width="4"/>'
        '<circle cx="84" cy="30" r="4" fill="accent" stroke="currentColor" stroke-width="4"/>'
        '</svg>'
    ),
    "bow": (
        '<svg viewBox="0 0 100 100">'
        '<polygon points="50,52 16,30 16,74" fill="accent" stroke="currentColor" stroke-width="5"/>'
        '<polygon points="50,52 84,30 84,74" fill="accent" stroke="currentColor" stroke-width="5"/>'
        '<circle cx="50" cy="52" r="9" fill="paper" stroke="currentColor" stroke-width="5"/>'
        '</svg>'
    ),
    "headphones": (
        '<svg viewBox="0 0 100 100">'
        '<path d="M 16 58 C 16 14 84 14 84 58" fill="none" stroke="currentColor" stroke-width="7"/>'
        '<rect x="8" y="48" width="16" height="30" rx="7" fill="accent" stroke="currentColor" stroke-width="5"/>'
        '<rect x="76" y="48" width="16" height="30" rx="7" fill="accent" stroke="currentColor" stroke-width="5"/>'
        '</svg>'
    ),
    "mustache": (
        '<svg viewBox="0 0 100 100">'
        '<path d="M 50 52 C 38 36 18 42 12 60 C 26 62 38 62 50 56 C 62 62 74 62 88 60 C 82 42 62 36 50 52 Z" fill="currentColor" stroke="currentColor" stroke-width="3"/>'
        '</svg>'
    ),
    "tie": (
        '<svg viewBox="0 0 100 100">'
        '<polygon points="38,14 62,14 56,28 44,28" fill="accent" stroke="currentColor" stroke-width="5"/>'
        '<polygon points="44,28 56,28 64,76 50,92 36,76" fill="accent" stroke="currentColor" stroke-width="5"/>'
        '</svg>'
    ),
    "scarf": (
        '<svg viewBox="0 0 100 100">'
        '<rect x="18" y="24" width="64" height="22" rx="10" fill="accent" stroke="currentColor" stroke-width="5"/>'
        '<polygon points="54,44 74,44 78,86 58,82" fill="accent" stroke="currentColor" stroke-width="5"/>'
        '</svg>'
    ),
    # --- Held & scene props ---
    "phone": (
        '<svg viewBox="0 0 100 100">'
        '<rect x="26" y="10" width="48" height="80" rx="9" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<rect x="33" y="20" width="34" height="54" fill="none" stroke="currentColor" stroke-width="3"/>'
        '<circle cx="50" cy="82" r="3.5" fill="currentColor"/>'
        '</svg>'
    ),
    "laptop": (
        '<svg viewBox="0 0 100 100">'
        '<rect x="16" y="20" width="68" height="44" rx="4" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<polygon points="6,78 16,64 84,64 94,78" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<line x1="38" y1="71" x2="62" y2="71" stroke="accent" stroke-width="4"/>'
        '</svg>'
    ),
    "book": (
        '<svg viewBox="0 0 100 100">'
        '<path d="M 12 24 C 28 18 42 20 50 28 C 58 20 72 18 88 24 L 88 78 C 72 72 58 74 50 82 C 42 74 28 72 12 78 Z" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<line x1="50" y1="28" x2="50" y2="82" stroke="currentColor" stroke-width="5"/>'
        '<line x1="22" y1="40" x2="40" y2="42" stroke="accent" stroke-width="4"/>'
        '<line x1="60" y1="42" x2="78" y2="40" stroke="accent" stroke-width="4"/>'
        '</svg>'
    ),
    "cup": (
        '<svg viewBox="0 0 100 100">'
        '<path d="M 20 38 L 70 38 L 65 82 C 64 86 26 86 25 82 Z" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<path d="M 70 46 C 88 46 88 70 67 70" fill="none" stroke="currentColor" stroke-width="6"/>'
        '<path d="M 34 28 C 30 20 38 16 34 10" fill="none" stroke="accent" stroke-width="4"/>'
        '<path d="M 52 28 C 48 20 56 16 52 10" fill="none" stroke="accent" stroke-width="4"/>'
        '</svg>'
    ),
    "umbrella": (
        '<svg viewBox="0 0 100 100">'
        '<path d="M 10 52 C 14 14 86 14 90 52 Z" fill="accent" stroke="currentColor" stroke-width="6"/>'
        '<line x1="50" y1="18" x2="50" y2="82" stroke="currentColor" stroke-width="6"/>'
        '<path d="M 50 82 C 50 92 64 92 64 82" fill="none" stroke="currentColor" stroke-width="6"/>'
        '</svg>'
    ),
    "bulb": (
        '<svg viewBox="0 0 100 100">'
        '<path d="M 32 56 C 22 44 26 20 50 20 C 74 20 78 44 68 56 C 62 62 60 68 60 72 L 40 72 C 40 68 38 62 32 56 Z" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<line x1="40" y1="80" x2="60" y2="80" stroke="currentColor" stroke-width="6"/>'
        '<line x1="43" y1="88" x2="57" y2="88" stroke="currentColor" stroke-width="6"/>'
        '<line x1="50" y1="4" x2="50" y2="12" stroke="accent" stroke-width="5"/>'
        '<line x1="14" y1="24" x2="22" y2="30" stroke="accent" stroke-width="5"/>'
        '<line x1="86" y1="24" x2="78" y2="30" stroke="accent" stroke-width="5"/>'
        '</svg>'
    ),
    "clock": (
        '<svg viewBox="0 0 100 100">'
        '<circle cx="50" cy="50" r="38" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<line x1="50" y1="50" x2="50" y2="26" stroke="currentColor" stroke-width="6"/>'
        '<line x1="50" y1="50" x2="70" y2="56" stroke="accent" stroke-width="6"/>'
        '<circle cx="50" cy="50" r="4" fill="currentColor"/>'
        '</svg>'
    ),
    "money": (
        '<svg viewBox="0 0 100 100">'
        '<rect x="10" y="26" width="80" height="48" rx="6" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<circle cx="50" cy="50" r="14" fill="none" stroke="accent" stroke-width="5"/>'
        '<line x1="20" y1="36" x2="28" y2="36" stroke="currentColor" stroke-width="4"/>'
        '<line x1="72" y1="64" x2="80" y2="64" stroke="currentColor" stroke-width="4"/>'
        '</svg>'
    ),
    "mic": (
        '<svg viewBox="0 0 100 100">'
        '<rect x="36" y="14" width="28" height="44" rx="14" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<path d="M 24 48 C 24 72 76 72 76 48" fill="none" stroke="currentColor" stroke-width="6"/>'
        '<line x1="50" y1="68" x2="50" y2="88" stroke="currentColor" stroke-width="6"/>'
        '<line x1="34" y1="88" x2="66" y2="88" stroke="currentColor" stroke-width="6"/>'
        '</svg>'
    ),
    "heart": (
        '<svg viewBox="0 0 100 100">'
        '<path d="M 50 84 C 22 64 12 48 16 32 C 20 18 38 16 50 32 C 62 16 80 18 84 32 C 88 48 78 64 50 84 Z" fill="accent" stroke="currentColor" stroke-width="6"/>'
        '</svg>'
    ),
    "trophy": (
        '<svg viewBox="0 0 100 100">'
        '<path d="M 26 18 L 74 18 L 68 54 C 66 64 34 64 32 54 Z" fill="accent" stroke="currentColor" stroke-width="6"/>'
        '<path d="M 26 26 C 10 26 10 48 28 48" fill="none" stroke="currentColor" stroke-width="5"/>'
        '<path d="M 74 26 C 90 26 90 48 72 48" fill="none" stroke="currentColor" stroke-width="5"/>'
        '<line x1="50" y1="62" x2="50" y2="82" stroke="currentColor" stroke-width="6"/>'
        '<rect x="30" y="80" width="40" height="10" rx="3" fill="paper" stroke="currentColor" stroke-width="5"/>'
        '</svg>'
    ),
    "gift": (
        '<svg viewBox="0 0 100 100">'
        '<rect x="18" y="38" width="64" height="50" rx="4" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<rect x="14" y="28" width="72" height="14" rx="3" fill="accent" stroke="currentColor" stroke-width="5"/>'
        '<line x1="50" y1="28" x2="50" y2="88" stroke="accent" stroke-width="7"/>'
        '<circle cx="40" cy="20" r="8" fill="none" stroke="accent" stroke-width="5"/>'
        '<circle cx="60" cy="20" r="8" fill="none" stroke="accent" stroke-width="5"/>'
        '</svg>'
    ),
    "car": (
        '<svg viewBox="0 0 100 100">'
        '<path d="M 10 66 L 14 48 L 28 32 L 68 32 L 82 48 L 92 54 L 92 68 L 10 68 Z" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<circle cx="28" cy="70" r="10" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<circle cx="74" cy="70" r="10" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<line x1="30" y1="48" x2="74" y2="48" stroke="accent" stroke-width="4"/>'
        '</svg>'
    ),
    "tree": (
        '<svg viewBox="0 0 100 100">'
        '<line x1="50" y1="54" x2="50" y2="90" stroke="currentColor" stroke-width="8"/>'
        '<circle cx="50" cy="36" r="24" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<circle cx="32" cy="48" r="16" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<circle cx="68" cy="48" r="16" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '</svg>'
    ),
    "house": (
        '<svg viewBox="0 0 100 100">'
        '<polygon points="10,48 50,14 90,48" fill="accent" stroke="currentColor" stroke-width="6"/>'
        '<rect x="20" y="48" width="60" height="40" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<rect x="42" y="62" width="16" height="26" fill="none" stroke="currentColor" stroke-width="5"/>'
        '</svg>'
    ),
    "bag": (
        '<svg viewBox="0 0 100 100">'
        '<rect x="14" y="34" width="72" height="50" rx="7" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<path d="M 36 34 L 36 22 C 36 18 64 18 64 22 L 64 34" fill="none" stroke="currentColor" stroke-width="6"/>'
        '<line x1="14" y1="54" x2="86" y2="54" stroke="accent" stroke-width="5"/>'
        '</svg>'
    ),
    "guitar": (
        '<svg viewBox="0 0 100 100">'
        '<circle cx="34" cy="68" r="20" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<circle cx="34" cy="68" r="6" fill="accent" stroke="currentColor" stroke-width="4"/>'
        '<line x1="48" y1="54" x2="84" y2="18" stroke="currentColor" stroke-width="7"/>'
        '<rect x="78" y="10" width="12" height="12" rx="2" fill="accent" stroke="currentColor" stroke-width="4"/>'
        '</svg>'
    ),
    "sword": (
        '<svg viewBox="0 0 100 100">'
        '<polygon points="84,12 72,34 38,68 30,60 64,26" fill="paper" stroke="currentColor" stroke-width="5"/>'
        '<line x1="22" y1="52" x2="46" y2="76" stroke="accent" stroke-width="7"/>'
        '<line x1="16" y1="84" x2="34" y2="66" stroke="currentColor" stroke-width="7"/>'
        '</svg>'
    ),
    "sun": (
        '<svg viewBox="0 0 100 100">'
        '<circle cx="50" cy="50" r="20" fill="accent" stroke="currentColor" stroke-width="6"/>'
        '<line x1="50" y1="10" x2="50" y2="22" stroke="currentColor" stroke-width="5"/>'
        '<line x1="50" y1="78" x2="50" y2="90" stroke="currentColor" stroke-width="5"/>'
        '<line x1="10" y1="50" x2="22" y2="50" stroke="currentColor" stroke-width="5"/>'
        '<line x1="78" y1="50" x2="90" y2="50" stroke="currentColor" stroke-width="5"/>'
        '<line x1="22" y1="22" x2="30" y2="30" stroke="currentColor" stroke-width="5"/>'
        '<line x1="70" y1="70" x2="78" y2="78" stroke="currentColor" stroke-width="5"/>'
        '<line x1="78" y1="22" x2="70" y2="30" stroke="currentColor" stroke-width="5"/>'
        '<line x1="30" y1="70" x2="22" y2="78" stroke="currentColor" stroke-width="5"/>'
        '</svg>'
    ),
    "cloud": (
        '<svg viewBox="0 0 100 100">'
        '<path d="M 24 72 L 76 72 C 88 72 90 52 76 50 C 74 30 46 24 38 42 C 22 40 12 56 24 72 Z" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '</svg>'
    ),
    # --- Additional Wearable Accessories ---
    "monocle": (
        '<svg viewBox="0 0 100 100">'
        '<circle cx="64" cy="46" r="18" fill="none" stroke="accent" stroke-width="6"/>'
        '<path d="M 80 56 C 84 72 80 84 72 92" fill="none" stroke="currentColor" stroke-width="4"/>'
        '</svg>'
    ),
    "beard": (
        '<svg viewBox="0 0 100 100">'
        '<path d="M 18 36 C 18 76 36 90 50 92 C 64 90 82 76 82 36 C 72 48 60 52 50 52 C 40 52 28 48 18 36 Z" fill="currentColor" stroke="currentColor" stroke-width="4"/>'
        '</svg>'
    ),
    "mask": (
        '<svg viewBox="0 0 100 100">'
        '<rect x="20" y="32" width="60" height="40" rx="10" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<line x1="28" y1="46" x2="72" y2="46" stroke="accent" stroke-width="4"/>'
        '<line x1="28" y1="58" x2="72" y2="58" stroke="accent" stroke-width="4"/>'
        '<line x1="6" y1="44" x2="20" y2="44" stroke="currentColor" stroke-width="4"/>'
        '<line x1="80" y1="44" x2="94" y2="44" stroke="currentColor" stroke-width="4"/>'
        '</svg>'
    ),
    "beanie": (
        '<svg viewBox="0 0 100 100">'
        '<circle cx="50" cy="22" r="9" fill="accent" stroke="currentColor" stroke-width="5"/>'
        '<path d="M 18 68 C 18 28 82 28 82 68 Z" fill="accent" stroke="currentColor" stroke-width="6"/>'
        '<rect x="14" y="60" width="72" height="16" rx="6" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '</svg>'
    ),
    "turban": (
        '<svg viewBox="0 0 100 100">'
        '<path d="M 14 68 C 12 24 88 24 86 68 Z" fill="accent" stroke="currentColor" stroke-width="6"/>'
        '<path d="M 20 52 C 40 40 60 40 80 52" fill="none" stroke="currentColor" stroke-width="5"/>'
        '<circle cx="50" cy="48" r="7" fill="paper" stroke="currentColor" stroke-width="4"/>'
        '</svg>'
    ),
    "grad_cap": (
        '<svg viewBox="0 0 100 100">'
        '<polygon points="50,24 92,44 50,62 8,44" fill="currentColor" stroke="currentColor" stroke-width="5"/>'
        '<path d="M 26 52 L 26 70 C 38 78 62 78 74 70 L 74 52" fill="paper" stroke="currentColor" stroke-width="5"/>'
        '<line x1="84" y1="48" x2="84" y2="76" stroke="accent" stroke-width="5"/>'
        '<circle cx="84" cy="78" r="5" fill="accent"/>'
        '</svg>'
    ),
    "helmet": (
        '<svg viewBox="0 0 100 100">'
        '<path d="M 14 70 C 12 22 88 22 86 70 Z" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<rect x="46" y="42" width="38" height="18" rx="6" fill="accent" stroke="currentColor" stroke-width="5"/>'
        '</svg>'
    ),
    "halo": (
        '<svg viewBox="0 0 100 100">'
        '<ellipse cx="50" cy="54" rx="36" ry="12" fill="none" stroke="accent" stroke-width="8"/>'
        '</svg>'
    ),
    "horns": (
        '<svg viewBox="0 0 100 100">'
        '<path d="M 26 72 C 12 52 14 28 28 20 C 26 38 30 52 40 66 Z" fill="accent" stroke="currentColor" stroke-width="5"/>'
        '<path d="M 74 72 C 88 52 86 28 72 20 C 74 38 70 52 60 66 Z" fill="accent" stroke="currentColor" stroke-width="5"/>'
        '</svg>'
    ),
    "bowtie": (
        '<svg viewBox="0 0 100 100">'
        '<polygon points="50,50 18,30 18,70" fill="accent" stroke="currentColor" stroke-width="5"/>'
        '<polygon points="50,50 82,30 82,70" fill="accent" stroke="currentColor" stroke-width="5"/>'
        '<circle cx="50" cy="50" r="8" fill="paper" stroke="currentColor" stroke-width="5"/>'
        '</svg>'
    ),
    "stethoscope": (
        '<svg viewBox="0 0 100 100">'
        '<path d="M 24 18 L 24 44 C 24 68 76 68 76 44 L 76 18" fill="none" stroke="currentColor" stroke-width="6"/>'
        '<line x1="50" y1="62" x2="50" y2="82" stroke="currentColor" stroke-width="6"/>'
        '<circle cx="50" cy="84" r="9" fill="accent" stroke="currentColor" stroke-width="5"/>'
        '</svg>'
    ),
    "medal": (
        '<svg viewBox="0 0 100 100">'
        '<polygon points="30,12 46,12 54,48 42,48" fill="accent" stroke="currentColor" stroke-width="4"/>'
        '<polygon points="70,12 54,12 46,48 58,48" fill="accent" stroke="currentColor" stroke-width="4"/>'
        '<circle cx="50" cy="68" r="20" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<circle cx="50" cy="68" r="8" fill="accent"/>'
        '</svg>'
    ),
    # --- Tech & Office Props ---
    "tablet": (
        '<svg viewBox="0 0 100 100">'
        '<rect x="18" y="12" width="64" height="76" rx="8" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<rect x="26" y="20" width="48" height="54" fill="none" stroke="currentColor" stroke-width="3"/>'
        '<circle cx="50" cy="81" r="3" fill="currentColor"/>'
        '</svg>'
    ),
    "camera": (
        '<svg viewBox="0 0 100 100">'
        '<rect x="12" y="32" width="76" height="48" rx="8" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<polygon points="32,32 40,20 60,20 68,32" fill="paper" stroke="currentColor" stroke-width="5"/>'
        '<circle cx="50" cy="56" r="15" fill="none" stroke="currentColor" stroke-width="6"/>'
        '<circle cx="50" cy="56" r="6" fill="accent"/>'
        '</svg>'
    ),
    "megaphone": (
        '<svg viewBox="0 0 100 100">'
        '<polygon points="18,46 78,20 78,76 18,54" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<line x1="30" y1="56" x2="36" y2="82" stroke="currentColor" stroke-width="7"/>'
        '<line x1="86" y1="36" x2="94" y2="30" stroke="accent" stroke-width="5"/>'
        '<line x1="86" y1="48" x2="96" y2="48" stroke="accent" stroke-width="5"/>'
        '<line x1="86" y1="60" x2="94" y2="66" stroke="accent" stroke-width="5"/>'
        '</svg>'
    ),
    "chart": (
        '<svg viewBox="0 0 100 100">'
        '<rect x="12" y="16" width="76" height="68" rx="6" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<polyline points="22,68 42,52 58,60 78,30" fill="none" stroke="accent" stroke-width="6"/>'
        '<circle cx="78" cy="30" r="5" fill="accent"/>'
        '</svg>'
    ),
    "envelope": (
        '<svg viewBox="0 0 100 100">'
        '<rect x="10" y="24" width="80" height="52" rx="5" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<polyline points="12,26 50,56 88,26" fill="none" stroke="currentColor" stroke-width="6"/>'
        '</svg>'
    ),
    "clipboard": (
        '<svg viewBox="0 0 100 100">'
        '<rect x="20" y="18" width="60" height="72" rx="6" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<rect x="36" y="10" width="28" height="14" rx="4" fill="accent" stroke="currentColor" stroke-width="5"/>'
        '<line x1="32" y1="42" x2="68" y2="42" stroke="currentColor" stroke-width="5"/>'
        '<line x1="32" y1="56" x2="68" y2="56" stroke="currentColor" stroke-width="5"/>'
        '<line x1="32" y1="70" x2="56" y2="70" stroke="accent" stroke-width="5"/>'
        '</svg>'
    ),
    # --- Food & Daily Life Props ---
    "plate": (
        '<svg viewBox="0 0 100 100">'
        '<circle cx="50" cy="54" r="34" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<circle cx="50" cy="54" r="20" fill="none" stroke="accent" stroke-width="4"/>'
        '</svg>'
    ),
    "pizza": (
        '<svg viewBox="0 0 100 100">'
        '<polygon points="50,14 86,84 14,84" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<line x1="16" y1="74" x2="84" y2="74" stroke="currentColor" stroke-width="5"/>'
        '<circle cx="50" cy="48" r="6" fill="accent"/>'
        '<circle cx="38" cy="64" r="5" fill="accent"/>'
        '<circle cx="62" cy="62" r="5" fill="accent"/>'
        '</svg>'
    ),
    "cake": (
        '<svg viewBox="0 0 100 100">'
        '<rect x="18" y="48" width="64" height="36" rx="5" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<line x1="18" y1="62" x2="82" y2="62" stroke="accent" stroke-width="6"/>'
        '<line x1="36" y1="32" x2="36" y2="48" stroke="currentColor" stroke-width="5"/>'
        '<line x1="50" y1="28" x2="50" y2="48" stroke="currentColor" stroke-width="5"/>'
        '<line x1="64" y1="32" x2="64" y2="48" stroke="currentColor" stroke-width="5"/>'
        '<circle cx="36" cy="24" r="4" fill="accent"/>'
        '<circle cx="50" cy="20" r="4" fill="accent"/>'
        '<circle cx="64" cy="24" r="4" fill="accent"/>'
        '</svg>'
    ),
    "apple": (
        '<svg viewBox="0 0 100 100">'
        '<path d="M 50 32 C 30 22 16 40 22 64 C 28 84 44 88 50 82 C 56 88 72 84 78 64 C 84 40 70 22 50 32 Z" fill="accent" stroke="currentColor" stroke-width="6"/>'
        '<path d="M 50 32 C 52 18 62 14 70 16" fill="none" stroke="currentColor" stroke-width="5"/>'
        '</svg>'
    ),
    "bottle": (
        '<svg viewBox="0 0 100 100">'
        '<rect x="42" y="12" width="16" height="18" rx="3" fill="paper" stroke="currentColor" stroke-width="5"/>'
        '<path d="M 42 30 L 32 42 L 32 84 C 32 88 68 88 68 84 L 68 42 L 58 30 Z" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<rect x="34" y="52" width="32" height="16" fill="accent" stroke="currentColor" stroke-width="3"/>'
        '</svg>'
    ),
    "suitcase": (
        '<svg viewBox="0 0 100 100">'
        '<rect x="16" y="30" width="68" height="54" rx="8" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<path d="M 38 30 L 38 18 L 62 18 L 62 30" fill="none" stroke="currentColor" stroke-width="6"/>'
        '<line x1="34" y1="30" x2="34" y2="84" stroke="accent" stroke-width="5"/>'
        '<line x1="66" y1="30" x2="66" y2="84" stroke="accent" stroke-width="5"/>'
        '</svg>'
    ),
    "key": (
        '<svg viewBox="0 0 100 100">'
        '<circle cx="30" cy="50" r="16" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<line x1="46" y1="50" x2="88" y2="50" stroke="currentColor" stroke-width="6"/>'
        '<line x1="72" y1="50" x2="72" y2="66" stroke="accent" stroke-width="6"/>'
        '<line x1="84" y1="50" x2="84" y2="64" stroke="accent" stroke-width="6"/>'
        '</svg>'
    ),
    # --- Knowledge & Creativity ---
    "pencil": (
        '<svg viewBox="0 0 100 100">'
        '<polygon points="18,82 26,62 72,16 84,28 38,74" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<polygon points="72,16 84,28 78,34 66,22" fill="accent" stroke="currentColor" stroke-width="4"/>'
        '</svg>'
    ),
    "calendar": (
        '<svg viewBox="0 0 100 100">'
        '<rect x="14" y="22" width="72" height="64" rx="6" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<rect x="14" y="22" width="72" height="18" rx="4" fill="accent" stroke="currentColor" stroke-width="5"/>'
        '<line x1="32" y1="12" x2="32" y2="26" stroke="currentColor" stroke-width="6"/>'
        '<line x1="68" y1="12" x2="68" y2="26" stroke="currentColor" stroke-width="6"/>'
        '<circle cx="36" cy="56" r="4" fill="currentColor"/>'
        '<circle cx="50" cy="56" r="4" fill="currentColor"/>'
        '<circle cx="64" cy="56" r="4" fill="accent"/>'
        '<circle cx="36" cy="72" r="4" fill="currentColor"/>'
        '<circle cx="50" cy="72" r="4" fill="currentColor"/>'
        '</svg>'
    ),
    "globe": (
        '<svg viewBox="0 0 100 100">'
        '<circle cx="50" cy="50" r="36" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<ellipse cx="50" cy="50" rx="18" ry="36" fill="none" stroke="currentColor" stroke-width="4"/>'
        '<line x1="14" y1="50" x2="86" y2="50" stroke="accent" stroke-width="4"/>'
        '<line x1="20" y1="32" x2="80" y2="32" stroke="currentColor" stroke-width="4"/>'
        '<line x1="20" y1="68" x2="80" y2="68" stroke="currentColor" stroke-width="4"/>'
        '</svg>'
    ),
    "music_note": (
        '<svg viewBox="0 0 100 100">'
        '<circle cx="30" cy="74" r="12" fill="accent" stroke="currentColor" stroke-width="5"/>'
        '<circle cx="70" cy="64" r="12" fill="accent" stroke="currentColor" stroke-width="5"/>'
        '<polyline points="42,74 42,24 82,16 82,64" fill="none" stroke="currentColor" stroke-width="6"/>'
        '</svg>'
    ),
    # --- Money & Ambition ---
    "piggy_bank": (
        '<svg viewBox="0 0 100 100">'
        '<ellipse cx="50" cy="56" rx="34" ry="24" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<circle cx="28" cy="50" r="3.5" fill="currentColor"/>'
        '<line x1="42" y1="34" x2="58" y2="34" stroke="accent" stroke-width="6"/>'
        '<line x1="34" y1="78" x2="34" y2="88" stroke="currentColor" stroke-width="6"/>'
        '<line x1="66" y1="78" x2="66" y2="88" stroke="currentColor" stroke-width="6"/>'
        '</svg>'
    ),
    "diamond": (
        '<svg viewBox="0 0 100 100">'
        '<polygon points="28,22 72,22 88,44 50,86 12,44" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<line x1="12" y1="44" x2="88" y2="44" stroke="accent" stroke-width="5"/>'
        '<polyline points="28,22 38,44 50,86 62,44 72,22" fill="none" stroke="currentColor" stroke-width="4"/>'
        '</svg>'
    ),
    "target": (
        '<svg viewBox="0 0 100 100">'
        '<circle cx="50" cy="50" r="36" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<circle cx="50" cy="50" r="22" fill="paper" stroke="accent" stroke-width="6"/>'
        '<circle cx="50" cy="50" r="9" fill="accent" stroke="currentColor" stroke-width="4"/>'
        '</svg>'
    ),
    "rocket": (
        '<svg viewBox="0 0 100 100">'
        '<path d="M 50 10 C 66 24 70 46 66 68 L 34 68 C 30 46 34 24 50 10 Z" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<circle cx="50" cy="40" r="9" fill="accent" stroke="currentColor" stroke-width="4"/>'
        '<polygon points="34,54 18,74 34,68" fill="accent" stroke="currentColor" stroke-width="5"/>'
        '<polygon points="66,54 82,74 66,68" fill="accent" stroke="currentColor" stroke-width="5"/>'
        '<polygon points="42,70 50,92 58,70" fill="accent" stroke="currentColor" stroke-width="4"/>'
        '</svg>'
    ),
    "magnet": (
        '<svg viewBox="0 0 100 100">'
        '<path d="M 24 20 L 24 54 C 24 76 76 76 76 54 L 76 20 L 60 20 L 60 54 C 60 62 40 62 40 54 L 40 20 Z" fill="accent" stroke="currentColor" stroke-width="6"/>'
        '<rect x="24" y="20" width="16" height="14" fill="paper" stroke="currentColor" stroke-width="5"/>'
        '<rect x="60" y="20" width="16" height="14" fill="paper" stroke="currentColor" stroke-width="5"/>'
        '</svg>'
    ),
    # --- Nature ---
    "flower": (
        '<svg viewBox="0 0 100 100">'
        '<line x1="50" y1="54" x2="50" y2="90" stroke="currentColor" stroke-width="6"/>'
        '<circle cx="50" cy="26" r="12" fill="paper" stroke="currentColor" stroke-width="5"/>'
        '<circle cx="32" cy="40" r="12" fill="paper" stroke="currentColor" stroke-width="5"/>'
        '<circle cx="68" cy="40" r="12" fill="paper" stroke="currentColor" stroke-width="5"/>'
        '<circle cx="38" cy="56" r="12" fill="paper" stroke="currentColor" stroke-width="5"/>'
        '<circle cx="62" cy="56" r="12" fill="paper" stroke="currentColor" stroke-width="5"/>'
        '<circle cx="50" cy="42" r="10" fill="accent" stroke="currentColor" stroke-width="4"/>'
        '</svg>'
    ),
    "moon": (
        '<svg viewBox="0 0 100 100">'
        '<path d="M 62 16 C 34 20 20 50 34 74 C 46 90 74 88 84 72 C 62 74 48 56 54 34 C 56 26 58 20 62 16 Z" fill="accent" stroke="currentColor" stroke-width="6"/>'
        '</svg>'
    ),
    "star": (
        '<svg viewBox="0 0 100 100">'
        '<polygon points="50,12 61,38 89,40 67,58 74,86 50,71 26,86 33,58 11,40 39,38" fill="accent" stroke="currentColor" stroke-width="6"/>'
        '</svg>'
    ),
    "fire": (
        '<svg viewBox="0 0 100 100">'
        '<path d="M 50 12 C 68 32 82 52 76 72 C 70 86 58 90 50 90 C 34 90 22 78 24 60 C 26 44 40 32 50 12 Z" fill="accent" stroke="currentColor" stroke-width="6"/>'
        '<path d="M 50 48 C 60 60 62 72 56 80 C 52 84 44 82 42 74 C 40 66 44 58 50 48 Z" fill="paper" stroke="currentColor" stroke-width="4"/>'
        '</svg>'
    ),
    "mountain": (
        '<svg viewBox="0 0 100 100">'
        '<polygon points="10,82 42,22 74,82" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<polygon points="46,82 70,38 92,82" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<polyline points="32,42 42,36 52,42" fill="none" stroke="accent" stroke-width="5"/>'
        '</svg>'
    ),
    # --- Transport & Places ---
    "scooter": (
        '<svg viewBox="0 0 100 100">'
        '<circle cx="24" cy="74" r="11" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<circle cx="76" cy="74" r="11" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<path d="M 24 62 L 56 62 L 66 30 L 76 30" fill="none" stroke="currentColor" stroke-width="6"/>'
        '<path d="M 16 54 L 46 54 L 42 64 L 20 64 Z" fill="accent" stroke="currentColor" stroke-width="5"/>'
        '<line x1="66" y1="30" x2="76" y2="64" stroke="currentColor" stroke-width="6"/>'
        '</svg>'
    ),
    "bicycle": (
        '<svg viewBox="0 0 100 100">'
        '<circle cx="24" cy="68" r="15" fill="none" stroke="currentColor" stroke-width="6"/>'
        '<circle cx="76" cy="68" r="15" fill="none" stroke="currentColor" stroke-width="6"/>'
        '<polyline points="24,68 46,44 76,68 62,36 74,34" fill="none" stroke="accent" stroke-width="5"/>'
        '<line x1="36" y1="40" x2="50" y2="40" stroke="currentColor" stroke-width="6"/>'
        '</svg>'
    ),
    "airplane": (
        '<svg viewBox="0 0 100 100">'
        '<polygon points="10,56 88,24 66,54 80,76 52,60 36,74 38,58" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<line x1="38" y1="54" x2="72" y2="38" stroke="accent" stroke-width="4"/>'
        '</svg>'
    ),
    "shop": (
        '<svg viewBox="0 0 100 100">'
        '<rect x="16" y="42" width="68" height="44" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<polygon points="10,42 18,22 82,22 90,42" fill="accent" stroke="currentColor" stroke-width="6"/>'
        '<rect x="40" y="56" width="20" height="30" fill="none" stroke="currentColor" stroke-width="5"/>'
        '</svg>'
    ),
    # --- Drama, Comedy & Pets ---
    "broken_heart": (
        '<svg viewBox="0 0 100 100">'
        '<path d="M 50 84 C 22 64 12 48 16 32 C 20 18 38 16 50 32 C 62 16 80 18 84 32 C 88 48 78 64 50 84 Z" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<polyline points="50,32 42,48 56,58 46,78" fill="none" stroke="accent" stroke-width="6"/>'
        '</svg>'
    ),
    "shield": (
        '<svg viewBox="0 0 100 100">'
        '<path d="M 50 12 L 82 24 L 80 54 C 78 72 64 82 50 90 C 36 82 22 72 20 54 L 18 24 Z" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<line x1="50" y1="26" x2="50" y2="74" stroke="accent" stroke-width="6"/>'
        '<line x1="32" y1="46" x2="68" y2="46" stroke="accent" stroke-width="6"/>'
        '</svg>'
    ),
    "bomb": (
        '<svg viewBox="0 0 100 100">'
        '<circle cx="46" cy="58" r="28" fill="currentColor" stroke="currentColor" stroke-width="5"/>'
        '<path d="M 60 32 C 66 20 76 18 84 22" fill="none" stroke="currentColor" stroke-width="5"/>'
        '<circle cx="86" cy="22" r="6" fill="accent"/>'
        '</svg>'
    ),
    "warning": (
        '<svg viewBox="0 0 100 100">'
        '<polygon points="50,14 90,84 10,84" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<line x1="50" y1="36" x2="50" y2="62" stroke="accent" stroke-width="7"/>'
        '<circle cx="50" cy="74" r="4.5" fill="accent"/>'
        '</svg>'
    ),
    "ghost": (
        '<svg viewBox="0 0 100 100">'
        '<path d="M 22 82 L 22 46 C 22 20 78 20 78 46 L 78 82 L 66 72 L 56 82 L 44 72 L 34 82 Z" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<circle cx="40" cy="46" r="5" fill="currentColor"/>'
        '<circle cx="60" cy="46" r="5" fill="currentColor"/>'
        '</svg>'
    ),
    "dog": (
        '<svg viewBox="0 0 100 100">'
        '<circle cx="50" cy="54" r="24" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<ellipse cx="24" cy="48" rx="9" ry="18" fill="accent" stroke="currentColor" stroke-width="5"/>'
        '<ellipse cx="76" cy="48" rx="9" ry="18" fill="accent" stroke="currentColor" stroke-width="5"/>'
        '<circle cx="42" cy="48" r="4" fill="currentColor"/>'
        '<circle cx="58" cy="48" r="4" fill="currentColor"/>'
        '<circle cx="50" cy="60" r="5" fill="currentColor"/>'
        '</svg>'
    ),
    "cat": (
        '<svg viewBox="0 0 100 100">'
        '<polygon points="24,42 26,18 44,32" fill="accent" stroke="currentColor" stroke-width="5"/>'
        '<polygon points="76,42 74,18 56,32" fill="accent" stroke="currentColor" stroke-width="5"/>'
        '<circle cx="50" cy="56" r="24" fill="paper" stroke="currentColor" stroke-width="6"/>'
        '<circle cx="42" cy="52" r="4" fill="currentColor"/>'
        '<circle cx="58" cy="52" r="4" fill="currentColor"/>'
        '<line x1="16" y1="58" x2="32" y2="58" stroke="currentColor" stroke-width="4"/>'
        '<line x1="68" y1="58" x2="84" y2="58" stroke="currentColor" stroke-width="4"/>'
        '</svg>'
    ),
}


def sketches_dir() -> str:
    """Reusable custom SVG props/accessories directory (override: FACELESS_SKETCHES_DIR)."""
    return os.environ.get("FACELESS_SKETCHES_DIR") or os.path.join(
        os.path.expanduser("~"), ".config", "faceless-shorts", "sketches"
    )


def stick_models_dir() -> str:
    """Reusable Stickman Character Models directory (override: FACELESS_STICK_MODELS_DIR)."""
    return os.environ.get("FACELESS_STICK_MODELS_DIR") or os.path.join(
        os.path.expanduser("~"), ".config", "faceless-shorts", "stick-models"
    )


def backgrounds_dir() -> str:
    """Reusable custom SVG background scenes directory (override: FACELESS_BACKGROUNDS_DIR)."""
    return os.environ.get("FACELESS_BACKGROUNDS_DIR") or os.path.join(
        os.path.expanduser("~"), ".config", "faceless-shorts", "backgrounds"
    )


def characters_dir() -> str:
    """Reusable custom Stickman character archetype/outfit SVGs directory (override: FACELESS_CHARACTERS_DIR)."""
    return os.environ.get("FACELESS_CHARACTERS_DIR") or os.path.join(
        os.path.expanduser("~"), ".config", "faceless-shorts", "characters"
    )


def slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", (name or "").strip().lower()).strip("_")[:40]
    return slug or "prop"


def canonical_prop_name(name: str) -> str:
    s = slugify(name)
    return PROP_ALIASES.get(s, s)


# ---------------------------------------------------------------------------
# Stickman Character Models (reusable lightweight actor definitions)
# ---------------------------------------------------------------------------

@dataclass
class StickModel:
    id: str
    name: str
    character: str = "default"          # base stickman silhouette (default/lady/girl/kid/elder/boss/hero/doctor/chef)
    accent_color: str = "#D44032"       # signature accent color (hex)
    scale: float = 1.0                  # height multiplier (0.75 - 1.2)
    accessories: List[str] = field(default_factory=list)  # wearable SVG slugs (glasses, cap, crown, tie, scarf...)
    default_voice: str = ""
    personality: str = ""
    created: float = 0.0
    updated: float = 0.0

    def to_dict(self) -> Dict:
        return asdict(self)


def hex_to_rgb(color: str, fallback: Tuple[int, int, int] = (212, 64, 50)) -> Tuple[int, int, int]:
    c = (color or "").strip().lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    if len(c) == 6:
        try:
            return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16))
        except ValueError:
            pass
    return fallback


def list_stick_models() -> List[StickModel]:
    root = stick_models_dir()
    if not os.path.isdir(root):
        return []
    out: List[StickModel] = []
    for fname in sorted(os.listdir(root)):
        if not fname.endswith(".json"):
            continue
        path = os.path.join(root, fname)
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, dict) or not data.get("id"):
                continue
            out.append(
                StickModel(
                    id=str(data["id"]),
                    name=str(data.get("name") or data["id"]),
                    character=str(data.get("character") or "default"),
                    accent_color=str(data.get("accent_color") or "#D44032"),
                    scale=max(0.7, min(1.25, float(data.get("scale", 1.0)))),
                    accessories=[canonical_prop_name(a) for a in (data.get("accessories") or []) if a],
                    default_voice=str(data.get("default_voice") or ""),
                    personality=str(data.get("personality") or ""),
                    created=float(data.get("created") or 0.0),
                    updated=float(data.get("updated") or 0.0),
                )
            )
        except Exception:
            continue
    return out


def get_stick_model(name_or_id: str) -> Optional[StickModel]:
    key = slugify(name_or_id)
    if not key:
        return None
    for m in list_stick_models():
        if m.id == key or slugify(m.name) == key:
            return m
    return None


def save_stick_model(
    name: str,
    *,
    model_id: Optional[str] = None,
    character: str = "default",
    accent_color: str = "#D44032",
    scale: float = 1.0,
    accessories: Sequence[str] = (),
    default_voice: str = "",
    personality: str = "",
) -> StickModel:
    clean_name = (name or "").strip()[:40]
    if not clean_name:
        raise ValueError("Stick model name is required.")
    mid = slugify(model_id or clean_name)
    now = time.time()
    existing = get_stick_model(mid)
    model = StickModel(
        id=mid,
        name=clean_name,
        character=(character or "default").strip().lower(),
        accent_color=(accent_color or "#D44032").strip(),
        scale=max(0.7, min(1.25, float(scale))),
        accessories=[canonical_prop_name(a) for a in accessories if str(a).strip()],
        default_voice=(default_voice or "").strip()[:60],
        personality=(personality or "").strip()[:300],
        created=existing.created if existing and existing.created else now,
        updated=now,
    )
    root = stick_models_dir()
    os.makedirs(root, exist_ok=True)
    with open(os.path.join(root, f"{mid}.json"), "w", encoding="utf-8") as f:
        json.dump(model.to_dict(), f, indent=2)
    return model


def delete_stick_model(model_id: str) -> bool:
    mid = slugify(model_id)
    path = os.path.join(stick_models_dir(), f"{mid}.json")
    if os.path.exists(path):
        os.remove(path)
        return True
    return False


# ---------------------------------------------------------------------------
# Reusable SVG Prop & Accessory Library
# ---------------------------------------------------------------------------

def get_svg_text(name: str) -> Optional[str]:
    """Return raw SVG text for *name*: checks custom sketches_dir() first, then BUILTIN_SVGS."""
    slug = canonical_prop_name(name)
    custom_path = os.path.join(sketches_dir(), f"{slug}.svg")
    if os.path.isfile(custom_path):
        try:
            with open(custom_path, "r", encoding="utf-8") as f:
                return f.read()
        except OSError:
            pass
    return BUILTIN_SVGS.get(slug)


def has_prop(name: str) -> bool:
    return get_svg_text(name) is not None


def save_svg_prop(name: str, svg_text: str) -> str:
    """Validate and save a reusable <svg> prop into sketches_dir(). Returns saved file path."""
    slug = canonical_prop_name(name)
    cleaned = _extract_svg_fragment(svg_text)
    if not cleaned:
        raise ValueError(f"Invalid SVG content for prop '{name}'.")
    # Validate XML parses cleanly
    ET.fromstring(cleaned)
    root = sketches_dir()
    os.makedirs(root, exist_ok=True)
    path = os.path.join(root, f"{slug}.svg")
    with open(path, "w", encoding="utf-8") as f:
        f.write(cleaned)
    _parse_svg_cached.cache_clear()
    return path


def delete_svg_prop(name: str) -> bool:
    slug = canonical_prop_name(name)
    path = os.path.join(sketches_dir(), f"{slug}.svg")
    if os.path.exists(path):
        os.remove(path)
        _parse_svg_cached.cache_clear()
        return True
    return False


def list_props() -> List[Dict]:
    """List all available props & accessories (built-in + custom saved SVGs)."""
    items: Dict[str, Dict] = {}
    for slug in sorted(BUILTIN_SVGS.keys()):
        items[slug] = {
            "id": slug,
            "source": "builtin",
            "slot": ACCESSORY_SLOTS.get(slug, "prop"),
            "svg": BUILTIN_SVGS[slug],
        }
    root = sketches_dir()
    if os.path.isdir(root):
        for fname in sorted(os.listdir(root)):
            if not fname.endswith(".svg"):
                continue
            slug = fname[:-4]
            try:
                with open(os.path.join(root, fname), "r", encoding="utf-8") as f:
                    svg_txt = f.read()
                items[slug] = {
                    "id": slug,
                    "source": "custom",
                    "slot": ACCESSORY_SLOTS.get(slug, "prop"),
                    "svg": svg_txt,
                }
            except OSError:
                continue
    return list(items.values())


def find_missing_props(names: Sequence[str]) -> List[str]:
    missing: List[str] = []
    seen = set()
    for n in names:
        slug = canonical_prop_name(n)
        if slug and slug not in seen and not has_prop(slug):
            seen.add(slug)
            missing.append(slug)
    return missing


def generate_svg_props_batch(names: Sequence[str]) -> Dict[str, str]:
    """Generate missing SVG outline-sketch props in ONE local `agy` CLI call and cache them forever.

    Returns dict mapping saved prop slug -> filepath.
    """
    from faceless_shorts import agy_cli

    missing = find_missing_props(names)
    if not missing:
        return {}
    if not agy_cli.available():
        raise RuntimeError("Local `agy` CLI is not installed — cannot generate new SVG props.")

    prompt = (
        "Generate minimal, clean hand-drawn outline-sketch SVG icons for a stick-figure cartoon video.\n"
        f"Items needed: {', '.join(missing)}\n\n"
        "RULES:\n"
        "- Return ONLY a single JSON object mapping each item slug (exact spelling from the list above) to its <svg> string.\n"
        "- Every SVG MUST use viewBox=\"0 0 100 100\" and only simple SVG primitives: "
        "<path>, <line>, <circle>, <ellipse>, <rect>, <polygon>, <polyline>.\n"
        "- Style: clean bold cartoon outline sketch matching a stickman drawing. "
        "Use stroke=\"currentColor\" (stroke-width 5 to 7) for main black ink lines, "
        "fill=\"paper\" or fill=\"none\" for interior shapes, and optional fill=\"accent\" or stroke=\"accent\" "
        "for 1 small highlight detail. NO gradients, NO filters, NO <text>, NO external links.\n"
        "- Keep each SVG compact (3 to 10 shapes, clearly recognizable at small sizes)."
    )
    data = agy_cli.write_json(prompt, system="You are a concise SVG vector icon designer. Output valid JSON only.")
    if not isinstance(data, dict):
        raise ValueError("agy CLI did not return a valid JSON object of SVGs.")

    saved: Dict[str, str] = {}
    for slug in missing:
        raw = data.get(slug) or data.get(slug.replace("_", " "))
        if isinstance(raw, str) and "<svg" in raw.lower():
            try:
                saved[slug] = save_svg_prop(slug, raw)
            except Exception:
                continue
    return saved


def build_svg_batch_prompt(missing_slugs: Sequence[str]) -> str:
    """Return the exact prompt used to generate missing SVG props/accessories in 1 agy call."""
    items = [canonical_prop_name(s) for s in missing_slugs if str(s).strip()]
    return (
        "Generate minimal, clean hand-drawn outline-sketch SVG icons for a stick-figure cartoon video.\n"
        f"Items needed: {', '.join(items)}\n\n"
        "RULES:\n"
        "- Return ONLY a single JSON object mapping each item slug to its <svg viewBox=\"0 0 100 100\"> string.\n"
        "- Use only simple SVG primitives (<path>, <line>, <circle>, <ellipse>, <rect>, <polygon>, <polyline>).\n"
        "- Bold cartoon black-ink outlines (stroke=\"currentColor\", stroke-width 5-7, fill=\"paper\" or \"none\", "
        "optional 1 accent detail using \"accent\")."
    )


_QUADRUPED_HINTS = (
    "wolf", "fox", "dog", "puppy", "cat", "kitten", "lion", "tiger", "bear",
    "horse", "pony", "elephant", "deer", "goat", "cow", "sheep", "rabbit", "bunny",
    "monkey", "panda", "zebra", "giraffe", "leopard", "cheetah", "donkey", "camel",
)
_WINGED_HINTS = (
    "crow", "raven", "owl", "eagle", "hawk", "bird", "parrot", "pigeon", "duck",
    "swan", "peacock", "dragon", "bat", "bee", "butterfly", "sparrow", "falcon",
)
_PROP_ACTOR_HINTS = (
    "ghost", "spirit", "car", "truck", "train", "cloud", "tree", "rock",
    "stone", "phone", "snake", "fish", "whale", "shark", "octopus", "sun", "moon",
)


def _infer_kind_from_cast(name: str, desc: str, char_hint: str = "") -> Tuple[str, str, str]:
    """Infer (my_models.kind, stick.character, rig) from character name, description, and scene character hint."""
    from faceless_shorts import stickman

    hint = slugify(char_hint) if char_hint else ""
    name_slug = slugify(name)
    blob = f"{name} {desc} {char_hint}".lower()

    # 1. Exact match against built-in or user-saved custom character archetypes (including creatures)
    for candidate in (hint, name_slug):
        if candidate and candidate != "prop":
            arch = get_custom_character(candidate)
            if arch:
                rig = str(arch.get("rig") or "biped")
                kind = "object" if rig != "biped" else "man"
                return kind, arch["id"], rig

    # 2. Explicit human character variant hint from SceneInspector / storyboard
    if hint and hint in stickman.CHARACTERS and hint != "default":
        hint_kind = {"girl": "girl", "kid": "boy", "lady": "woman"}.get(hint, "man")
        return hint_kind, hint, "biped"

    # 3. Non-humanoid creature / living-object keywords -> dedicated creature rig
    if any(re.search(rf"\b{re.escape(w)}\b", blob) for w in _QUADRUPED_HINTS):
        return "object", name_slug or "wolf", "quadruped"
    if any(re.search(rf"\b{re.escape(w)}\b", blob) for w in _WINGED_HINTS):
        return "object", name_slug or "crow", "winged"
    if any(re.search(rf"\b{re.escape(w)}\b", blob) for w in _PROP_ACTOR_HINTS):
        return "object", name_slug or "ghost", "prop_actor"

    # 4. Human role & gender/age inference
    if any(w in blob for w in ("doctor", "scientist", "surgeon", "nurse", "dr.", "dr ")):
        return ("woman" if any(w in blob for w in ("woman", "female", "lady", "she ", "her ")) else "man"), "doctor", "biped"
    if any(w in blob for w in ("chef", "cook", "baker")):
        return "man", "chef", "biped"
    if any(w in blob for w in ("robot", "android", "cyborg", "bot")):
        return "object", "robot", "biped"
    if any(w in blob for w in ("king", "queen", "prince", "princess", "royal")):
        return ("woman" if any(w in blob for w in ("queen", "princess")) else "man"), "royal", "biped"
    if any(w in blob for w in ("superhero", "hero")):
        return "man", "hero", "biped"
    if any(w in blob for w in ("boss", "ceo", "executive", "manager", "lawyer")):
        return "man", "boss", "biped"
    if any(w in blob for w in ("elder", "grandpa", "grandma", "old man", "old woman", "sage", "monk")):
        return "man", "elder", "biped"
    if any(w in blob for w in ("little girl", "young girl", "daughter", "girl")):
        return "girl", "girl", "biped"
    if any(w in blob for w in ("little boy", "young boy", "son", "kid", "child", "boy")):
        return "boy", "kid", "biped"
    if any(w in blob for w in ("woman", "female", "lady", "mom", "mother", "wife", "sister", "aunt", "she ", "her ")):
        return "woman", "lady", "biped"
    return "man", "default", "biped"


_SETTING_KEYWORDS: Sequence[Tuple[str, Tuple[str, ...]]] = (
    # Custom rich settings (can be generated as reusable SVGs via agy if not yet in backgrounds/)
    ("jungle", ("jungle", "rainforest", "dense forest")),
    ("forest", ("forest", "woods", "woodland")),
    ("village", ("village", "villagers", "hamlet", "countryside")),
    ("farm", ("farm", "barn", "pasture", "meadow", "flock", "sheepfold")),
    ("castle", ("castle", "palace", "fortress", "throne room", "kingdom")),
    ("desert", ("desert", "sand dunes", "oasis")),
    ("river", ("river", "riverbank", "stream", "pond", "lake")),
    ("cave", ("cave", "cavern", "den")),
    ("temple", ("temple", "shrine", "monastery")),
    ("market", ("market", "bazaar", "stall", "marketplace")),
    ("library", ("library", "bookshelves")),
    ("garden", ("garden", "backyard", "orchard")),
    # Built-in stickman.BACKGROUNDS
    ("cafe", ("cafe", "coffee shop", "chai", "tea stall", "diner", "restaurant")),
    ("shop", ("shop", "store", "storefront", "bakery", "pharmacy", "supermarket")),
    ("home", ("home", "living room", "bedroom", "house", "apartment", "couch", "sofa")),
    ("kitchen", ("kitchen", "stove", "dining")),
    ("office", ("office", "cubicle", "boardroom", "meeting room", "workplace")),
    ("school", ("school", "classroom", "chalkboard", "college", "university")),
    ("hospital", ("hospital", "clinic", "doctor's office", "ward")),
    ("gym", ("gym", "workout", "treadmill")),
    ("stage", ("stage", "spotlight", "auditorium", "theater", "theatre")),
    ("beach", ("beach", "ocean", "seaside", "shore")),
    ("mountains", ("mountain", "mountains", "hill", "hills", "hillside", "cliff", "peak", "valley")),
    ("space", ("space", "galaxy", "planet", "moon", "spaceship", "cosmos")),
    ("night", ("night", "midnight", "moonlight", "dark sky", "stars")),
    ("street", ("street", "road", "alley", "sidewalk", "city", "downtown")),
    ("park", ("park", "playground", "bench", "field")),
)


def _detect_background_slug(text_blob: str) -> Optional[str]:
    low = (text_blob or "").lower()
    if not low.strip():
        return None
    # Check any already-saved custom SVG backgrounds first
    for custom_bg in list_custom_backgrounds():
        cid = custom_bg["id"]
        phrase = cid.replace("_", " ")
        if re.search(rf"\b{re.escape(phrase)}\b", low):
            return cid
    for slug, keywords in _SETTING_KEYWORDS:
        if any(re.search(rf"\b{re.escape(kw)}\b", low) for kw in keywords):
            return slug
    return None


def enrich_script_stick_scenes(script_data: Dict) -> List[Dict]:
    """Auto-detect missing actors (including creatures like wolf/fox/crow), scene objects/props,
    and backgrounds (home/shop/jungle/mountains/...) from each scene's text & visual_prompt,
    returning updated `stick` dicts (one per scene) ready to be stored back into the storyboard."""
    from faceless_shorts import my_models, stickman

    raw_cast = script_data.get("cast") if isinstance(script_data.get("cast"), dict) else {}
    scenes = script_data.get("scenes") if isinstance(script_data.get("scenes"), list) else []
    visual_style = str(script_data.get("visual_style") or "")

    existing_models = my_models.all_models()
    model_by_lower = {m.name.strip().lower(): m for m in existing_models}
    for m in existing_models:
        model_by_lower.setdefault(m.id.lower(), m)

    # Candidate known props (non-wearable scene objects)
    known_scene_props = [
        slug for slug in sorted(BUILTIN_SVGS.keys())
        if slug not in ACCESSORY_SLOTS and len(slug) >= 3
    ]
    # Include custom saved props
    for custom_p in list_props():
        if custom_p.get("source") == "custom" and custom_p["id"] not in ACCESSORY_SLOTS and custom_p["id"] not in known_scene_props:
            known_scene_props.append(custom_p["id"])

    all_creature_words = tuple(_QUADRUPED_HINTS) + tuple(_WINGED_HINTS) + ("ghost", "dragon")
    last_bg: Optional[str] = _detect_background_slug(visual_style)
    enriched_sticks: List[Dict] = []

    for idx, sc in enumerate(scenes):
        if not isinstance(sc, dict):
            enriched_sticks.append({})
            continue
        orig_stick = dict(sc.get("stick") or {}) if isinstance(sc.get("stick"), dict) else {}
        text = str(sc.get("text") or "")
        vprompt = str(sc.get("visual_prompt") or "")
        speaker = str(sc.get("speaker") or "").strip()
        scene_blob = f"{vprompt} {text}"
        scene_low = scene_blob.lower()

        # 1. Background auto-detection (preserve explicit non-'none' background)
        cur_bg = str(orig_stick.get("background") or orig_stick.get("setting") or "").strip().lower()
        if not cur_bg or cur_bg == "none":
            detected_bg = _detect_background_slug(scene_blob) or last_bg
            if detected_bg:
                orig_stick["background"] = detected_bg
                last_bg = detected_bg
        else:
            last_bg = cur_bg

        # 2. Actors auto-detection (preserve existing actors, add missing mentioned characters/creatures)
        actors: List[Dict] = []
        seen_names = set()

        def _add_actor(name: str, char_hint: str = "", action_hint: str = "", extra: Optional[Dict] = None):
            nm = (name or "").strip()
            if not nm or nm.lower() in ("narrator", "voiceover", "vo", "main", "other"):
                return
            low_nm = nm.lower()
            if low_nm in seen_names or len(actors) >= 4:
                return
            seen_names.add(low_nm)
            desc = str(raw_cast.get(nm) or "")
            m_obj = model_by_lower.get(low_nm) or model_by_lower.get(slugify(nm))
            resolved_char = char_hint
            if not resolved_char and m_obj and (m_obj.stick or {}).get("character"):
                resolved_char = str(m_obj.stick["character"])
            if not resolved_char:
                _, resolved_char, _ = _infer_kind_from_cast(nm, desc, "")
            entry = dict(extra or {})
            entry["name"] = nm
            entry["character"] = resolved_char
            entry["action"] = action_hint or entry.get("action") or stickman.storyboard_for(text, idx).get("action", "talk")
            if "facing" not in entry:
                entry["facing"] = 1 if len(actors) == 0 else -1
            actors.append(entry)

        # Keep existing actors first
        for ac in (orig_stick.get("actors") or []):
            if isinstance(ac, dict) and (ac.get("name") or ac.get("model")):
                _add_actor(
                    str(ac.get("name") or ac.get("model")),
                    char_hint=str(ac.get("character") or ""),
                    action_hint=str(ac.get("action") or ""),
                    extra=ac,
                )

        # Ensure speaker is present
        if speaker:
            _add_actor(speaker, char_hint=str(orig_stick.get("character") or ""))

        # Add any cast member mentioned in visual_prompt or text
        for cname in raw_cast.keys():
            cn = str(cname).strip()
            if cn and cn.lower() not in ("narrator", "voiceover", "vo"):
                if re.search(rf"\b{re.escape(cn.lower())}\b", scene_low):
                    _add_actor(cn)

        # Add any saved model mentioned in visual_prompt or text
        for m in existing_models:
            m_char = (m.stick or {}).get("character") or ""
            is_actor_model = m.is_person or (m_char in stickman.CHARACTERS) or (get_custom_character(m_char or m.id) is not None)
            if is_actor_model and re.search(rf"\b{re.escape(m.name.strip().lower())}\b", scene_low):
                _add_actor(m.name, char_hint=m_char)

        # Add any creature keyword (wolf, fox, crow, lion, dragon, ghost...) mentioned in visual_prompt or text
        for cw in all_creature_words:
            if re.search(rf"\b{re.escape(cw)}s?\b", scene_low):
                _add_actor(cw.title(), char_hint=cw if get_custom_character(cw) else "")

        if actors:
            orig_stick["actors"] = actors
            if not orig_stick.get("action"):
                orig_stick["action"] = actors[0].get("action", "talk")

        # 3. Scene objects / props auto-detection (built-in + custom + common story props for 1-click agy creation)
        extra_story_props = (
            "campfire", "basket", "lantern", "tent", "fence", "well", "hut",
            "bridge", "chest", "axe", "rope", "barrel", "cart", "throne", "torch",
        )
        objs = [canonical_prop_name(str(o)) for o in (orig_stick.get("objects") or orig_stick.get("props") or []) if o]
        objs = [o for o in dict.fromkeys(objs) if o and o != "prop"]
        if len(objs) < 2:
            for prop_slug in list(known_scene_props) + list(extra_story_props):
                if len(objs) >= 2:
                    break
                if prop_slug in objs or prop_slug in seen_names:
                    continue
                phrase = prop_slug.replace("_", " ")
                if re.search(rf"\b{re.escape(phrase)}s?\b", scene_low):
                    objs.append(prop_slug)
        if objs:
            orig_stick["objects"] = objs

        enriched_sticks.append(orig_stick)

    return enriched_sticks


def analyze_script_assets(script_data: Dict) -> Dict:
    """Scan a script/storyboard JSON to auto-detect cast, props, and accessories, match them against
    the unified my_models + SVG library, and return structured JSON + agy prompts for anything missing."""
    from faceless_shorts import my_models

    existing_models = my_models.all_models()
    by_key: Dict[str, my_models.Model] = {}
    for m in existing_models:
        by_key[m.id.lower()] = m
        by_key[m.name.strip().lower()] = m
        by_key[slugify(m.name)] = m

    raw_cast = script_data.get("cast") if isinstance(script_data.get("cast"), dict) else {}
    raw_scenes = script_data.get("scenes") if isinstance(script_data.get("scenes"), list) else []
    enriched_sticks = enrich_script_stick_scenes(script_data)
    scenes = [
        ({**sc, "stick": enriched_sticks[i]} if isinstance(sc, dict) else sc)
        for i, sc in enumerate(raw_scenes)
    ]

    cast_order: List[str] = []
    cast_meta: Dict[str, Dict] = {}

    def _ensure_actor(raw_name: str, desc: str = "", char_hint: str = "") -> Optional[Dict]:
        nm = (raw_name or "").strip()
        if not nm or nm.lower() in ("narrator", "voiceover", "vo", "main", "other"):
            return None
        key = nm.lower()
        if key not in cast_meta:
            cast_order.append(key)
            cast_meta[key] = {
                "name": nm,
                "desc": desc.strip(),
                "char_hint": char_hint.strip().lower(),
                "accessories": [],
            }
        else:
            if desc.strip() and not cast_meta[key]["desc"]:
                cast_meta[key]["desc"] = desc.strip()
            if char_hint.strip():
                cast_meta[key]["char_hint"] = char_hint.strip().lower()
        return cast_meta[key]

    for cname, cdesc in raw_cast.items():
        _ensure_actor(str(cname), str(cdesc or ""))

    prop_slots: Dict[str, str] = {}

    def _record_prop(raw_slug: str, slot: str = "prop") -> None:
        s = canonical_prop_name(raw_slug)
        if not s or s == "prop":
            return
        if s not in prop_slots:
            prop_slots[s] = "accessory" if (slot == "accessory" or s in ACCESSORY_SLOTS) else "prop"

    for sc in scenes:
        if not isinstance(sc, dict):
            continue
        stick = sc.get("stick") if isinstance(sc.get("stick"), dict) else {}
        if sc.get("speaker"):
            _ensure_actor(str(sc["speaker"]), char_hint=str(stick.get("character") or ""))
        for obj in (stick.get("objects") or stick.get("props") or []):
            if obj:
                _record_prop(str(obj), "prop")
        for ac in (stick.get("actors") or []):
            if not isinstance(ac, dict):
                continue
            entry = _ensure_actor(
                str(ac.get("name") or ac.get("model") or ""),
                char_hint=str(ac.get("character") or ""),
            )
            for acc in (ac.get("accessories") or []):
                if acc:
                    slug = canonical_prop_name(str(acc))
                    _record_prop(slug, "accessory")
                    if entry is not None and slug not in entry["accessories"]:
                        entry["accessories"].append(slug)
            if ac.get("prop"):
                _record_prop(str(ac["prop"]), "prop")

    cast_items: List[Dict] = []
    auto_featuring: List[str] = []
    missing_models: List[Dict] = []

    for key in cast_order:
        info = cast_meta[key]
        matched = by_key.get(key) or by_key.get(slugify(info["name"]))
        kind, stick_char, rig = _infer_kind_from_cast(info["name"], info["desc"], info["char_hint"])
        arch_match = get_custom_character(stick_char)
        if matched:
            if matched.id not in auto_featuring:
                auto_featuring.append(matched.id)
            cast_items.append({
                "name": info["name"],
                "exists": True,
                "modelId": matched.id,
                "source": matched.source,
                "kind": matched.kind,
                "character": (matched.stick or {}).get("character", stick_char),
                "rig": rig,
                "accessories": list(dict.fromkeys(list((matched.stick or {}).get("accessories") or []) + info["accessories"])),
            })
        else:
            default_accent = (
                arch_match.get("accent_color")
                if arch_match and arch_match.get("accent_color")
                else ("#247EB8" if len(missing_models) % 2 else "#E23E34")
            )
            suggested_json = {
                "name": info["name"],
                "kind": kind,
                "rig": rig,
                "description": info["desc"] or f"{info['name']} ({rig if rig != 'biped' else kind})",
                "personality": info["desc"],
                "stick": {
                    "character": stick_char,
                    "accent_color": default_accent,
                    "scale": float(arch_match.get("scale", 1.0)) if arch_match else 1.0,
                    "accessories": info["accessories"],
                    "use_face_photo": False,
                },
            }
            suggested_prompt = (
                f"Create a clean, consistent {rig} character model for '{info['name']}' ({kind})"
                + (f": {info['desc']}" if info["desc"] else "")
                + (f", wearing {', '.join(info['accessories'])}" if info["accessories"] else "")
                + "."
            )
            item = {
                "name": info["name"],
                "exists": False,
                "modelId": None,
                "source": "missing",
                "kind": kind,
                "character": stick_char,
                "rig": rig,
                "accessories": info["accessories"],
                "suggestedJson": suggested_json,
                "suggestedPrompt": suggested_prompt,
            }
            cast_items.append(item)
            missing_models.append(item)

    prop_items: List[Dict] = []
    missing_props: List[str] = []
    for slug, slot in prop_slots.items():
        matched_obj = by_key.get(slug)
        if has_prop(slug):
            src = "builtin" if slug in BUILTIN_SVGS else "custom"
            prop_items.append({"slug": slug, "slot": slot, "exists": True, "source": src})
        elif matched_obj and not matched_obj.is_person:
            if matched_obj.id not in auto_featuring:
                auto_featuring.append(matched_obj.id)
            prop_items.append({"slug": slug, "slot": slot, "exists": True, "source": "model", "modelId": matched_obj.id})
        else:
            prop_items.append({"slug": slug, "slot": slot, "exists": False, "source": "missing"})
            missing_props.append(slug)

    # Scan scene backgrounds against built-in + custom SVG backgrounds catalogue
    from faceless_shorts import stickman
    bg_items: List[Dict] = []
    missing_bgs: List[str] = []
    seen_bgs = set()
    for sc in scenes:
        if not isinstance(sc, dict):
            continue
        stick = sc.get("stick") if isinstance(sc.get("stick"), dict) else {}
        raw_bg = str(stick.get("background") or stick.get("setting") or "").strip().lower()
        if not raw_bg or raw_bg == "none":
            continue
        bg_slug = slugify(raw_bg)
        if bg_slug in seen_bgs:
            continue
        seen_bgs.add(bg_slug)
        if bg_slug in stickman.BACKGROUNDS:
            bg_items.append({"slug": bg_slug, "exists": True, "source": "builtin"})
        elif get_background_svg(bg_slug) is not None:
            bg_items.append({"slug": bg_slug, "exists": True, "source": "custom"})
        else:
            bg_items.append({"slug": bg_slug, "exists": False, "source": "missing"})
            missing_bgs.append(bg_slug)

    return {
        "cast": cast_items,
        "props": prop_items,
        "backgrounds": bg_items,
        "enrichedSticks": enriched_sticks,
        "autoFeaturing": auto_featuring,
        "missingModels": missing_models,
        "missingProps": missing_props,
        "missingPropsJson": {slug: "<svg viewBox='0 0 100 100'>...</svg>" for slug in missing_props} if missing_props else None,
        "missingPropsPrompt": build_svg_batch_prompt(missing_props) if missing_props else None,
        "missingBackgrounds": missing_bgs,
        "missingBackgroundsJson": {slug: "<svg viewBox='0 0 1080 1260'>...</svg>" for slug in missing_bgs} if missing_bgs else None,
        "missingBackgroundsPrompt": build_background_batch_prompt(missing_bgs) if missing_bgs else None,
    }


def _extract_svg_fragment(text: str) -> str:
    m = re.search(r"<svg\b[^>]*>.*?</svg>", text or "", flags=re.IGNORECASE | re.DOTALL)
    return m.group(0).strip() if m else ""


# ---------------------------------------------------------------------------
# Pure-Python Lightweight SVG Renderer on Pillow (zero extra dependencies)
# ---------------------------------------------------------------------------

def _parse_color(
    val: Optional[str],
    ink: Tuple[int, int, int],
    accent: Tuple[int, int, int],
    paper: Tuple[int, int, int],
) -> Optional[Tuple[int, int, int]]:
    if not val:
        return None
    v = val.strip().lower()
    if v in ("none", "transparent"):
        return None
    if v in ("currentcolor", "black", "#000", "#000000", "ink"):
        return ink
    if v in ("accent", "red", "primary"):
        return accent
    if v in ("paper", "white", "#fff", "#ffffff"):
        return paper
    if v in ("bg_line", "line", "muted"):
        return (204, 196, 182)
    if v in ("bg_fill", "fill"):
        return (242, 237, 226)
    if v in ("bg_soft", "soft"):
        return (232, 225, 210)
    if v.startswith("#"):
        return hex_to_rgb(v, ink)
    return ink


def _parse_points(pts_str: str) -> List[Tuple[float, float]]:
    nums = [float(x) for x in re.findall(r"[-+]?(?:\d*\.\d+|\d+)", pts_str or "")]
    return [(nums[i], nums[i + 1]) for i in range(0, len(nums) - 1, 2)]


def _sample_cubic(p0, p1, p2, p3, steps: int = 12) -> List[Tuple[float, float]]:
    out = []
    for i in range(1, steps + 1):
        t = i / steps
        mt = 1.0 - t
        x = mt**3 * p0[0] + 3 * mt**2 * t * p1[0] + 3 * mt * t**2 * p2[0] + t**3 * p3[0]
        y = mt**3 * p0[1] + 3 * mt**2 * t * p1[1] + 3 * mt * t**2 * p2[1] + t**3 * p3[1]
        out.append((x, y))
    return out


def _sample_quad(p0, p1, p2, steps: int = 10) -> List[Tuple[float, float]]:
    out = []
    for i in range(1, steps + 1):
        t = i / steps
        mt = 1.0 - t
        x = mt**2 * p0[0] + 2 * mt * t * p1[0] + t**2 * p2[0]
        y = mt**2 * p0[1] + 2 * mt * t * p1[1] + t**2 * p2[1]
        out.append((x, y))
    return out


def _parse_path_d(d_str: str) -> List[Tuple[List[Tuple[float, float]], bool]]:
    """Parse common SVG path commands (M/L/H/V/C/Q/Z, upper & lower) into polylines."""
    tokens = re.findall(r"[MmLlHhVvCcQqZz]|[-+]?(?:\d*\.\d+|\d+)(?:[eE][-+]?\d+)?", d_str or "")
    subpaths: List[Tuple[List[Tuple[float, float]], bool]] = []
    pts: List[Tuple[float, float]] = []
    cx, cy = 0.0, 0.0
    sx, sy = 0.0, 0.0
    cmd = ""
    i = 0

    def num() -> float:
        nonlocal i
        v = float(tokens[i])
        i += 1
        return v

    while i < len(tokens):
        tok = tokens[i]
        if re.match(r"^[MmLlHhVvCcQqZz]$", tok):
            cmd = tok
            i += 1
            if cmd in ("Z", "z"):
                if pts:
                    subpaths.append((pts, True))
                    pts = []
                cx, cy = sx, sy
                continue
        if not cmd:
            break
        try:
            if cmd in ("M", "m"):
                if pts:
                    subpaths.append((pts, False))
                    pts = []
                nx, ny = num(), num()
                if cmd == "m":
                    nx, ny = cx + nx, cy + ny
                cx, cy = nx, ny
                sx, sy = cx, cy
                pts.append((cx, cy))
                cmd = "L" if cmd == "M" else "l"
            elif cmd in ("L", "l"):
                nx, ny = num(), num()
                if cmd == "l":
                    nx, ny = cx + nx, cy + ny
                cx, cy = nx, ny
                pts.append((cx, cy))
            elif cmd in ("H", "h"):
                nx = num()
                cx = cx + nx if cmd == "h" else nx
                pts.append((cx, cy))
            elif cmd in ("V", "v"):
                ny = num()
                cy = cy + ny if cmd == "v" else ny
                pts.append((cx, cy))
            elif cmd in ("C", "c"):
                x1, y1, x2, y2, x3, y3 = num(), num(), num(), num(), num(), num()
                if cmd == "c":
                    x1, y1 = cx + x1, cy + y1
                    x2, y2 = cx + x2, cy + y2
                    x3, y3 = cx + x3, cy + y3
                pts.extend(_sample_cubic((cx, cy), (x1, y1), (x2, y2), (x3, y3)))
                cx, cy = x3, y3
            elif cmd in ("Q", "q"):
                x1, y1, x2, y2 = num(), num(), num(), num()
                if cmd == "q":
                    x1, y1 = cx + x1, cy + y1
                    x2, y2 = cx + x2, cy + y2
                pts.extend(_sample_quad((cx, cy), (x1, y1), (x2, y2)))
                cx, cy = x2, y2
            else:
                break
        except (IndexError, ValueError):
            break
    if pts:
        subpaths.append((pts, False))
    return subpaths


@lru_cache(maxsize=256)
def _parse_svg_cached(svg_text: str) -> Tuple[Tuple[float, float, float, float], List[Tuple[str, Dict[str, str]]]]:
    root = ET.fromstring(svg_text)
    vb = [float(x) for x in re.findall(r"[-+]?(?:\d*\.\d+|\d+)", root.attrib.get("viewBox", "0 0 100 100"))]
    if len(vb) != 4 or vb[2] <= 0 or vb[3] <= 0:
        vb = [0.0, 0.0, 100.0, 100.0]
    shapes: List[Tuple[str, Dict[str, str]]] = []
    for elem in root.iter():
        tag = elem.tag.split("}")[-1].lower()
        if tag in ("line", "circle", "ellipse", "rect", "polygon", "polyline", "path"):
            shapes.append((tag, dict(elem.attrib)))
    return (vb[0], vb[1], vb[2], vb[3]), shapes


def draw_svg_prop(
    d: ImageDraw.ImageDraw,
    name: str,
    cx: float,
    cy: float,
    size: float,
    *,
    ink: Tuple[int, int, int] = (28, 28, 32),
    accent: Tuple[int, int, int] = (212, 64, 50),
    paper: Tuple[int, int, int] = (250, 247, 240),
    flip_x: bool = False,
) -> bool:
    """Draw a reusable SVG prop centered at (cx, cy) with bounding width/height *size* (canvas px).

    Returns True if drawn, False if no SVG exists for *name*.
    """
    svg_text = get_svg_text(name)
    if not svg_text or size <= 2:
        return False
    try:
        (vx, vy, vw, vh), shapes = _parse_svg_cached(svg_text)
    except Exception:
        return False

    scale = size / max(vw, vh)
    ox = cx - (vw * scale) / 2.0
    oy = cy - (vh * scale) / 2.0

    def tx(x: float) -> float:
        nx = (x - vx)
        if flip_x:
            nx = vw - nx
        return ox + nx * scale

    def ty(y: float) -> float:
        return oy + (y - vy) * scale

    for tag, attr in shapes:
        fill = _parse_color(attr.get("fill"), ink, accent, paper)
        stroke = _parse_color(attr.get("stroke"), ink, accent, paper)
        sw = max(2, int(round(float(attr.get("stroke-width", "5")) * scale)))

        if tag == "line":
            x1, y1 = tx(float(attr.get("x1", 0))), ty(float(attr.get("y1", 0)))
            x2, y2 = tx(float(attr.get("x2", 0))), ty(float(attr.get("y2", 0)))
            if stroke:
                d.line([(x1, y1), (x2, y2)], fill=stroke, width=sw)
        elif tag == "circle":
            rx = float(attr.get("r", 0)) * scale
            pcx, pcy = tx(float(attr.get("cx", 0))), ty(float(attr.get("cy", 0)))
            box = [pcx - rx, pcy - rx, pcx + rx, pcy + rx]
            d.ellipse(box, fill=fill, outline=stroke, width=sw if stroke else 0)
        elif tag == "ellipse":
            rx = float(attr.get("rx", 0)) * scale
            ry = float(attr.get("ry", 0)) * scale
            pcx, pcy = tx(float(attr.get("cx", 0))), ty(float(attr.get("cy", 0)))
            box = [pcx - rx, pcy - ry, pcx + rx, pcy + ry]
            d.ellipse(box, fill=fill, outline=stroke, width=sw if stroke else 0)
        elif tag == "rect":
            x = float(attr.get("x", 0))
            y = float(attr.get("y", 0))
            w = float(attr.get("width", 0))
            h = float(attr.get("height", 0))
            r = float(attr.get("rx", attr.get("ry", 0))) * scale
            x0, x1 = sorted((tx(x), tx(x + w)))
            y0, y1 = sorted((ty(y), ty(y + h)))
            if r > 0:
                d.rounded_rectangle([x0, y0, x1, y1], radius=r, fill=fill, outline=stroke, width=sw if stroke else 0)
            else:
                d.rectangle([x0, y0, x1, y1], fill=fill, outline=stroke, width=sw if stroke else 0)
        elif tag in ("polygon", "polyline"):
            pts = [(tx(px), ty(py)) for px, py in _parse_points(attr.get("points", ""))]
            if len(pts) >= 2:
                if tag == "polygon" and fill and len(pts) >= 3:
                    d.polygon(pts, fill=fill)
                if stroke:
                    line_pts = pts + [pts[0]] if tag == "polygon" else pts
                    d.line(line_pts, fill=stroke, width=sw, joint="curve")
        elif tag == "path":
            for raw_pts, closed in _parse_path_d(attr.get("d", "")):
                pts = [(tx(px), ty(py)) for px, py in raw_pts]
                if len(pts) < 2:
                    continue
                if closed and fill and len(pts) >= 3:
                    d.polygon(pts, fill=fill)
                if stroke:
                    line_pts = pts + [pts[0]] if closed else pts
                    d.line(line_pts, fill=stroke, width=sw, joint="curve")
    return True


def draw_svg_text(
    d: ImageDraw.ImageDraw,
    svg_text: str,
    cx: float,
    cy: float,
    width: float,
    height: float,
    *,
    ink: Tuple[int, int, int] = (28, 28, 32),
    accent: Tuple[int, int, int] = (212, 64, 50),
    paper: Tuple[int, int, int] = (250, 247, 240),
    flip_x: bool = False,
) -> bool:
    """Render an arbitrary validated <svg> string into a box centered at (cx, cy) of (width, height)."""
    if not svg_text or width <= 2 or height <= 2:
        return False
    try:
        (vx, vy, vw, vh), shapes = _parse_svg_cached(svg_text)
    except Exception:
        return False
    sx = width / vw
    sy = height / vh
    s_avg = (sx + sy) * 0.5
    ox = cx - width / 2.0
    oy = cy - height / 2.0

    def tx(x: float) -> float:
        nx = (x - vx)
        if flip_x:
            nx = vw - nx
        return ox + nx * sx

    def ty(y: float) -> float:
        return oy + (y - vy) * sy

    for tag, attr in shapes:
        fill = _parse_color(attr.get("fill"), ink, accent, paper)
        stroke = _parse_color(attr.get("stroke"), ink, accent, paper)
        sw = max(2, int(round(float(attr.get("stroke-width", "5")) * s_avg)))

        if tag == "line":
            if stroke:
                d.line([(tx(float(attr.get("x1", 0))), ty(float(attr.get("y1", 0)))),
                        (tx(float(attr.get("x2", 0))), ty(float(attr.get("y2", 0))))], fill=stroke, width=sw)
        elif tag == "circle":
            rx = float(attr.get("r", 0)) * sx
            ry = float(attr.get("r", 0)) * sy
            pcx, pcy = tx(float(attr.get("cx", 0))), ty(float(attr.get("cy", 0)))
            d.ellipse([pcx - rx, pcy - ry, pcx + rx, pcy + ry], fill=fill, outline=stroke, width=sw if stroke else 0)
        elif tag == "ellipse":
            rx = float(attr.get("rx", 0)) * sx
            ry = float(attr.get("ry", 0)) * sy
            pcx, pcy = tx(float(attr.get("cx", 0))), ty(float(attr.get("cy", 0)))
            d.ellipse([pcx - rx, pcy - ry, pcx + rx, pcy + ry], fill=fill, outline=stroke, width=sw if stroke else 0)
        elif tag == "rect":
            x, y = float(attr.get("x", 0)), float(attr.get("y", 0))
            w, h = float(attr.get("width", 0)), float(attr.get("height", 0))
            r = float(attr.get("rx", attr.get("ry", 0))) * s_avg
            x0, x1 = sorted((tx(x), tx(x + w)))
            y0, y1 = sorted((ty(y), ty(y + h)))
            if r > 0:
                d.rounded_rectangle([x0, y0, x1, y1], radius=r, fill=fill, outline=stroke, width=sw if stroke else 0)
            else:
                d.rectangle([x0, y0, x1, y1], fill=fill, outline=stroke, width=sw if stroke else 0)
        elif tag in ("polygon", "polyline"):
            pts = [(tx(px), ty(py)) for px, py in _parse_points(attr.get("points", ""))]
            if len(pts) >= 2:
                if tag == "polygon" and fill and len(pts) >= 3:
                    d.polygon(pts, fill=fill)
                if stroke:
                    d.line(pts + [pts[0]] if tag == "polygon" else pts, fill=stroke, width=sw, joint="curve")
        elif tag == "path":
            for raw_pts, closed in _parse_path_d(attr.get("d", "")):
                pts = [(tx(px), ty(py)) for px, py in raw_pts]
                if len(pts) < 2:
                    continue
                if closed and fill and len(pts) >= 3:
                    d.polygon(pts, fill=fill)
                if stroke:
                    d.line(pts + [pts[0]] if closed else pts, fill=stroke, width=sw, joint="curve")
    return True


# ---------------------------------------------------------------------------
# Permanent Custom SVG Background Scenes Catalogue
# ---------------------------------------------------------------------------

def get_background_svg(name: str) -> Optional[str]:
    slug = slugify(name)
    path = os.path.join(backgrounds_dir(), f"{slug}.svg")
    if os.path.isfile(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return f.read()
        except OSError:
            pass
    return None


def save_background_svg(name: str, svg_text: str) -> str:
    slug = slugify(name)
    cleaned = _extract_svg_fragment(svg_text)
    if not cleaned:
        raise ValueError(f"Invalid SVG content for background '{name}'.")
    ET.fromstring(cleaned)
    root = backgrounds_dir()
    os.makedirs(root, exist_ok=True)
    path = os.path.join(root, f"{slug}.svg")
    with open(path, "w", encoding="utf-8") as f:
        f.write(cleaned)
    _parse_svg_cached.cache_clear()
    return path


def list_custom_backgrounds() -> List[Dict]:
    root = backgrounds_dir()
    if not os.path.isdir(root):
        return []
    out: List[Dict] = []
    for fname in sorted(os.listdir(root)):
        if not fname.endswith(".svg"):
            continue
        slug = fname[:-4]
        try:
            with open(os.path.join(root, fname), "r", encoding="utf-8") as f:
                out.append({"id": slug, "source": "custom", "svg": f.read()})
        except OSError:
            continue
    return out


def draw_svg_background(d: ImageDraw.ImageDraw, slug: str, width: float, height: float) -> bool:
    svg_txt = get_background_svg(slug)
    if not svg_txt:
        return False
    return draw_svg_text(
        d, svg_txt, width / 2.0, height / 2.0, width, height,
        ink=(204, 196, 182), accent=(224, 188, 178), paper=(250, 247, 240),
    )


def build_background_batch_prompt(slugs: Sequence[str]) -> str:
    items = [slugify(s) for s in slugs if str(s).strip()]
    return (
        "Generate minimal, soft pencil-sketch SVG background scenes for a vertical 9:16 stick-figure cartoon.\n"
        f"Background scenes needed: {', '.join(items)}\n\n"
        "RULES:\n"
        "- Return ONLY a single JSON object mapping each scene slug to its <svg viewBox=\"0 0 1080 1260\"> string.\n"
        "- The ground line sits at y=1260 and the top headline sits at y=0..280, so place architectural/scenic details in y=280..1260.\n"
        "- Use ONLY simple SVG primitives (<rect>, <line>, <circle>, <ellipse>, <polygon>, <polyline>, <path>).\n"
        "- Use soft subtle tones so foreground black-ink stick figures always pop: "
        "stroke=\"bg_line\" (stroke-width 5 to 8), fill=\"bg_fill\" or fill=\"bg_soft\" or fill=\"paper\" or fill=\"none\".\n"
        "- Keep each background clean and recognizable (6 to 18 shapes, NO text, NO gradients)."
    )


def generate_backgrounds_batch(slugs: Sequence[str]) -> Dict[str, str]:
    """Generate missing SVG background scenes in ONE local `agy` CLI call and save them permanently."""
    from faceless_shorts import agy_cli
    from faceless_shorts import stickman

    missing = [slugify(s) for s in slugs if str(s).strip() and slugify(s) not in stickman.BACKGROUNDS and get_background_svg(s) is None]
    missing = list(dict.fromkeys(missing))
    if not missing:
        return {}
    if not agy_cli.available():
        raise RuntimeError("Local `agy` CLI is not installed — cannot generate new SVG backgrounds.")

    data = agy_cli.write_json(
        build_background_batch_prompt(missing),
        system="You are a clean minimal SVG comic background illustrator. Output valid JSON only.",
    )
    if not isinstance(data, dict):
        raise ValueError("agy CLI did not return a valid JSON object of background SVGs.")

    saved: Dict[str, str] = {}
    for slug in missing:
        raw = data.get(slug) or data.get(slug.replace("_", " "))
        if isinstance(raw, str) and "<svg" in raw.lower():
            try:
                saved[slug] = save_background_svg(slug, raw)
            except Exception:
                continue
    return saved


# ---------------------------------------------------------------------------
# Permanent Custom Stickman Character Archetypes & Non-Humanoid Rig Catalogue
# ---------------------------------------------------------------------------

RIG_TYPES = ("biped", "quadruped", "winged", "prop_actor")

# Built-in non-humanoid starter creatures (all facing RIGHT in viewBox="0 0 100 100").
# Any other creature (elephant, dragon, shark, talking_car, lion, etc.) is generated on demand
# by `agy` CLI via generate_character_archetype_and_model() and saved permanently in characters_dir().
BUILTIN_CREATURES: Dict[str, Dict] = {
    "wolf": {
        "id": "wolf",
        "label": "Wolf",
        "rig": "quadruped",
        "base_character": "default",
        "accent_color": "#5B6472",
        "scale": 0.95,
        "proportions": {"body_len": 1.18, "leg_len": 1.0, "neck_len": 0.72, "head_scale": 1.05},
        "head_svg": (
            '<svg viewBox="0 0 100 100">'
            '<polygon points="28,36 22,8 48,26" fill="accent" stroke="currentColor" stroke-width="5"/>'
            '<polygon points="44,32 48,6 64,28" fill="accent" stroke="currentColor" stroke-width="5"/>'
            '<polygon points="20,56 30,28 62,30 92,46 88,62 62,68 26,68" fill="paper" stroke="currentColor" stroke-width="5"/>'
            '<circle cx="90" cy="48" r="6" fill="currentColor"/>'
            '<polyline points="20,56 12,48 22,42" fill="none" stroke="currentColor" stroke-width="4"/>'
            '</svg>'
        ),
        "body_svg": (
            '<svg viewBox="0 0 100 100">'
            '<path d="M 14,52 Q 36,30 78,34 Q 92,44 86,62 Q 52,68 18,64 Z" fill="paper" stroke="currentColor" stroke-width="5"/>'
            '<polyline points="72,36 82,46 74,54 84,60" fill="none" stroke="currentColor" stroke-width="4"/>'
            '</svg>'
        ),
        "tail_svg": (
            '<svg viewBox="0 0 100 100">'
            '<path d="M 92,50 Q 58,24 22,38 Q 8,48 16,62 Q 52,66 92,54 Z" fill="accent" stroke="currentColor" stroke-width="5"/>'
            '</svg>'
        ),
    },
    "fox": {
        "id": "fox",
        "label": "Fox",
        "rig": "quadruped",
        "base_character": "default",
        "accent_color": "#D95D24",
        "scale": 0.84,
        "proportions": {"body_len": 1.08, "leg_len": 0.88, "neck_len": 0.68, "head_scale": 0.98},
        "head_svg": (
            '<svg viewBox="0 0 100 100">'
            '<polygon points="24,38 14,6 46,28" fill="accent" stroke="currentColor" stroke-width="5"/>'
            '<polygon points="44,32 52,6 66,30" fill="accent" stroke="currentColor" stroke-width="5"/>'
            '<polygon points="18,56 32,30 62,32 94,50 64,66 24,66" fill="accent" stroke="currentColor" stroke-width="5"/>'
            '<polygon points="44,54 94,50 64,66 42,64" fill="paper" stroke="currentColor" stroke-width="4"/>'
            '<circle cx="92" cy="50" r="5" fill="currentColor"/>'
            '</svg>'
        ),
        "body_svg": (
            '<svg viewBox="0 0 100 100">'
            '<path d="M 16,52 Q 40,34 80,38 Q 90,48 84,62 Q 48,68 18,62 Z" fill="accent" stroke="currentColor" stroke-width="5"/>'
            '</svg>'
        ),
        "tail_svg": (
            '<svg viewBox="0 0 100 100">'
            '<path d="M 92,52 Q 58,20 14,34 Q 4,50 18,68 Q 56,70 92,56 Z" fill="accent" stroke="currentColor" stroke-width="5"/>'
            '<polygon points="14,34 32,38 30,64 18,68 6,50" fill="paper" stroke="currentColor" stroke-width="4"/>'
            '</svg>'
        ),
    },
    "dog": {
        "id": "dog",
        "label": "Dog",
        "rig": "quadruped",
        "base_character": "default",
        "accent_color": "#B87A3D",
        "scale": 0.86,
        "proportions": {"body_len": 1.05, "leg_len": 0.88, "neck_len": 0.65, "head_scale": 1.0},
        "head_svg": (
            '<svg viewBox="0 0 100 100">'
            '<ellipse cx="50" cy="48" rx="28" ry="24" fill="paper" stroke="currentColor" stroke-width="5"/>'
            '<rect x="60" y="42" width="32" height="20" rx="9" fill="paper" stroke="currentColor" stroke-width="5"/>'
            '<path d="M 28,36 Q 14,50 20,74 Q 32,74 36,52 Z" fill="accent" stroke="currentColor" stroke-width="5"/>'
            '<circle cx="90" cy="48" r="5.5" fill="currentColor"/>'
            '</svg>'
        ),
        "body_svg": (
            '<svg viewBox="0 0 100 100">'
            '<rect x="16" y="34" width="68" height="32" rx="16" fill="paper" stroke="currentColor" stroke-width="5"/>'
            '<line x1="72" y1="34" x2="72" y2="66" stroke="accent" stroke-width="7"/>'
            '</svg>'
        ),
        "tail_svg": (
            '<svg viewBox="0 0 100 100">'
            '<path d="M 92,58 Q 62,48 44,24" fill="none" stroke="currentColor" stroke-width="8"/>'
            '</svg>'
        ),
    },
    "cat": {
        "id": "cat",
        "label": "Cat",
        "rig": "quadruped",
        "base_character": "default",
        "accent_color": "#E08B26",
        "scale": 0.72,
        "proportions": {"body_len": 1.0, "leg_len": 0.78, "neck_len": 0.58, "head_scale": 0.96},
        "head_svg": (
            '<svg viewBox="0 0 100 100">'
            '<polygon points="28,38 24,10 48,28" fill="accent" stroke="currentColor" stroke-width="5"/>'
            '<polygon points="52,28 72,10 74,38" fill="accent" stroke="currentColor" stroke-width="5"/>'
            '<circle cx="52" cy="52" r="26" fill="paper" stroke="currentColor" stroke-width="5"/>'
            '<line x1="76" y1="50" x2="96" y2="46" stroke="currentColor" stroke-width="3.5"/>'
            '<line x1="76" y1="56" x2="96" y2="58" stroke="currentColor" stroke-width="3.5"/>'
            '<polygon points="74,48 80,52 74,56" fill="accent"/>'
            '</svg>'
        ),
        "body_svg": (
            '<svg viewBox="0 0 100 100">'
            '<ellipse cx="50" cy="50" rx="34" ry="18" fill="paper" stroke="currentColor" stroke-width="5"/>'
            '</svg>'
        ),
        "tail_svg": (
            '<svg viewBox="0 0 100 100">'
            '<path d="M 92,62 Q 52,66 44,34 Q 40,14 58,14" fill="none" stroke="currentColor" stroke-width="7"/>'
            '</svg>'
        ),
    },
    "crow": {
        "id": "crow",
        "label": "Crow",
        "rig": "winged",
        "base_character": "default",
        "accent_color": "#262B35",
        "scale": 0.76,
        "proportions": {"body_len": 0.95, "wing_len": 1.15, "head_scale": 0.9},
        "head_svg": (
            '<svg viewBox="0 0 100 100">'
            '<circle cx="46" cy="50" r="24" fill="accent" stroke="currentColor" stroke-width="5"/>'
            '<polygon points="68,42 96,52 68,60" fill="paper" stroke="currentColor" stroke-width="5"/>'
            '</svg>'
        ),
        "body_svg": (
            '<svg viewBox="0 0 100 100">'
            '<ellipse cx="50" cy="52" rx="32" ry="22" fill="accent" stroke="currentColor" stroke-width="5"/>'
            '</svg>'
        ),
        "wing_svg": (
            '<svg viewBox="0 0 100 100">'
            '<path d="M 16,60 Q 48,14 92,26 Q 74,64 16,64 Z" fill="accent" stroke="currentColor" stroke-width="5"/>'
            '</svg>'
        ),
        "tail_svg": (
            '<svg viewBox="0 0 100 100">'
            '<polygon points="90,50 16,32 24,68" fill="accent" stroke="currentColor" stroke-width="5"/>'
            '</svg>'
        ),
    },
    "owl": {
        "id": "owl",
        "label": "Owl",
        "rig": "winged",
        "base_character": "default",
        "accent_color": "#8C6239",
        "scale": 0.8,
        "proportions": {"body_len": 0.9, "wing_len": 1.1, "head_scale": 1.05},
        "head_svg": (
            '<svg viewBox="0 0 100 100">'
            '<polygon points="24,34 18,12 42,28" fill="accent" stroke="currentColor" stroke-width="5"/>'
            '<polygon points="58,28 82,12 76,34" fill="accent" stroke="currentColor" stroke-width="5"/>'
            '<circle cx="50" cy="52" r="28" fill="paper" stroke="currentColor" stroke-width="5"/>'
            '<polygon points="54,52 66,58 54,64" fill="accent" stroke="currentColor" stroke-width="4"/>'
            '</svg>'
        ),
        "body_svg": (
            '<svg viewBox="0 0 100 100">'
            '<ellipse cx="50" cy="54" rx="28" ry="30" fill="accent" stroke="currentColor" stroke-width="5"/>'
            '<ellipse cx="56" cy="58" rx="16" ry="20" fill="paper" stroke="currentColor" stroke-width="4"/>'
            '</svg>'
        ),
        "wing_svg": (
            '<svg viewBox="0 0 100 100">'
            '<path d="M 18,58 Q 48,18 90,34 Q 72,70 18,64 Z" fill="accent" stroke="currentColor" stroke-width="5"/>'
            '</svg>'
        ),
        "tail_svg": (
            '<svg viewBox="0 0 100 100">'
            '<polygon points="88,50 22,38 28,66" fill="accent" stroke="currentColor" stroke-width="5"/>'
            '</svg>'
        ),
    },
    "ghost": {
        "id": "ghost",
        "label": "Ghost",
        "rig": "prop_actor",
        "base_character": "default",
        "accent_color": "#60A5FA",
        "scale": 0.92,
        "has_arms": True,
        "body_svg": (
            '<svg viewBox="0 0 100 100">'
            '<path d="M 22,86 L 22,42 Q 22,12 50,12 Q 78,12 78,42 L 78,86 L 66,76 L 54,88 L 42,76 L 30,88 Z" fill="paper" stroke="currentColor" stroke-width="5"/>'
            '</svg>'
        ),
    },
}


def get_custom_character(slug: str) -> Optional[Dict]:
    key = slugify(slug)
    path = os.path.join(characters_dir(), f"{key}.json")
    if os.path.isfile(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                data.setdefault("rig", "biped")
                return data
        except Exception:
            pass
    if key in BUILTIN_CREATURES:
        return dict(BUILTIN_CREATURES[key])
    return None


def save_custom_character(
    slug: str,
    *,
    label: str = "",
    rig: str = "biped",
    base_character: str = "default",
    accent_color: str = "#E23E34",
    scale: float = 1.0,
    torso_svg: str = "",
    head_svg: str = "",
    body_svg: str = "",
    tail_svg: str = "",
    wing_svg: str = "",
    proportions: Optional[Dict[str, float]] = None,
    has_arms: bool = False,
) -> Dict:
    key = slugify(slug)
    safe_rig = rig if rig in RIG_TYPES else "biped"
    svgs: Dict[str, str] = {}
    for field_name, raw in (
        ("torso_svg", torso_svg),
        ("head_svg", head_svg),
        ("body_svg", body_svg),
        ("tail_svg", tail_svg),
        ("wing_svg", wing_svg),
    ):
        cleaned = _extract_svg_fragment(raw) if raw else ""
        if cleaned:
            ET.fromstring(cleaned)
        svgs[field_name] = cleaned

    payload: Dict = {
        "id": key,
        "label": (label or key.replace("_", " ").title())[:40],
        "rig": safe_rig,
        "base_character": base_character or "default",
        "accent_color": accent_color or "#E23E34",
        "scale": max(0.5, min(1.5, float(scale or 1.0))),
        **svgs,
    }
    if proportions and isinstance(proportions, dict):
        payload["proportions"] = {
            str(k): max(0.4, min(2.0, float(v)))
            for k, v in proportions.items()
            if isinstance(v, (int, float))
        }
    if has_arms:
        payload["has_arms"] = True

    root = characters_dir()
    os.makedirs(root, exist_ok=True)
    with open(os.path.join(root, f"{key}.json"), "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    _parse_svg_cached.cache_clear()
    return payload


def list_custom_characters() -> List[Dict]:
    seen = set()
    out: List[Dict] = []
    root = characters_dir()
    if os.path.isdir(root):
        for fname in sorted(os.listdir(root)):
            if not fname.endswith(".json"):
                continue
            try:
                with open(os.path.join(root, fname), "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict) and data.get("id"):
                    data.setdefault("rig", "biped")
                    seen.add(data["id"])
                    out.append(data)
            except Exception:
                continue
    for cid, spec in BUILTIN_CREATURES.items():
        if cid not in seen:
            out.append(dict(spec))
    return out


def generate_character_archetype_and_model(
    name: str,
    kind: str = "man",
    description: str = "",
    personality: str = "",
    accessories: Sequence[str] = (),
) -> Dict:
    """Ask local `agy` CLI to design a reusable character archetype (humanoid biped OR animal/creature rig
    such as quadruped, winged, or prop_actor with modular SVG parts), save it permanently to characters_dir(),
    and create the unified model in my_models."""
    from faceless_shorts import agy_cli, my_models

    if not agy_cli.available():
        raise RuntimeError("Local `agy` CLI is not installed — cannot generate custom stickman character.")

    arch_slug = slugify(name)
    base_char = {"woman": "lady", "boy": "kid", "girl": "girl"}.get(kind, "default")
    prompt = (
        f"Design a reusable comic stick-art character archetype for '{name}' (hint kind: {kind}).\n"
        f"Description: {description or personality or name}\n\n"
        "FIRST choose the best skeletal rig family in \"rig\":\n"
        "- \"biped\": humans, robots, humanoids standing on 2 legs.\n"
        "- \"quadruped\": 4-legged animals (wolf, dog, fox, cat, lion, horse, elephant, deer, bear, tiger, goat, etc.).\n"
        "- \"winged\": birds, dragons, bats, bees, butterflies.\n"
        "- \"prop_actor\": living/talking objects or limbless creatures (talking car, ghost, cloud, tree, phone, rock, fish, snake).\n\n"
        "Return ONLY a single JSON object with keys:\n"
        "- \"rig\": one of \"biped\", \"quadruped\", \"winged\", \"prop_actor\"\n"
        "- \"accent_color\": hex color string (e.g. \"#5B6472\")\n"
        "- \"scale\": number 0.65 to 1.25 (relative to a human stickman)\n"
        "- \"proportions\": optional object with numbers like {\"body_len\": 1.1, \"leg_len\": 1.0, \"neck_len\": 0.7, \"head_scale\": 1.0}\n"
        "- \"has_arms\": boolean (only for prop_actor if it should wave tiny cartoon arms)\n"
        "- ALL SVGs must use viewBox=\"0 0 100 100\", facing RIGHT, stroke=\"currentColor\" stroke-width=\"5\", fill=\"paper\" or \"accent\", 2-8 simple shapes (<path>, <line>, <circle>, <ellipse>, <rect>, <polygon>, <polyline>). NO text, NO gradients.\n"
        "- For \"biped\": provide \"torso_svg\" (outfit/coat/vest) and optional \"head_svg\" (hair/hat/helmet).\n"
        "- For \"quadruped\": provide \"head_svg\" (snout/ears facing right, neck attaches near left-bottom x=25 y=65), \"body_svg\" (horizontal torso), and \"tail_svg\" (tail attaching at right edge x=92 y=52 extending left).\n"
        "- For \"winged\": provide \"head_svg\" (beak/head facing right), \"body_svg\" (oval body), \"wing_svg\" (wing attaching at x=16 y=60 sweeping up-right), and \"tail_svg\".\n"
        "- For \"prop_actor\": provide \"body_svg\" (the whole expressive silhouette centered in 0..100, eyes & mouth will be drawn on its upper-front automatically)."
    )
    data = agy_cli.write_json(prompt, system="You are a concise SVG cartoon character & rig designer. Output valid JSON only.")
    if not isinstance(data, dict):
        raise ValueError("agy CLI did not return a valid character archetype JSON.")

    accent = str(data.get("accent_color") or "#247EB8").strip()
    rig = str(data.get("rig") or "biped").strip().lower()
    if rig not in RIG_TYPES:
        rig = "biped"
    arch = save_custom_character(
        arch_slug,
        label=name,
        rig=rig,
        base_character=base_char,
        accent_color=accent,
        scale=float(data.get("scale") or 1.0),
        torso_svg=str(data.get("torso_svg") or ""),
        head_svg=str(data.get("head_svg") or ""),
        body_svg=str(data.get("body_svg") or ""),
        tail_svg=str(data.get("tail_svg") or ""),
        wing_svg=str(data.get("wing_svg") or ""),
        proportions=data.get("proportions") if isinstance(data.get("proportions"), dict) else None,
        has_arms=bool(data.get("has_arms", False)),
    )
    model_kind = "object" if rig != "biped" else kind
    model = my_models.add_stickman(
        name=name,
        kind=model_kind,
        description=description or personality,
        personality=personality,
        stick={
            "character": arch["id"],
            "accent_color": arch["accent_color"],
            "scale": arch.get("scale", 1.0),
            "accessories": list(accessories),
            "use_face_photo": False,
        },
    )
    return {"archetype": arch, "model": model.to_json()}
