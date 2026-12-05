"""
Command Line Interface for Faceless Shorts.
Author: su6osec (https://github.com/su6osec)
"""

import argparse
import json
import os
import subprocess
import sys
from rich.console import Console
from rich.table import Table
from rich.panel import Panel

from faceless_shorts.config import (
    VOICES,
    SUBTITLE_STYLES,
    SUBTITLE_POSITIONS,
    ART_STYLES,
    ART_STYLE_CATEGORIES,
    TRANSITIONS,
    DEFAULT_TRANSITION,
    LANGUAGES,
    DEFAULT_LANGUAGE,
    QUALITY_PROFILES,
    DEFAULT_QUALITY,
    IMAGE_ENGINES,
    DEFAULT_IMAGE_ENGINE,
    MFLUX_MODELS,
    VIDEO_ENGINES,
    DEFAULT_VIDEO_ENGINE,
    SCRIPT_ENGINES,
    DEFAULT_SCRIPT_ENGINE,
    GEMINI_TEXT_MODELS,
    TTS_ENGINES,
    DEFAULT_TTS_ENGINE,
    GEMINI_VOICES,
    DEFAULT_GEMINI_VOICE,
    MODEL_KINDS,
    PHOTO_IMAGE_ENGINES,
    PHOTO_VIDEO_ENGINES,
    SCENE_MOTIONS,
)
from faceless_shorts import my_models, stickman
from faceless_shorts.postfx import PostFX
from faceless_shorts.vfx import VFX_PRESETS
from faceless_shorts.style_processor import StyleProcessor
from faceless_shorts.script_generator import (
    VIRAL_TEMPLATES,
    get_template,
    create_or_get_script,
    revise_script,
    VideoScript,
    LLM_SYSTEM_PROMPT
)
from faceless_shorts.renderer import VideoRenderer
from faceless_shorts.metadata import MetadataOptimizer

console = Console()

def print_banner():
    console.print("""[bold magenta]
  ███████╗ █████╗  ██████╗███████╗██╗     ███████╗███████╗███████╗
  ██╔════╝██╔══██╗██╔════╝██╔════╝██║     ██╔════╝██╔════╝██╔════╝
  █████╗  ███████║██║     █████╗  ██║     █████╗  ███████╗███████╗
  ██╔══╝  ██╔══██║██║     ██╔══╝  ██║     ██╔══╝  ╚════██║╚════██║
  ██║     ██║  ██║╚██████╗███████╗███████╗███████╗███████║███████║
  ╚═╝     ╚═╝  ╚═╝ ╚═════╝╚══════╝╚══════╝╚══════╝╚══════╝╚══════╝
    [bold yellow]⚡ 100% Free AI Faceless Video Generator for Shorts, Reels & TikTok ⚡[/bold yellow]
    [dim cyan]Maintained by su6osec • https://github.com/su6osec/faceless-shorts[/dim cyan]
[/bold magenta]""")

def list_voices():
    table = Table(title="🎙️ Supported Free Edge-TTS Voices", header_style="bold cyan")
    table.add_column("Shortcut", style="bold green", width=12)
    table.add_column("Lang", style="magenta", width=6)
    table.add_column("Voice ID", style="yellow")
    table.add_column("Gender", width=8)
    table.add_column("Vibe & Description")
    table.add_column("Best Niches", style="dim")

    for key, v in VOICES.items():
        table.add_row(
            key,
            v.get("language", "en"),
            v["id"],
            v["gender"],
            v["vibe"],
            ", ".join(v["recommended_for"])
        )
    console.print(table)

def list_languages():
    table = Table(title="🌐 Supported Languages & Neural Voice Mapping", header_style="bold blue")
    table.add_column("Code", style="bold green", width=8)
    table.add_column("Language Name", style="yellow", width=24)
    table.add_column("Default Voice", style="cyan", width=16)
    table.add_column("Recommended Font", style="magenta", width=22)
    table.add_column("All Voices", style="dim")

    for code, l in LANGUAGES.items():
        table.add_row(
            code,
            l["name"],
            l["default_voice"],
            l["recommended_font"],
            ", ".join(l["voices"])
        )
    console.print(table)

def list_vfx():
    table = Table(title="✨ Open-Source VFX & Animation Suites (Natron, Effekseer, OpenVDB, SVG.js, OpenToonz)", header_style="bold magenta")
    table.add_column("VFX Key", style="bold green", width=14)
    table.add_column("Open-Source Engine / Inspired Stack", style="cyan", width=34)
    table.add_column("Visual Capability & Cinematic Impact")

    table.add_row(
        "hollywood",
        "Natron (github.com/natrongithub/natron)",
        "Node compositing: Anamorphic bloom, chromatic aberration & 35mm halation"
    )
    table.add_row(
        "particles",
        "Effekseer (github.com/effekseer/effekseer)",
        "Procedural floating cosmic stardust, sparks & electric energy arcs"
    )
    table.add_row(
        "smoke_fire",
        "OpenVDB (github.com/academysoftwarefoundation/openvdb)",
        "Volumetric rising fire embers, turbulence & atmospheric smoke dynamics"
    )
    table.add_row(
        "svg_hud",
        "SVG.js (github.com/svgdotjs/svg.js) & Friction",
        "Animated vector sci-fi targeting reticles, corner brackets & HUDs"
    )
    table.add_row(
        "mocap",
        "FreeMoCap (github.com/freemocap/freemocap)",
        "Kinematic telemetry tracking points, wireframes & coordinate radars"
    )
    table.add_row(
        "toon",
        "OpenToonz (github.com/opentoonz) & Pencil2D",
        "2D cel-shaded anime line inking with Sobel edge detection & Ghibli palette"
    )
    table.add_row(
        "theatre",
        "Theatre.js (github.com/theatre-js/theatre)",
        "Non-linear bezier spring easing & elastic momentum for camera motions"
    )
    console.print(table)

def list_transitions():
    table = Table(title="🎬 High-Retention Scene Transitions", header_style="bold yellow")
    table.add_column("Transition Key", style="bold green", width=16)
    table.add_column("Transition Name", style="cyan", width=22)
    table.add_column("Duration", justify="center", width=10)
    table.add_column("Retention & Visual Style")

    for key, t in TRANSITIONS.items():
        table.add_row(
            key,
            t["name"],
            f"{t['duration']}s" if t["duration"] > 0 else "0ms",
            t["description"]
        )
    console.print(table)

def list_styles():
    table = Table(title="🎨 Viral Subtitle Styles (With 118% Word Bounce)", header_style="bold magenta")
    table.add_column("Style Name", style="bold green", width=16)
    table.add_column("Font", style="cyan", width=14)
    table.add_column("Description")
    table.add_column("Words/Screen", justify="center", width=14)

    for key, s in SUBTITLE_STYLES.items():
        table.add_row(
            key,
            s["font_name"],
            s["description"],
            str(s["words_per_screen"])
        )
    console.print(table)

def list_art_styles():
    table = Table(
        title="🖌️ Art & Editing Styles (3-stage: AI prompt + PIL transform + FFmpeg grade)",
        header_style="bold yellow"
    )
    table.add_column("Art Style Key", style="bold green", width=18)
    table.add_column("Style Name", style="cyan", width=28)
    table.add_column("Category", style="magenta", width=18)
    table.add_column("PIL Pixel-Op", style="dim", width=16)
    table.add_column("Visual Aesthetics")

    current_cat = None
    for key, a in ART_STYLES.items():
        cat = a.get("category", "cinematic")
        if cat != current_cat:
            table.add_row(
                "", f"[bold white]{ART_STYLE_CATEGORIES.get(cat, cat)}[/bold white]", "", "", ""
            )
            current_cat = cat
        table.add_row(
            key,
            a["name"],
            ART_STYLE_CATEGORIES.get(cat, cat).split(" ", 1)[-1],
            a.get("pixel_op", "—"),
            a["description"]
        )
    console.print(table)

def list_effects():
    table = Table(
        title="🎚️ Premium Post-FX Chain (Natron-grade FFmpeg compositing)",
        header_style="bold magenta"
    )
    table.add_column("Effect / Pack", style="bold green", width=18)
    table.add_column("Kind", style="cyan", width=8)
    table.add_column("Description")
    for effect in PostFX.available():
        table.add_row(effect, "fx", PostFX.describe(effect))
    for pack, members in PostFX.PACKS.items():
        table.add_row(
            f"[bold]{pack}[/bold]", "pack",
            f"Bundle: {', '.join(members) if members else 'clean (no grade)'}"
        )
    console.print(table)

def list_quality():
    table = Table(title="🎯 Render Quality Profiles", header_style="bold blue")
    table.add_column("Profile", style="bold green", width=14)
    table.add_column("Resolution", justify="center", width=14)
    table.add_column("FPS", justify="center", width=6)
    table.add_column("CRF", justify="center", width=6)
    table.add_column("x264 Preset", style="cyan", width=14)
    table.add_column("Audio", width=10)
    table.add_column("Use Case")
    use_cases = {
        "draft": "Fast iteration / previews",
        "social": "Daily posting (default)",
        "hd": "Crisp 1080p master, best balance",
        "cinematic": "60fps buttery motion",
        "ultra": "1440x2560 max-quality master",
    }
    for key, q in QUALITY_PROFILES.items():
        mark = " (default)" if key == DEFAULT_QUALITY else ""
        table.add_row(
            f"[bold]{key}[/bold]{mark}",
            f"{q['width']}x{q['height']}",
            str(q["fps"]), str(q["crf"]),
            q["preset"], q["audio_bitrate"],
            use_cases.get(key, "")
        )
    console.print(table)

def list_style_ops():
    table = Table(title="🧩 Offline PIL Style Transforms", header_style="bold green")
    table.add_column("Pixel Op", style="bold yellow", width=20)
    table.add_column("Description")
    for op in StyleProcessor.available_ops():
        table.add_row(op, StyleProcessor.get_description(op))
    console.print(table)

def list_presets():
    table = Table(title="📜 Built-in Viral Niche Templates", header_style="bold blue")
    table.add_column("Niche / Key", style="bold green", width=20)
    table.add_column("Video Title", style="yellow")
    table.add_column("Scenes", justify="center", width=8)
    table.add_column("Opening Hook")

    for key, t in VIRAL_TEMPLATES.items():
        table.add_row(
            key,
            t.title,
            str(len(t.scenes)),
            t.hook[:60] + "..."
        )
    console.print(table)

def run_generate(args):
    import contextlib

    plan_only = bool(getattr(args, "plan_json", False))
    if not plan_only:
        print_banner()

    script: VideoScript = None
    lang = (args.language or DEFAULT_LANGUAGE).lower()

    with (contextlib.redirect_stdout(sys.stderr) if plan_only else contextlib.nullcontext()):
        if args.script_json and os.path.exists(args.script_json):
            if not plan_only:
                console.print(f"[cyan]Loading script from JSON file: {args.script_json}[/cyan]")
            with open(args.script_json, "r") as f:
                data = json.load(f)
            script = VideoScript.from_dict(data)
        elif args.niche:
            if not plan_only:
                console.print(f"[cyan]Resolving niche: '{args.niche}' (language={lang})...[/cyan]")
            script = create_or_get_script(args.niche, language=lang)
        elif args.topic:
            if not plan_only:
                console.print(f"[cyan]Dynamically building script for custom topic: '{args.topic}' (language={lang})...[/cyan]")
            script = create_or_get_script(
                args.topic,
                language=lang,
                script_engine=args.script_engine,
                scene_count=getattr(args, "scenes", None),
                tone=getattr(args, "tone", "") or "",
                for_stickman=(args.video_engine == "stickman"),
                script_model=getattr(args, "script_model", None),
            )
        else:
            if not plan_only:
                console.print(f"[cyan]No topic/niche specified. Defaulting to 'dark_psychology' (language={lang})...[/cyan]")
            script = create_or_get_script("dark_psychology", language=lang)

    # Resolve voice if user left it as default 'christopher' but specified another language
    chosen_voice = args.voice
    if args.tts_engine == "gemini":
        # Gemini has its own voices, and each speaks every language: any other name means its default voice.
        from faceless_shorts.tts_engine import resolve_gemini_voice
        chosen_voice = resolve_gemini_voice(chosen_voice)
    elif chosen_voice == "christopher" and lang != "en" and lang in LANGUAGES:
        chosen_voice = LANGUAGES[lang]["default_voice"]

    try:
        featuring = my_models.resolve((args.featuring or "").split(","))
    except ValueError as e:
        console.print(f"[red]{e}[/red]")
        sys.exit(2)

    # Optional: Save preset to presets/ folder
    if args.save_preset:
        preset_out = os.path.join("presets", f"{script.niche}_{lang}.json")
        with open(preset_out, "w") as f:
            json.dump(script.to_dict(), f, indent=2, ensure_ascii=False)
        console.print(f"[green]Saved script template to: {preset_out}[/green]")

    progress_bar_state = "Enabled (Bottom Glowing Line)" if not args.no_progress_bar else "Disabled"
    trans_name = TRANSITIONS.get(args.transition, {}).get("name", args.transition)
    profile = QUALITY_PROFILES.get(args.quality, QUALITY_PROFILES[DEFAULT_QUALITY])
    effects_display = args.effects if args.effects not in (None, "none", "nofx", "") else "none"

    if not getattr(args, "plan_json", False):
        console.print(Panel(
            f"[bold white]Title:[/bold white] {script.title}\n"
            f"[bold white]Language:[/bold white] [cyan]{LANGUAGES.get(lang, {}).get('name', lang)} ({lang})[/cyan]\n"
            f"[bold white]Niche:[/bold white] {script.niche}\n"
            f"[bold white]Scenes:[/bold white] {len(script.scenes)}\n"
            f"[bold white]Opening Hook:[/bold white] [yellow]\"{script.hook}\"[/yellow]\n"
            f"[bold white]Voice:[/bold white] {chosen_voice} ({TTS_ENGINES.get(args.tts_engine, args.tts_engine)})\n"
            f"[bold white]Scene Transition:[/bold white] [yellow]{trans_name}[/yellow]\n"
            f"[bold white]Retention Progress Bar:[/bold white] [cyan]{progress_bar_state}[/cyan]\n"
            f"[bold white]Subtitle Style:[/bold white] {args.style}\n"
            f"[bold white]Art & Editing Style:[/bold white] [magenta]{args.art_style}[/magenta]\n"
            f"[bold white]Post-FX Grade:[/bold white] [magenta]{effects_display}[/magenta]\n"
            f"[bold white]VFX & Animations:[/bold white] [yellow]{args.vfx or 'none'}[/yellow]\n"
            f"[bold white]Quality:[/bold white] [green]{args.quality} ({profile['width']}x{profile['height']} @ {args.fps or profile['fps']}fps, crf {profile['crf']})[/green]\n"
            f"[bold white]Script Writer:[/bold white] {'Ready-made script' if not args.topic or args.niche or args.script_json else SCRIPT_ENGINES.get(args.script_engine, args.script_engine)}\n"
            f"[bold white]Image Engine:[/bold white] {'Procedural (offline)' if args.offline else IMAGE_ENGINES.get(args.engine, args.engine)}\n"
            f"[bold white]Scene Video:[/bold white] {VIDEO_ENGINES.get(args.video_engine, args.video_engine)}\n"
            f"[bold white]Featuring:[/bold white] {', '.join(f'{m.name} ({m.kind})' for m in featuring) or 'none of your models'}\n"
            f"[bold white]Audio:[/bold white] {'Clean Studio Voice (Zero Background Sound)' if (not args.music or args.music == 'none') else f'{args.music} (Ducked, -14 LUFS)'}",
            title="🎬 Production Brief",
            border_style="green"
        ))

    # Initialize renderer with transitions, VFX, post-FX, quality, engine, audio and language
    output_path = args.output or f"output/{script.niche}_{lang}_short.mp4"
    work_dir = getattr(args, "project_dir", None) or ".temp_render"
    raw_voice_map = getattr(args, "voice_map", "") or ""
    parsed_voice_map = {}
    if raw_voice_map:
        try:
            parsed_voice_map = json.loads(raw_voice_map)
        except ValueError:
            parsed_voice_map = {}
    renderer = VideoRenderer(
        voice=chosen_voice,
        language=lang,
        subtitle_style=args.style,
        art_style=args.art_style,
        transition=args.transition,
        vfx=args.vfx,
        progress_bar=not args.no_progress_bar,
        bg_music_preset=args.music,
        speech_rate=args.rate,
        work_dir=work_dir,
        quality=args.quality,
        fps=args.fps,
        effects=args.effects,
        engine="procedural" if args.offline else args.engine,
        crf=args.crf,
        encoder_preset=args.encoder_preset,
        video_engine=args.video_engine,
        tts_engine=args.tts_engine,
        featuring=featuring,
        subtitles_enabled=not getattr(args, "no_subtitles", False),
        subtitle_position=getattr(args, "subtitle_position", "auto") or "auto",
        words_per_screen=getattr(args, "words_per_screen", None),
        music_volume_db=getattr(args, "music_volume", -18.0),
        transition_sfx=getattr(args, "whoosh", None),
        voice_style=getattr(args, "voice_style", "") or "",
        watermark=getattr(args, "watermark", "") or "",
        hook_title=getattr(args, "hook_title", "") or "",
        speech_mode=getattr(args, "speech_mode", "narrator") or "narrator",
        other_voice=getattr(args, "other_voice", None) or None,
        voice_map=parsed_voice_map,
        use_video_audio=bool(getattr(args, "use_video_audio", False)),
    )

    if plan_only:
        with contextlib.redirect_stdout(sys.stderr):
            plan = renderer.plan_render(
                script=script,
                reuse_voiceover=bool(getattr(args, "reuse_voiceover", False)),
                reuse_visuals=bool(getattr(args, "reuse_visuals", False)),
                regenerate_scenes=set(getattr(args, "regenerate_scene", None) or []),
                force_reuse_visuals=bool(getattr(args, "force_reuse_visuals", False)),
            )
        print(json.dumps(plan, ensure_ascii=False))
        return

    stage = getattr(args, "stage", "all") or "all"
    stop_after = stage if stage in ("voice", "visuals") else None
    rendered_file = renderer.render(
        script=script,
        output_mp4_path=output_path,
        custom_bg_music=getattr(args, "music_file", None),
        custom_images_dir=args.images_dir,
        enable_ai_images=not args.offline,
        custom_voiceover=getattr(args, "voiceover", None),
        reuse_visuals=bool(getattr(args, "reuse_visuals", False)),
        regenerate_scenes=set(getattr(args, "regenerate_scene", None) or []),
        reuse_voiceover=bool(getattr(args, "reuse_voiceover", False)),
        stop_after=stop_after,
        force_reuse_visuals=bool(getattr(args, "force_reuse_visuals", False)),
    )

    if stop_after:
        console.print(f"[green]Stage '{stop_after}' finished cleanly in {work_dir}[/green]")
        return

    # Generate companion viral metadata pack
    optimizer = MetadataOptimizer()
    metadata = optimizer.generate_metadata(script)
    meta_path = output_path.replace(".mp4", "_metadata.json")
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2, ensure_ascii=False)

    # Save companion project state (script + settings + work_dir) so the reel can be edited or re-assembled later
    project_path = output_path.replace(".mp4", "_project.json")
    project_data = {
        "script": script.to_dict(),
        "project_dir": work_dir,
        "settings": {
            "language": lang,
            "voice": chosen_voice,
            "subtitleStyle": args.style,
            "artStyle": args.art_style,
            "transition": args.transition,
            "effects": args.effects,
            "vfx": args.vfx,
            "quality": args.quality,
            "music": args.music,
            "speechRate": args.rate,
            "scriptEngine": args.script_engine,
            "scriptModel": getattr(args, "script_model", "") or "",
            "ttsEngine": args.tts_engine,
            "imageEngine": "procedural" if args.offline else args.engine,
            "videoEngine": args.video_engine,
            "speechMode": getattr(args, "speech_mode", "narrator") or "narrator",
            "useVideoAudio": bool(getattr(args, "use_video_audio", False)),
            "voiceMap": parsed_voice_map,
            "featuring": [m.id for m in featuring],
            "sceneCount": len(script.scenes),
            "progressBar": not args.no_progress_bar,
            "subtitlesEnabled": not getattr(args, "no_subtitles", False),
            "subtitlePosition": getattr(args, "subtitle_position", "auto") or "auto",
            "wordsPerScreen": getattr(args, "words_per_screen", None),
            "musicVolume": getattr(args, "music_volume", -18.0),
            "whoosh": getattr(args, "whoosh", None),
            "voiceStyle": getattr(args, "voice_style", "") or "",
            "watermark": getattr(args, "watermark", "") or "",
            "hookTitle": getattr(args, "hook_title", "") or "",
        },
    }
    with open(project_path, "w", encoding="utf-8") as pf:
        json.dump(project_data, pf, indent=2, ensure_ascii=False)

    console.print(Panel(
        f"[bold green]Video Rendered Successfully with Perfect Frame Sync & Sound Design![/bold green]\n\n"
        f"🎥 [bold]Video File:[/bold] {os.path.abspath(rendered_file)}\n"
        f"📊 [bold]Metadata File:[/bold] {os.path.abspath(meta_path)}\n\n"
        f"[bold yellow]YouTube Title:[/bold yellow] {metadata['youtube']['title']}\n"
        f"[bold yellow]TikTok Caption:[/bold yellow] {metadata['tiktok']['caption'][:80]}...\n"
        f"[bold yellow]Viral Tags:[/bold yellow] {' '.join('#' + t for t in metadata['youtube']['tags'][:8])}",
        title="✨ Ready to Post on YouTube Shorts, TikTok & Reels",
        border_style="bold green"
    ))

def _ass_to_hex(ass_color: str) -> str:
    """Convert ASS &HAABBGGRR color string to CSS #RRGGBB for live caption previews in the web UI."""
    raw = (ass_color or "").replace("&H", "").replace("&h", "").strip()
    if len(raw) == 8:
        bb, gg, rr = raw[2:4], raw[4:6], raw[6:8]
        return f"#{rr}{gg}{bb}"
    return "#FFFFFF"


def run_script(args):
    """Generate a draft script without rendering, so scenes can be reviewed and edited first."""
    import contextlib

    lang = (args.language or DEFAULT_LANGUAGE).lower()
    featuring = my_models.resolve((getattr(args, "featuring", "") or "").split(",")) if getattr(args, "featuring", "") else []
    quiet = contextlib.redirect_stdout(sys.stderr) if args.json else contextlib.nullcontext()
    with quiet:
        if args.niche:
            script = create_or_get_script(args.niche, language=lang)
        elif args.topic:
            script = create_or_get_script(
                args.topic,
                language=lang,
                script_engine=args.script_engine,
                scene_count=args.scenes,
                tone=args.tone or "",
                for_stickman=args.stickman,
                script_model=getattr(args, "script_model", None),
                dialogue_mode=bool(getattr(args, "dialogue", False)),
                models=featuring,
            )
        else:
            script = create_or_get_script("dark_psychology", language=lang)
    if args.json:
        print(json.dumps(script.to_dict(), ensure_ascii=False))
    else:
        print(json.dumps(script.to_dict(), indent=2, ensure_ascii=False))


def run_revise(args):
    """Revise an existing storyboard JSON using user feedback."""
    import contextlib

    with open(args.script_json, "r", encoding="utf-8") as f:
        current = VideoScript.from_dict(json.load(f))
    featuring = my_models.resolve((getattr(args, "featuring", "") or "").split(",")) if getattr(args, "featuring", "") else []
    quiet = contextlib.redirect_stdout(sys.stderr) if args.json else contextlib.nullcontext()
    with quiet:
        updated = revise_script(
            current,
            feedback=args.feedback,
            language=(args.language or DEFAULT_LANGUAGE).lower(),
            script_engine=args.script_engine,
            script_model=getattr(args, "script_model", None),
            for_stickman=args.stickman,
            dialogue_mode=bool(getattr(args, "dialogue", False)),
            models=featuring,
        )
    if updated is None:
        print("Could not revise the storyboard. Make sure your Gemini API key is configured.", file=sys.stderr)
        sys.exit(1)
    if args.json:
        print(json.dumps(updated.to_dict(), ensure_ascii=False))
    else:
        print(json.dumps(updated.to_dict(), indent=2, ensure_ascii=False))


def run_voice_preview(args):
    """Synthesize a short 2-second voice sample for previewing voices before rendering."""
    from faceless_shorts.tts_engine import GeminiTTS, MacOSTTS, TTSEngine, resolve_gemini_voice

    samples = {
        "en": "Here is how your voiceover will sound in the final short.",
        "hi": "आपकी वीडियो की आवाज़ कुछ इस तरह सुनाई देगी।",
        "es": "Así es como sonará tu narración en el video final.",
        "fr": "Voici comment votre voix off sonnera dans la vidéo finale.",
        "de": "So wird deine Stimme im fertigen Video klingen.",
        "pt": "É assim que sua narração vai soar no vídeo final.",
        "ja": "最終的な動画ではこのような声で再生されます。",
        "ar": "هكذا سيبدو صوت التعليق في الفيديو النهائي.",
        "ru": "Вот так будет звучать ваш голос в готовом ролике.",
        "it": "Ecco come suonerà la tua voce nel video finale.",
        "id": "Beginilah suara narasi Anda di video akhir.",
    }
    lang = (args.language or DEFAULT_LANGUAGE).lower()
    text = args.text or samples.get(lang, samples["en"])
    out_path = args.output
    if args.tts_engine == "gemini":
        voice = resolve_gemini_voice(args.voice)
        res = GeminiTTS(voice).synthesize(text, out_path, style_prompt=args.voice_style or "")
        if res is None:
            print("Gemini could not synthesize the voice preview.", file=sys.stderr)
            sys.exit(1)
    elif args.tts_engine == "macos":
        MacOSTTS(args.voice).synthesize(text=text, output_path=out_path, voice=args.voice, rate=args.rate or "+0%")
    else:
        TTSEngine(default_voice=args.voice).synthesize(text=text, output_path=out_path, voice=args.voice, rate=args.rate or "+0%")


def print_options():
    """Print every choice the generate command accepts as JSON (read by the web UI)."""
    from faceless_shorts import agy_cli
    from faceless_shorts.config import GEMINI_VOICE_TRAITS
    from faceless_shorts.integrations import GeminiClient, HeyGenClient, StockBRoll

    gemini_key = GeminiClient.key_source()
    heygen_key = HeyGenClient.key_source()
    # Short, for a list on a page; the command line gets the full steps from GeminiClient.problem().
    engine_fixes = {
        "agy": None if agy_cli.available() else "Local `agy` CLI was not found on PATH.",
        "gemini": None if gemini_key else "Needs a Gemini API key. Add one in Settings, or with: config --gemini-key -",
    }
    video_fixes = {
        "stock": None if StockBRoll.available() else "Needs a free PEXELS_API_KEY or PIXABAY_API_KEY environment variable.",
        "gemini": engine_fixes["gemini"],
        "heygen": None if heygen_key else "Needs a HeyGen API key. Add one in Settings, or with: config --heygen-key -",
    }

    def choices(engines, fixes, photos=frozenset()):
        # "Name (what it is)" becomes a short label and a description, so four lists fit side by side on a page.
        # An engine that cannot run here stays in the list: its description then says what it needs.
        # usesPhoto: the engine looks at your models' photos (the others get their descriptions as words).
        def one(key, text):
            name, _, about = text.partition(" (")
            return {
                "value": key,
                "label": name,
                "description": fixes.get(key) or about.rstrip(")") or None,
                "available": fixes.get(key) is None,
                "usesPhoto": key in photos,
            }
        return [one(key, text) for key, text in engines.items()]
    options = {
        "presets": [{"value": key, "label": t.title, "scenes": len(t.scenes)} for key, t in VIRAL_TEMPLATES.items()],
        "languages": [
            {"value": key, "label": lang["name"], "defaultVoice": lang["default_voice"], "voices": lang["voices"]}
            for key, lang in LANGUAGES.items()
        ],
        "voices": [
            {
                "value": key,
                "label": key.title(),
                "description": f"{voice['gender']}, {voice.get('age', 'adult')}, {voice['vibe']}",
                "language": voice["language"],
                "gender": voice.get("gender", "neutral"),
                "age": voice.get("age", "adult"),
            }
            for key, voice in VOICES.items()
        ],
        "subtitleStyles": [
            {
                "value": key,
                "label": s["name"],
                "description": s["description"],
                "preview": {
                    "font": s["font_name"],
                    "primary": _ass_to_hex(s["primary_color"]),
                    "highlight": _ass_to_hex(s["highlight_color"]),
                    "outline": _ass_to_hex(s["outline_color"]),
                    "uppercase": bool(s.get("uppercase", True)),
                    "wordsPerScreen": int(s.get("words_per_screen", 3)),
                },
            }
            for key, s in SUBTITLE_STYLES.items()
        ],
        "subtitlePositions": [
            {"value": key, "label": p["label"]}
            for key, p in SUBTITLE_POSITIONS.items()
        ],
        "vfx": [
            {"value": "none", "label": "None", "description": "No overlay VFX"},
            {"value": "hollywood", "label": "Hollywood", "description": "Anamorphic bloom, chromatic aberration & halation"},
            {"value": "particles", "label": "Particles", "description": "Floating cosmic stardust & sparks"},
            {"value": "smoke_fire", "label": "Smoke & Fire", "description": "Rising fire embers & atmospheric smoke"},
            {"value": "svg_hud", "label": "Sci-Fi HUD", "description": "Animated vector brackets & reticles"},
            {"value": "mocap", "label": "Telemetry", "description": "Tracking points & coordinate overlays"},
            {"value": "toon", "label": "Toon Ink", "description": "2D cel-shaded anime line inking"},
            {"value": "theatre", "label": "Theatre Easing", "description": "Elastic spring camera easing"},
        ],
        "motions": [{"value": m, "label": m.replace("_", " ").title()} for m in SCENE_MOTIONS],
        "stickActions": [{"value": a, "label": a.replace("_", " ").title()} for a in stickman.ACTIONS],
        "stickCharacters": [
            {"value": k, "label": v} for k, v in stickman.CHARACTERS.items()
        ] + [
            {"value": c["id"], "label": f"{c.get('label', c['id'].title())} ({c.get('rig', 'biped')})"}
            for c in __import__("faceless_shorts.sketch_assets", fromlist=["list_custom_characters"]).list_custom_characters()
            if c["id"] not in stickman.CHARACTERS
        ],
        "artStyles": [
            {"value": key, "label": s["name"], "description": s["description"], "category": s["category"]}
            for key, s in ART_STYLES.items()
        ],
        "transitions": [{"value": key, "label": t["name"], "description": t["description"]} for key, t in TRANSITIONS.items()],
        "effects": [{"value": "none", "label": "None", "description": "No grade"}] + [
            {"value": pack, "label": pack.replace("_", " ").title(), "description": ", ".join(members)}
            for pack, members in PostFX.PACKS.items() if members
        ],
        "qualities": [
            {"value": key, "label": key.title(), "description": f"{q['width']}x{q['height']} at {q['fps']} fps"}
            for key, q in QUALITY_PROFILES.items()
        ],
        "music": ["none", "dark_tension", "curiosity_ambient", "cinematic_pulse", "sub_bass_808"],
        "scriptEngines": choices(SCRIPT_ENGINES, engine_fixes),
        "scriptModels": [
            {"value": "auto", "label": "Auto (engine default)", "engine": "auto", "description": "Uses your selected script engine's default model", "available": True},
            *[
                {
                    "value": f"gemini:{mid}",
                    "label": desc.split(" (")[0],
                    "engine": "gemini",
                    "model": mid,
                    "description": engine_fixes["gemini"] or desc.partition(" (")[2].rstrip(")") or "Online Gemini model",
                    "available": engine_fixes["gemini"] is None,
                }
                for mid, desc in GEMINI_TEXT_MODELS.items()
            ],
        ],
        "ttsEngines": choices(TTS_ENGINES, engine_fixes),
        "imageEngines": choices(IMAGE_ENGINES, engine_fixes, PHOTO_IMAGE_ENGINES),
        "videoEngines": choices(VIDEO_ENGINES, video_fixes, PHOTO_VIDEO_ENGINES),
        # Your models themselves come from 'models list --json'; these are the rules for making one.
        "myModels": {
            "kinds": [{"value": key, "label": key.title()} for key in MODEL_KINDS],
            "styles": my_models.MODEL_STYLES,
            "maxFeatured": my_models.MAX_FEATURED,
            "maxName": my_models.MAX_NAME,
            "maxDescription": my_models.MAX_DESCRIPTION,
            "maxStyle": my_models.MAX_STYLE,
            "maxPersonality": my_models.MAX_PERSONALITY,
            "describedByGemini": gemini_key is not None,
            "canGenerateWithAi": __import__("faceless_shorts.agy_cli", fromlist=["available"]).available(),
        },
        # The key itself never leaves this computer's settings: only whether there is one, where from, and its last 4 characters.
        "gemini": {
            "configured": gemini_key is not None,
            "source": gemini_key[1] if gemini_key else None,
            "ending": gemini_key[0][-4:] if gemini_key else None,
            "voices": [
                {
                    "value": name,
                    "label": name,
                    "description": f"{GEMINI_VOICE_TRAITS.get(name, {}).get('gender', 'neutral')}, {GEMINI_VOICE_TRAITS.get(name, {}).get('age', 'adult')}, {tone}",
                    "gender": GEMINI_VOICE_TRAITS.get(name, {}).get("gender", "neutral"),
                    "age": GEMINI_VOICE_TRAITS.get(name, {}).get("age", "adult"),
                }
                for name, tone in GEMINI_VOICES.items()
            ],
            "defaultVoice": DEFAULT_GEMINI_VOICE,
        },
        "heygen": {
            "configured": heygen_key is not None,
            "source": heygen_key[1] if heygen_key else None,
            "ending": heygen_key[0][-4:] if heygen_key else None,
        },
        "agy": {
            "available": __import__("faceless_shorts.agy_cli", fromlist=["available"]).available(),
            "binary": __import__("faceless_shorts.agy_cli", fromlist=["find_agy"]).find_agy() or "",
        },
        "ffmpeg": {
            "available": bool(__import__("shutil").which("ffmpeg")),
        },
        "macos": {
            "available": bool(__import__("shutil").which("say")),
            "voices": [
                {
                    "value": name,
                    "label": f"{name} ({info.get('language', 'en').upper()})",
                    "description": f"{info.get('gender', 'neutral')}, {info.get('age', 'adult')} — {info.get('vibe', '')}",
                    "gender": info.get("gender", "neutral"),
                    "age": info.get("age", "adult"),
                    "language": info.get("language", "en"),
                }
                for name, info in __import__("faceless_shorts.config", fromlist=["MACOS_VOICES"]).MACOS_VOICES.items()
            ],
            "defaultVoice": __import__("faceless_shorts.config", fromlist=["DEFAULT_MACOS_VOICE"]).DEFAULT_MACOS_VOICE,
        },
        "downloadsFolder": (__import__("faceless_shorts.integrations", fromlist=["load_user_settings"]).load_user_settings().get("downloads_folder") or "~/Downloads"),
        "defaults": {
            "language": DEFAULT_LANGUAGE,
            "voice": LANGUAGES[DEFAULT_LANGUAGE]["default_voice"],
            "subtitleStyle": "hormozi",
            "artStyle": "hyperreal",
            "transition": DEFAULT_TRANSITION,
            "effects": "none",
            "quality": DEFAULT_QUALITY,
            "music": "none",
            "scriptEngine": DEFAULT_SCRIPT_ENGINE,
            "ttsEngine": DEFAULT_TTS_ENGINE,
            "imageEngine": DEFAULT_IMAGE_ENGINE,
            "videoEngine": DEFAULT_VIDEO_ENGINE,
        },
    }
    print(json.dumps(options, ensure_ascii=False))


def run_config(args):
    """Show the settings kept for this computer, or change one."""
    from faceless_shorts.integrations import (
        GeminiClient, HeyGenClient, save_user_settings, user_settings_path,
    )

    changes = {}
    if args.gemini_key is not None:
        # "-" reads the key from standard input, which keeps it out of the shell history and the process list.
        key = (sys.stdin.readline() if args.gemini_key == "-" else args.gemini_key).strip()
        if key:
            accepted, why = GeminiClient.check_key(key)
            if accepted is False:
                print(why, file=sys.stderr)
                sys.exit(2)
            if accepted is None:
                print(f"{why} The key is saved without being checked.")
        changes["gemini_api_key"] = key
    if getattr(args, "heygen_key", None) is not None:
        key = (sys.stdin.readline() if args.heygen_key == "-" else args.heygen_key).strip()
        if key:
            accepted, why = HeyGenClient.check_key(key)
            if accepted is False:
                print(why, file=sys.stderr)
                sys.exit(2)
            if accepted is None:
                print(f"{why} The key is saved without being checked.")
        changes["heygen_api_key"] = key
    if getattr(args, "downloads_folder", None) is not None:
        changes["downloads_folder"] = args.downloads_folder.strip() or "~/Downloads"
    if changes:
        save_user_settings(changes)

    print(f"Settings file: {user_settings_path()}")
    gemini = GeminiClient.key_source()
    if gemini is None:
        print(f"Gemini: no key. {GeminiClient.problem()[1]}")
    else:
        where = "saved in the settings file" if gemini[1] == "settings" else f"from {gemini[1]} in this shell"
        print(f"Gemini: key ending in {gemini[0][-4:]}, {where}. {GeminiClient.check_key(gemini[0])[1]}")
        print("  Scripts and the voice-over work within Google's free limits; images and video need billing set up on the key.")
    heygen = HeyGenClient.key_source()
    if heygen is None:
        print(f"HeyGen: no key. {HeyGenClient.problem()[1]}")
    else:
        where = "saved in the settings file" if heygen[1] == "settings" else f"from {heygen[1]} in this shell"
        print(f"HeyGen: key ending in {heygen[0][-4:]}, {where}. {HeyGenClient.check_key(heygen[0])[1]}")


def run_models(args):
    """List, add, edit or remove your models. A refusal (bad photo, name taken...) is one line on stderr and exit 1."""
    import contextlib

    # With --json, standard output carries only the JSON: what the work prints on the way goes to stderr.
    quiet = contextlib.redirect_stdout(sys.stderr) if args.json else contextlib.nullcontext()
    try:
        with quiet:
            changed = _change_models(args)
    except ValueError as e:
        print(e, file=sys.stderr)
        sys.exit(1)
    _report_models(args, changed)


def _change_models(args):
    if args.models_command == "add":
        return my_models.add(
            args.name,
            args.kind,
            args.image,
            args.description,
            style=args.style,
            personality=args.personality,
            default_voice=args.voice,
        )
    if args.models_command == "generate":
        return my_models.generate(
            args.name,
            args.kind,
            args.description,
            style=args.style,
            personality=args.personality,
            default_voice=args.voice,
        )
    if args.models_command == "edit":
        return my_models.edit(
            args.model,
            name=args.name,
            kind=args.kind,
            description=args.description,
            style=args.style,
            personality=args.personality,
            default_voice=args.voice,
            image_path=args.image,
            regenerate=args.regenerate,
            edit_prompt=args.edit_prompt,
        )
    if args.models_command == "remove":
        return my_models.remove(args.model)
    return None


def _report_models(args, changed):
    if args.json:
        result = {"folder": my_models.library_dir(), "models": [m.to_json() for m in my_models.all_models()]}
        if changed is not None:
            result["changed"] = changed.to_json()
        print(json.dumps(result, ensure_ascii=False))
        return
    if changed is not None:
        verb = {"add": "Added", "generate": "Generated", "edit": "Saved", "remove": "Removed"}[args.models_command]
        console.print(f"[green]{verb} {changed.name} ({changed.kind}).[/green]")
        if args.models_command == "add" and not changed.description:
            console.print("[yellow]It has no description, so engines that cannot see the photo only know it is "
                          f"{MODEL_KINDS[changed.kind]}. Add one with: models edit {changed.id} --description \"...\"[/yellow]")
        return
    models = my_models.all_models()
    if not models:
        console.print(f"No models yet. Make one with: python -m faceless_shorts models add --name Ravi --kind man --image photo.jpg")
        return
    table = Table(title=f"Your models ({my_models.library_dir()})")
    for column in ("Name", "Id", "Kind", "Description"):
        table.add_column(column)
    for m in models:
        table.add_row(m.name, m.id, m.kind, m.description or "[dim]none[/dim]")
    console.print(table)


def run_doctor():
    """Diagnose every optional free-tool integration and print a health table."""
    from faceless_shorts.integrations import ToolRegistry, doctor_report

    console.print(Panel(
        "Free & open-source tool integrations (all optional — the core pipeline runs without them)",
        title="🩺 Doctor", border_style="cyan"
    ))
    console.print(doctor_report())

    table = Table(title="Environment", header_style="bold blue")
    table.add_column("Component", style="bold green", width=22)
    table.add_column("Status", style="cyan")
    table.add_column("Notes")

    import shutil as _shutil
    from faceless_shorts.renderer import VideoRenderer
    ffmpeg_bin, has_ass = VideoRenderer._find_ffmpeg()
    if _shutil.which(ffmpeg_bin) or os.path.isfile(ffmpeg_bin):
        try:
            out = subprocess.run([ffmpeg_bin, "-version"], capture_output=True, text=True, timeout=10)
            version = out.stdout.splitlines()[0].split(" ")[2] if out.stdout else "?"
        except Exception:
            version = "?"
        ass_status = "libass" if has_ass else "no libass; run: brew install ffmpeg-full"
        table.add_row("ffmpeg", f"[green]✓ v{version}[/green]", f"Render core (Ken Burns, xfade, Post-FX, {ass_status})")
    else:
        table.add_row("ffmpeg", "[red]✗ missing[/red]", "brew install ffmpeg-full")

    try:
        import edge_tts  # noqa: F401
        table.add_row("edge-tts", "[green]✓ installed[/green]", "Free neural TTS + word timestamps")
    except Exception:
        table.add_row("edge-tts", "[red]✗ missing[/red]", "pip install edge-tts")

    try:
        import PIL  # noqa: F401
        table.add_row("Pillow", f"[green]✓ v{PIL.__version__}[/green]", "Offline art-style transforms")
    except Exception:
        table.add_row("Pillow", "[red]✗ missing[/red]", "pip install pillow")

    try:
        import faceless_shorts.postfx as _pf
        table.add_row("Post-FX", f"[green]✓ {len(_pf.PostFX.available())} effects[/green]",
                      f"packs: {', '.join(_pf.PostFX.PACKS)}")
    except Exception as e:
        table.add_row("Post-FX", f"[red]✗ {e}[/red]", "")

    console.print(table)

def run_transcribe(args):
    """Local Whisper transcription via FFmpeg's built-in whisper.cpp filter."""
    from faceless_shorts.integrations import WhisperTranscriber

    if not os.path.exists(args.input):
        console.print(f"[red]File not found: {args.input}[/red]")
        sys.exit(1)

    transcriber = WhisperTranscriber()
    if not transcriber.available():
        console.print("[red]FFmpeg whisper filter not available in this build.[/red]")
        console.print("Install a full FFmpeg build (brew install ffmpeg-full) or use openai-whisper.")
        sys.exit(1)

    console.print(f"[cyan]Ensuring local Whisper model ({args.model}) is cached...[/cyan]")
    model_path = transcriber.ensure_model(language=args.language)
    if not model_path:
        console.print("[red]Could not download Whisper model (network offline?).[/red]")
        sys.exit(1)

    console.print(f"[cyan]Transcribing {args.input} with local Whisper ({args.model}, lang={args.language})...[/cyan]")
    fmt = "srt" if (args.output or "").endswith(".srt") else "json"
    result = transcriber.transcribe(
        media_path=args.input,
        language=args.language,
        out_format=fmt,
        model_size=args.model,
    )
    if result is None:
        console.print("[red]Transcription failed.[/red]")
        sys.exit(1)

    out_path = args.output or os.path.splitext(args.input)[0] + f".{fmt}"
    with open(out_path, "w", encoding="utf-8") as f:
        if fmt == "json":
            json.dump(result, f, indent=2, ensure_ascii=False)
        else:
            f.write(str(result))
    console.print(f"[green]✓ Transcription saved to {os.path.abspath(out_path)}[/green]")
    console.print(Panel(str(result)[:1500], title="Transcript Preview", border_style="green"))

def main():
    parser = argparse.ArgumentParser(
        description="Faceless Shorts: 100% Free AI Faceless Video Generator for YouTube Shorts, Reels, and TikTok."
    )
    subparsers = parser.add_subparsers(dest="command")

    # generate command
    gen_parser = subparsers.add_parser("generate", help="Generate a faceless short video")
    gen_parser.add_argument("-t", "--topic", type=str, help="Custom topic (e.g. 'how to get 6 pack abs' or 'boxing psychology')")
    gen_parser.add_argument("-n", "--niche", type=str, help="Choose pre-built niche or custom niche (fitness, stoicism, dark_psychology, motivation, finance_hustle, ai_tech, horror_mystery, blackhole, etc.)")
    gen_parser.add_argument("-l", "--language", type=str, default="en", help="Language code (en, hi, es, fr, de, pt, ja, ar, ru, it, id)")
    gen_parser.add_argument("-v", "--voice", type=str, default="christopher", help="Edge-TTS voice (e.g. 'christopher', 'guy', 'madhur', 'alvaro', 'henri', 'conrad')")
    gen_parser.add_argument("-tr", "--transition", type=str, default="flash", choices=list(TRANSITIONS.keys()), help="Scene transition (flash, zoom, dissolve, pixelize, blur, circle, ...)")
    gen_parser.add_argument("-x", "--vfx", type=str, default="none", help="Visual effects suite: hollywood, particles, smoke_fire, svg_hud, mocap, toon, theatre (can comma-separate: 'hollywood,particles')")
    gen_parser.add_argument("-fx", "--effects", type=str, default="none", help="Premium Post-FX grade: single effects (bloom, halation, chroma, grain, teal_orange, ...) or packs (cinematic, premium, dreamy, retro). Comma-separable.")
    gen_parser.add_argument("-s", "--style", type=str, default="hormozi", choices=list(SUBTITLE_STYLES.keys()), help="Subtitle style (hormozi, beast_pop, neon_glow, chalk_classic, horror_bleed, ...)")
    gen_parser.add_argument("-a", "--art-style", type=str, default="hyperreal", choices=list(ART_STYLES.keys()), help="Visual art style (hyperreal, pixel_art, chalkboard, glow_sketch, ps2_style, comic_art, flat_vector, minimal_line, cgi_motion, lego, explainer_3d, ...)")
    gen_parser.add_argument("-m", "--music", type=str, default="none", choices=["none", "dark_tension", "curiosity_ambient", "cinematic_pulse", "sub_bass_808"], help="Background music preset (default: 'none' for pristine clean voiceover with zero background sound)")
    gen_parser.add_argument("-r", "--rate", type=str, default="+0%", help="Speech rate adjustment (default: '+0%%' for natural human cadence)")
    gen_parser.add_argument("-q", "--quality", type=str, default=DEFAULT_QUALITY, choices=list(QUALITY_PROFILES.keys()), help="Render quality profile (draft, social, hd, cinematic, ultra)")
    gen_parser.add_argument("--fps", type=int, default=None, help="Override output frame rate (24/30/60)")
    gen_parser.add_argument("--crf", type=int, default=None, help="Override x264 CRF quality (lower = better, 15-28)")
    gen_parser.add_argument("--encoder-preset", type=str, default=None, choices=["ultrafast", "superfast", "veryfast", "faster", "fast", "medium", "slow", "slower", "veryslow"], help="Override x264 encoder speed/quality preset")
    gen_parser.add_argument("--script-engine", type=str, default=DEFAULT_SCRIPT_ENGINE, choices=list(SCRIPT_ENGINES.keys()), help="Who writes the script for a --topic: 'gemini' asks Google's Gemini (online, needs a key: see 'config --gemini-key'); 'auto' is the built-in writer")
    gen_parser.add_argument("--script-model", type=str, default="", help="Optional specific text model for script generation (e.g. 'gemini-3.5-pro' or an Ollama model name)")
    gen_parser.add_argument("--tts-engine", type=str, default=DEFAULT_TTS_ENGINE, choices=list(TTS_ENGINES.keys()), help="Who speaks the voice-over: 'edge' is Microsoft Edge-TTS (free, no key); 'gemini' is Google's speech model (online, needs a key). With gemini, --voice takes a Gemini voice such as Charon, Kore or Puck")
    gen_parser.add_argument("--engine", type=str, default=DEFAULT_IMAGE_ENGINE, choices=list(IMAGE_ENGINES.keys()), help="Image generation engine: agy (local CLI, default), gemini (online, paid per image), or procedural")
    gen_parser.add_argument("--video-engine", type=str, default=DEFAULT_VIDEO_ENGINE, choices=list(VIDEO_ENGINES.keys()), help="Scene video engine: a real-motion clip per scene instead of Ken Burns motion on a still image. 'stickman' draws animated stick figures by code (instant, free, offline); 'stock' fetches Pexels/Pixabay B-roll; 'gemini' is Google's online model (paid per second of video)")
    gen_parser.add_argument("--featuring", type=str, default="", help=f"Your models to put in every scene, by name or id, comma-separated (at most {my_models.MAX_FEATURED}; see 'models list'). Gemini and flux2-klein images use their photos, stickman draws their faces, other engines get their descriptions")
    gen_parser.add_argument("-o", "--output", type=str, help="Output MP4 file path")
    gen_parser.add_argument("--script-json", type=str, help="Path to custom JSON script file")
    gen_parser.add_argument("--scenes", type=int, default=None, help="Target number of scenes for generated scripts (2-12)")
    gen_parser.add_argument("--tone", type=str, default="", help="Tone or creative direction for script generation (e.g. 'funny', 'storytime')")
    gen_parser.add_argument("--images-dir", type=str, help="Path to folder containing scene_01.jpg/.mp4, scene_02.jpg/.mp4, etc.")
    gen_parser.add_argument("--music-file", type=str, default=None, help="Path to a custom background music MP3/WAV file (automatically ducked)")
    gen_parser.add_argument("--music-volume", type=float, default=-18.0, help="Background music level in dB before ducking (default: -18.0)")
    gen_parser.add_argument("--whoosh", action="store_true", default=None, help="Force transition whoosh SFX on (even without background music)")
    gen_parser.add_argument("--no-whoosh", dest="whoosh", action="store_false", help="Disable transition whoosh SFX")
    gen_parser.add_argument("--voiceover", type=str, default=None, help="Path to your own recorded voiceover audio file (.mp3/.wav/.m4a)")
    gen_parser.add_argument("--use-video-audio", action="store_true", help="Use each scene video clip's own built-in audio (e.g. Gemini Veo / HeyGen native speech & SFX) and skip separate TTS voiceover")
    gen_parser.add_argument("--voice-style", type=str, default="", help="Delivery tone direction for Gemini TTS (e.g. 'calm storyteller', 'whispering')")
    gen_parser.add_argument("--speech-mode", type=str, default="narrator", choices=["narrator", "dialogue"], help="'narrator' uses one narrator voice; 'dialogue' lets characters speak each scene in their own voices with talking animations")
    gen_parser.add_argument("--other-voice", type=str, default="", help="Voice for the second character when --speech-mode dialogue is selected")
    gen_parser.add_argument("--voice-map", type=str, default="", help="JSON map of character speaker name -> voice id for multi-character scenes")
    gen_parser.add_argument("--no-subtitles", action="store_true", help="Render without burned-in subtitles")
    gen_parser.add_argument("--subtitle-position", type=str, default="auto", choices=list(SUBTITLE_POSITIONS.keys()), help="Vertical subtitle placement (auto, bottom, lower, middle, top)")
    gen_parser.add_argument("--words-per-screen", type=int, default=None, help="Override words shown per subtitle chunk (1-6)")
    gen_parser.add_argument("--watermark", type=str, default="", help="Optional subtle channel handle/watermark drawn near top")
    gen_parser.add_argument("--hook-title", type=str, default="", help="Optional bold opening title banner shown for the first 2.8 seconds")
    gen_parser.add_argument("--project-dir", type=str, default=None, help="Persistent project folder for intermediate assets (enables fast re-assembly & per-scene regen)")
    gen_parser.add_argument("--stage", type=str, default="all", choices=["voice", "visuals", "all"], help="Run only up to a specific stage ('voice', 'visuals', or 'all') for step-by-step review")
    gen_parser.add_argument("--reuse-voiceover", action="store_true", help="Reuse existing voiceover + word timings from --project-dir")
    gen_parser.add_argument("--reuse-visuals", action="store_true", help="Reuse existing scene clips/images from --project-dir (fast re-assembly)")
    gen_parser.add_argument("--force-reuse-visuals", action="store_true", help="Force reusing existing scene clips on disk even if prompts/settings changed (re-times locally with $0 AI cost)")
    gen_parser.add_argument("--regenerate-scene", type=int, action="append", default=[], help="1-based scene number to force-regenerate when --reuse-visuals is set (repeatable)")
    gen_parser.add_argument("--no-progress-bar", action="store_true", help="Disable the glowing bottom retention progress bar")
    gen_parser.add_argument("--save-preset", action="store_true", help="Save the generated script as a reusable preset JSON file")
    gen_parser.add_argument("--offline", action="store_true", help="Run offline without downloading AI images (forces procedural engine)")
    gen_parser.add_argument("--plan-json", action="store_true", help="Dry-run: print JSON describing which scenes/voiceover will be reused vs regenerated and why")

    # draft script command (review/edit scenes before rendering)
    script_parser = subparsers.add_parser("script", help="Generate a draft script JSON for review/editing without rendering")
    script_parser.add_argument("-t", "--topic", type=str, help="Custom topic")
    script_parser.add_argument("-n", "--niche", type=str, help="Ready-made niche preset")
    script_parser.add_argument("-l", "--language", type=str, default="en")
    script_parser.add_argument("--script-engine", type=str, default=DEFAULT_SCRIPT_ENGINE, choices=list(SCRIPT_ENGINES.keys()))
    script_parser.add_argument("--script-model", type=str, default="", help="Optional specific text model (Gemini or local Ollama model name)")
    script_parser.add_argument("--scenes", type=int, default=None)
    script_parser.add_argument("--tone", type=str, default="")
    script_parser.add_argument("--flow", type=str, default="", choices=["", "faceless", "ai_video", "stickman"], help="Target studio flow (faceless, ai_video, stickman)")
    script_parser.add_argument("--stickman", action="store_true", help="Ask the LLM to include stickman explainer visual blocks per scene")
    script_parser.add_argument("--dialogue", action="store_true", help="Write direct character dialogue (characters speak, no narrator)")
    script_parser.add_argument("--featuring", type=str, default="", help="Comma-separated model ids or names to cast in this storyline")
    script_parser.add_argument("--json", action="store_true", help="Print compact JSON on stdout (used by the web UI)")

    # revise storyboard with user feedback
    rev_parser = subparsers.add_parser("revise", help="Revise an existing storyboard JSON using user feedback")
    rev_parser.add_argument("--script-json", required=True, help="Path to current storyboard JSON")
    rev_parser.add_argument("--feedback", required=True, help="User feedback instructions")
    rev_parser.add_argument("-l", "--language", type=str, default="en")
    rev_parser.add_argument("--script-engine", type=str, default=DEFAULT_SCRIPT_ENGINE, choices=list(SCRIPT_ENGINES.keys()))
    rev_parser.add_argument("--script-model", type=str, default="")
    rev_parser.add_argument("--flow", type=str, default="", choices=["", "faceless", "ai_video", "stickman"])
    rev_parser.add_argument("--stickman", action="store_true")
    rev_parser.add_argument("--dialogue", action="store_true", help="Keep script as direct character dialogue (no narrator)")
    rev_parser.add_argument("--featuring", type=str, default="", help="Comma-separated model ids or names featured in this storyline")
    rev_parser.add_argument("--json", action="store_true")

    # voice preview command
    vp_parser = subparsers.add_parser("voice-preview", help="Generate a short voice preview audio file")
    vp_parser.add_argument("--tts-engine", type=str, default=DEFAULT_TTS_ENGINE, choices=list(TTS_ENGINES.keys()))
    vp_parser.add_argument("--voice", type=str, default="christopher")
    vp_parser.add_argument("--language", type=str, default="en")
    vp_parser.add_argument("--rate", type=str, default="+0%")
    vp_parser.add_argument("--voice-style", type=str, default="")
    vp_parser.add_argument("--text", type=str, default="")
    vp_parser.add_argument("-o", "--output", required=True, help="Output audio file path")

    # listing commands
    subparsers.add_parser("voices", help="List available Edge-TTS voices across languages")
    subparsers.add_parser("languages", help="List supported languages and voice mappings")
    subparsers.add_parser("transitions", help="List scene transitions (flash, zoom, dissolve, pixelize, blur, ...)")
    subparsers.add_parser("vfx", help="List open-source VFX suites (Natron, Effekseer, OpenVDB, SVG.js, OpenToonz, Theatre.js)")
    subparsers.add_parser("effects", help="List premium Post-FX grades & packs (bloom, halation, teal_orange, cinematic, ...)")
    subparsers.add_parser("styles", help="List subtitle styles")
    subparsers.add_parser("art-styles", help="List all art & editing styles by category")
    subparsers.add_parser("style-ops", help="List offline PIL style transforms (pixel art, chalkboard, halftone, ...)")
    subparsers.add_parser("quality", help="List render quality profiles (draft/social/hd/cinematic/ultra)")
    subparsers.add_parser("presets", help="List viral script presets")
    subparsers.add_parser("prompt", help="Print LLM system prompt for Claude/Gemini/OpenCode")
    subparsers.add_parser("doctor", help="Diagnose free tool integrations (ffmpeg, whisper, comfyui, yt-dlp, ollama, ...)")
    subparsers.add_parser("options", help="Print every generate choice as JSON (used by the web UI)")
    cfg_parser = subparsers.add_parser("config", help="Show or change the settings kept for this computer (Gemini & HeyGen API keys)")
    cfg_parser.add_argument("--gemini-key", type=str, default=None, help="Gemini API key from aistudio.google.com/apikey. Pass - to type or pipe it in instead of putting it on the command line; an empty string forgets it")
    cfg_parser.add_argument("--heygen-key", type=str, default=None, help="HeyGen API key from app.heygen.com/settings. Pass - to type or pipe it in instead of putting it on the command line; an empty string forgets it")
    cfg_parser.add_argument("--downloads-folder", type=str, default=None, help="Folder watched for Mixamo .fbx and browser clip downloads (default: ~/Downloads)")

    # your models: a person or object from a photo or generated by AI, kept on this computer
    models_parser = subparsers.add_parser("models", help="Your models: reusable AI-generated or photo characters/objects for reels (list, add, generate, edit, remove)")
    models_sub = models_parser.add_subparsers(dest="models_command")
    m_list = models_sub.add_parser("list", help="List your models")
    m_add = models_sub.add_parser("add", help="Make a model from a photo")
    m_add.add_argument("--name", required=True, help="What you call it, e.g. Ravi or Red bike")
    m_add.add_argument("--kind", required=True, choices=list(MODEL_KINDS), help="What it is")
    m_add.add_argument("--image", required=True, help="The photo: one person or one object, clearly visible (JPEG, PNG or WebP)")
    m_add.add_argument("--description", default="", help="How it looks, for engines that cannot see the photo. Left out: Gemini writes it from the photo when a key is saved")
    m_add.add_argument("--style", default="", help="Optional visual style (e.g. '3D animated', 'anime', 'cinematic')")
    m_add.add_argument("--personality", default="", help="Optional personality/backstory notes for multipart storylines")
    m_add.add_argument("--voice", default="", help="Optional default voice id for this character")
    m_gen = models_sub.add_parser("generate", help="Create a reusable model from a description using AI")
    m_gen.add_argument("--name", required=True, help="What you call it, e.g. Detective Maya")
    m_gen.add_argument("--kind", required=True, choices=list(MODEL_KINDS), help="What it is")
    m_gen.add_argument("--description", required=True, help="Detailed description of how this character or object looks")
    m_gen.add_argument("--style", default="", help="Optional visual style (e.g. '3D animated', 'anime', 'cinematic')")
    m_gen.add_argument("--personality", default="", help="Optional personality/backstory notes for multipart storylines")
    m_gen.add_argument("--voice", default="", help="Optional default voice id for this character")
    m_edit = models_sub.add_parser("edit", help="Edit a model's metadata, replace its photo, or regenerate/refine its portrait with AI")
    m_edit.add_argument("model", help="The model's name or id")
    m_edit.add_argument("--name", default=None)
    m_edit.add_argument("--kind", default=None, choices=list(MODEL_KINDS))
    m_edit.add_argument("--description", default=None)
    m_edit.add_argument("--style", default=None)
    m_edit.add_argument("--personality", default=None)
    m_edit.add_argument("--voice", default=None)
    m_edit.add_argument("--image", default=None, help="Optional replacement photo file")
    m_edit.add_argument("--regenerate", action="store_true", help="Regenerate the model's portrait from its description with AI")
    m_edit.add_argument("--edit-prompt", default=None, help="AI instruction to refine the existing portrait (e.g. 'add round glasses')")
    m_remove = models_sub.add_parser("remove", help="Delete a model and its photo")
    m_remove.add_argument("model", help="The model's name or id")
    for sub in (m_list, m_add, m_gen, m_edit, m_remove):
        sub.add_argument("--json", action="store_true", help="Print the result as JSON (used by the web UI)")

    # transcribe command (local Whisper via FFmpeg)
    tr_parser = subparsers.add_parser("transcribe", help="Transcribe any audio/video to SRT using local Whisper (FFmpeg built-in, 100%% offline)")
    tr_parser.add_argument("input", type=str, help="Path to audio/video file")
    tr_parser.add_argument("--language", type=str, default="en", help="Language code (en, hi, es, ...)")
    tr_parser.add_argument("--model", type=str, default="base", choices=["tiny", "base", "small", "medium", "large"], help="Whisper model size")
    tr_parser.add_argument("-o", "--output", type=str, help="Output subtitle file path (.srt/.json/.txt)")

    args = parser.parse_args()

    if args.command == "generate":
        run_generate(args)
    elif args.command == "script":
        run_script(args)
    elif args.command == "revise":
        run_revise(args)
    elif args.command == "voice-preview":
        run_voice_preview(args)
    elif args.command == "voices":
        list_voices()
    elif args.command == "languages":
        list_languages()
    elif args.command == "transitions":
        list_transitions()
    elif args.command == "vfx":
        list_vfx()
    elif args.command == "effects":
        list_effects()
    elif args.command == "styles":
        list_styles()
    elif args.command == "art-styles":
        list_art_styles()
    elif args.command == "style-ops":
        list_style_ops()
    elif args.command == "quality":
        list_quality()
    elif args.command == "presets":
        list_presets()
    elif args.command == "prompt":
        console.print(Panel(LLM_SYSTEM_PROMPT, title="🤖 System Prompt for LLMs (Claude/Gemini/OpenCode)", border_style="cyan"))
    elif args.command == "doctor":
        run_doctor()
    elif args.command == "options":
        print_options()
    elif args.command == "config":
        run_config(args)
    elif args.command == "transcribe":
        run_transcribe(args)
    elif args.command == "models":
        if not args.models_command:
            models_parser.print_help()
        else:
            run_models(args)
    else:
        print_banner()
        parser.print_help()

if __name__ == "__main__":
    main()
