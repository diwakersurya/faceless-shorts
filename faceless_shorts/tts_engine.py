"""
Text-to-Speech engines.
Microsoft Edge-TTS (the default): 100% free, zero API key required, neural quality, with word-boundary
timestamp extraction. Gemini TTS (optional, online): Google's voices, with estimated word timings.
"""

import array
import asyncio
import difflib
import os
import re
import shutil
import subprocess
import tempfile
import wave
from dataclasses import dataclass
from typing import List, Dict, Tuple, Optional
import edge_tts
from faceless_shorts.config import VOICES, DEFAULT_VOICE, GEMINI_VOICES, DEFAULT_GEMINI_VOICE, MACOS_VOICES, DEFAULT_MACOS_VOICE

@dataclass
class WordTimestamp:
    word: str
    start_sec: float
    end_sec: float
    duration_sec: float

    def to_dict(self) -> Dict:
        return {
            "word": self.word,
            "start": round(self.start_sec, 3),
            "end": round(self.end_sec, 3),
            "duration": round(self.duration_sec, 3)
        }

@dataclass
class AudioResult:
    audio_path: str
    duration_sec: float
    words: List[WordTimestamp]
    text: str

class TTSEngine:
    def __init__(self, default_voice: str = DEFAULT_VOICE):
        self.default_voice = self._resolve_voice(default_voice)

    def _resolve_voice(self, voice_name_or_id: str) -> str:
        """Resolve short name (e.g. 'christopher') to full Edge-TTS voice ID.
        Falls back to DEFAULT_VOICE if an invalid/non-Edge voice (e.g. Gemini voice 'Kore') is passed."""
        raw = (voice_name_or_id or "").strip()
        if raw in VOICES:
            return VOICES[raw]["id"]
        if raw.lower() in VOICES:
            return VOICES[raw.lower()]["id"]
        # Valid Microsoft Edge Neural voice IDs look like 'en-US-ChristopherNeural' or 'en-US-AvaMultilingualNeural'
        if re.match(r"^[a-z]{2,3}-[A-Z]{2}-[A-Za-z0-9]+Neural$", raw):
            return raw
        return VOICES.get(DEFAULT_VOICE, {}).get("id", DEFAULT_VOICE)

    @staticmethod
    def _normalize_rate(rate: str) -> str:
        r = (rate or "").strip()
        if not r:
            return "+0%"
        if re.match(r"^[+-]\d+%$", r):
            return r
        if re.match(r"^\d+%$", r):
            return f"+{r}"
        return "+0%"

    @staticmethod
    def _clean_text(text: str, voice: str) -> str:
        # Strip markdown, control characters, and emojis that make Edge-TTS return NoAudioReceived
        cleaned = re.sub(r"[\*\_#\[\]\(\)`~]", "", text or "")
        cleaned = re.sub(r"[\x00-\x1f\x7f]", " ", cleaned)
        # Strip pictographs / emoji blocks while keeping all Latin, Indic, CJK, Arabic, Cyrillic letters & punctuation
        cleaned = re.sub(r"[\U00010000-\U0010ffff]", "", cleaned)
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        # For Hindi / Indic languages: normalize '।' and '?' to ',' so Edge-TTS flows smoothly
        if "hi-" in voice or any("\u0900" <= c <= "\u097F" for c in cleaned):
            cleaned = re.sub(r"[।\?]+", ", ", cleaned)
            cleaned = re.sub(r",\s*,+", ", ", cleaned)
        return cleaned.strip()

    async def _stream_edge(
        self,
        cleaned_text: str,
        voice: str,
        rate: str,
        volume: str,
        pitch: str,
    ) -> Tuple[bytearray, List[WordTimestamp]]:
        communicate = edge_tts.Communicate(
            text=cleaned_text,
            voice=voice,
            rate=rate,
            volume=volume,
            pitch=pitch,
            boundary="WordBoundary",
        )
        words: List[WordTimestamp] = []
        raw_audio = bytearray()
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                raw_audio.extend(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                start_sec = chunk["offset"] / 10_000_000.0
                duration_sec = chunk["duration"] / 10_000_000.0
                end_sec = start_sec + duration_sec
                word_text = chunk["text"].strip()
                if word_text:
                    words.append(WordTimestamp(
                        word=word_text,
                        start_sec=start_sec,
                        end_sec=end_sec,
                        duration_sec=duration_sec,
                    ))
        return raw_audio, words

    async def _synthesize_async(
        self,
        text: str,
        voice: str,
        output_path: str,
        rate: str = "+0%",
        volume: str = "+0%",
        pitch: str = "+0Hz"
    ) -> AudioResult:
        """Asynchronously synthesize speech and extract word boundaries, with validation, retry, and fallback."""
        os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
        resolved_voice = self._resolve_voice(voice)
        norm_rate = self._normalize_rate(rate)
        cleaned_text = self._clean_text(text, resolved_voice)

        # Guard against empty or punctuation-only lines that cause Edge-TTS NoAudioReceived
        if not re.search(r"\w", cleaned_text, flags=re.UNICODE):
            cleaned_text = "hmm"

        default_edge = VOICES.get(DEFAULT_VOICE, {}).get("id", DEFAULT_VOICE)
        fallback_voice = (
            VOICES.get("madhur", {}).get("id", default_edge)
            if any("\u0900" <= c <= "\u097F" for c in cleaned_text)
            else default_edge
        )
        attempts = [
            (resolved_voice, norm_rate),
            (resolved_voice, "+0%"),
        ]
        if fallback_voice != resolved_voice:
            attempts.append((fallback_voice, "+0%"))

        raw_audio = bytearray()
        words: List[WordTimestamp] = []
        last_err: Optional[Exception] = None
        for idx, (try_voice, try_rate) in enumerate(attempts):
            try:
                raw_audio, words = await self._stream_edge(cleaned_text, try_voice, try_rate, volume, pitch)
                if raw_audio:
                    break
            except Exception as exc:
                last_err = exc
                if idx < len(attempts) - 1:
                    await asyncio.sleep(0.4)
        else:
            if not raw_audio and last_err is not None:
                # Automatic offline fallback to macOS `say` if Edge-TTS fails and we're on macOS
                if MacOSTTS.available():
                    print(f"    [!] Edge-TTS unavailable ({last_err}); falling back to offline macOS TTS...", flush=True)
                    return MacOSTTS().synthesize(text=text, output_path=output_path, voice=voice, rate=rate)
                raise last_err

        with open(output_path, "wb") as f:
            f.write(raw_audio)

        # Estimate duration from last word timestamp or audio file
        total_duration = words[-1].end_sec + 0.3 if words else 1.0

        return AudioResult(
            audio_path=output_path,
            duration_sec=total_duration,
            words=words,
            text=cleaned_text
        )

    def synthesize(
        self,
        text: str,
        output_path: str,
        voice: Optional[str] = None,
        rate: str = "+0%"
    ) -> AudioResult:
        """Synchronous wrapper for speech synthesis."""
        selected_voice = self._resolve_voice(voice or self.default_voice)
        return asyncio.run(self._synthesize_async(
            text=text,
            voice=selected_voice,
            output_path=output_path,
            rate=rate
        ))

    def synthesize_scenes(
        self,
        scenes: List[Dict],
        output_dir: str,
        voice: Optional[str] = None,
        rate: str = "+5%"
    ) -> List[Tuple[Dict, AudioResult]]:
        """
        Synthesize individual audio clips for a list of scenes.
        Returns list of tuples (scene_data, audio_result).
        """
        os.makedirs(output_dir, exist_ok=True)
        results = []
        selected_voice = self._resolve_voice(voice or self.default_voice)

        for i, scene in enumerate(scenes):
            audio_filename = f"scene_{i + 1:02d}.mp3"
            audio_path = os.path.join(output_dir, audio_filename)
            res = self.synthesize(
                text=scene["text"],
                output_path=audio_path,
                voice=selected_voice,
                rate=rate
            )
            results.append((scene, res))

        return results


# ------------------------------------------------------------------ Gemini TTS
SILENCE_LEVEL = 400  # of 32767: samples quieter than this at either end of a clip count as silence
PUNCTUATION = ".,!?;:\"'“”‘’()…।—-"


def spread_words(text: str, start: float, end: float) -> List[WordTimestamp]:
    """Estimate when each word of *text* is spoken between *start* and *end* seconds.

    Each word gets a share of the time by its length, plus a little for the pause that punctuation
    brings. Used only for words whose real time could not be learned (see align_words and GeminiTTS).
    ponytail: an estimate. Measured against Edge-TTS's real word times it is 0.12 s off for the
    median word and over 0.4 s off for one word in ten.
    """
    tokens = text.split()
    if not tokens:
        return []
    weights = [len(t) + (5 if t[-1] in ".!?।…" else 3 if t[-1] in ",;:—" else 1) for t in tokens]
    per_weight = max(end - start, 0.0) / sum(weights)
    words, cursor = [], start
    for token, weight in zip(tokens, weights):
        spoken = len(token) * per_weight  # the rest of the share is the pause after the word
        words.append(WordTimestamp(
            word=token.strip(PUNCTUATION) or token,
            start_sec=cursor,
            end_sec=cursor + spoken,
            duration_sec=spoken,
        ))
        cursor += weight * per_weight
    return words


def voiced_span(samples: bytes, rate: int) -> Tuple[float, float]:
    """Seconds at which speech begins and ends inside 16-bit mono *samples* (the silence at both ends left out)."""
    levels = array.array("h", samples[: len(samples) // 2 * 2])
    loud = [i for i in (
        next((i for i, level in enumerate(levels) if abs(level) > SILENCE_LEVEL), None),
        next((i for i in range(len(levels) - 1, -1, -1) if abs(levels[i]) > SILENCE_LEVEL), None),
    ) if i is not None]
    if len(loud) < 2:
        return 0.0, len(levels) / rate
    return loud[0] / rate, (loud[1] + 1) / rate


def align_words(text: str, heard: List[Tuple[str, float, float]], start: float, end: float) -> List[WordTimestamp]:
    """Give every word of *text* a time from *heard*, the (word, start, end) list a transcription returned.

    A script word the transcription heard takes its real time. Words it heard differently ("99%" as
    "ninety nine percent") share the time between their nearest matched neighbours, by length.
    """
    tokens = text.split()
    plain = lambda word: re.sub(r"\W", "", word.lower())
    matcher = difflib.SequenceMatcher(None, [plain(t) for t in tokens], [plain(h[0]) for h in heard], autojunk=False)
    real: Dict[int, Tuple[float, float]] = {}
    for block in matcher.get_matching_blocks():
        for k in range(block.size):
            real[block.a + k] = heard[block.b + k][1:]
    words: List[WordTimestamp] = []
    i = 0
    while i < len(tokens):
        if i in real:
            word_start, word_end = real[i]
            words.append(WordTimestamp(tokens[i].strip(PUNCTUATION) or tokens[i], word_start, word_end, word_end - word_start))
            i += 1
            continue
        j = i
        while j < len(tokens) and j not in real:
            j += 1
        gap_start = words[-1].end_sec if words else start
        gap_end = real[j][0] if j < len(tokens) else end
        words += spread_words(" ".join(tokens[i:j]), gap_start, max(gap_start, gap_end))
        i = j
    return words


class GeminiTTS:
    """Voice-over from Gemini's speech model. Gemini does not say when each word is spoken, which the
    subtitles and the scene cuts need, so the voice-over is sent to its transcription model, which does."""

    def __init__(self, voice: str = DEFAULT_GEMINI_VOICE):
        self.voice = resolve_gemini_voice(voice)

    def synthesize(self, text: str, output_path: str, style_prompt: str = "") -> Optional[AudioResult]:
        """Speak *text* into a WAV file, with a time for each of its words. None when Gemini does not deliver."""
        from faceless_shorts.integrations import GeminiClient, GEMINI_TTS_RATE

        client = GeminiClient()
        cleaned = re.sub(r"[\*\_#\[\]\(\)]", "", text).strip()
        samples = client.speak(cleaned, self.voice, style_prompt=style_prompt)
        if not samples:
            return None
        os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
        with wave.open(output_path, "wb") as out:
            out.setnchannels(1)
            out.setsampwidth(2)
            out.setframerate(GEMINI_TTS_RATE)
            out.writeframes(samples)
        speech_start, speech_end = voiced_span(samples, GEMINI_TTS_RATE)
        with open(output_path, "rb") as handle:
            heard = client.word_times(handle.read())
        if heard:
            words = align_words(text, heard, speech_start, speech_end)
        else:
            print("    [!] Word times could not be learned, so they are estimated: subtitles and scene cuts may run early or late.")
            words = spread_words(text, speech_start, speech_end)
        return AudioResult(
            audio_path=output_path,
            duration_sec=len(samples) / 2 / GEMINI_TTS_RATE,
            words=words,
            text=text,
        )


def resolve_gemini_voice(name: Optional[str]) -> str:
    """The Gemini voice called *name*, whatever its capitals; the default voice for any other name."""
    return next((v for v in GEMINI_VOICES if v.lower() == (name or "").lower()), DEFAULT_GEMINI_VOICE)


def probe_audio_duration(audio_path: str) -> float:
    """Return audio duration in seconds via ffprobe, or a safe fallback."""
    import subprocess
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", audio_path],
            capture_output=True, text=True, timeout=10,
        )
        val = float((out.stdout or "").strip())
        if val > 0:
            return val
    except Exception:
        pass
    return 15.0


def load_custom_voiceover(audio_path: str, full_text: str, language: str = "en") -> AudioResult:
    """Load a user-recorded voiceover file and align script words to it via Gemini/Whisper or estimation."""
    duration = probe_audio_duration(audio_path)
    heard: Optional[List[Tuple[str, float, float]]] = None
    try:
        from faceless_shorts.integrations import GeminiClient
        if GeminiClient.key_source() is not None:
            with open(audio_path, "rb") as handle:
                heard = GeminiClient().word_times(handle.read())
    except Exception:
        heard = None
    if heard:
        words = align_words(full_text, heard, 0.0, duration)
    else:
        words = spread_words(full_text, 0.0, duration)
    return AudioResult(audio_path=audio_path, duration_sec=duration, words=words, text=full_text)


# ------------------------------------------------------------------ macOS Built-in Offline TTS (`say`)
class MacOSTTS:
    """100% free, zero-credit offline TTS using macOS built-in `say` voices (English & Hindi)."""

    def __init__(self, default_voice: str = DEFAULT_MACOS_VOICE):
        self.default_voice = default_voice or DEFAULT_MACOS_VOICE

    @staticmethod
    def available() -> bool:
        return bool(shutil.which("say"))

    def _resolve_voice(self, voice_name: Optional[str], text: str) -> str:
        # Hindi Devanagari text automatically uses Lekha if no explicit Hindi voice was given
        is_hindi = any("\u0900" <= c <= "\u097F" for c in (text or ""))
        raw = (voice_name or "").strip()
        if raw in MACOS_VOICES:
            return raw
        for k in MACOS_VOICES:
            if k.lower() == raw.lower():
                return k
        if is_hindi or "hi-" in raw.lower() or raw.lower() in ("madhur", "swara", "lekha"):
            return "Lekha"
        # Sensible gender/age mapping when falling back from Edge-TTS voice names
        edge_info = VOICES.get(raw.lower())
        if edge_info:
            if edge_info.get("age") == "child":
                return "Junior"
            return "Daniel" if edge_info.get("gender") == "male" else "Samantha"
        return self.default_voice if self.default_voice in MACOS_VOICES else DEFAULT_MACOS_VOICE

    @staticmethod
    def _rate_to_wpm(rate: str) -> int:
        base = 180
        m = re.match(r"^([+-]?\d+)%$", (rate or "").strip())
        if m:
            pct = max(-40, min(60, int(m.group(1))))
            return max(100, min(280, int(base * (1.0 + pct / 100.0))))
        return base

    def synthesize(
        self,
        text: str,
        output_path: str,
        voice: Optional[str] = None,
        rate: str = "+0%",
    ) -> AudioResult:
        if not self.available():
            raise RuntimeError("macOS `say` command is not available on this machine.")
        os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
        chosen = self._resolve_voice(voice or self.default_voice, text)
        cleaned = TTSEngine._clean_text(text, chosen)
        if not re.search(r"\w", cleaned, flags=re.UNICODE):
            cleaned = "hmm"
        wpm = self._rate_to_wpm(rate)

        with tempfile.TemporaryDirectory() as tmp:
            wav_path = os.path.join(tmp, "speech.wav")
            say_base = ["say", "-r", str(wpm), "--file-format=WAVE", "--data-format=LEI16@22050", "-o", wav_path]
            res = subprocess.run(
                ["say", "-v", chosen, "-r", str(wpm), "--file-format=WAVE", "--data-format=LEI16@22050", "-o", wav_path, cleaned],
                capture_output=True, text=True, timeout=60,
            )
            if res.returncode != 0 or not os.path.exists(wav_path):
                # Fallback to system default voice if chosen voice isn't installed
                res2 = subprocess.run(
                    [*say_base, cleaned],
                    capture_output=True, text=True, timeout=60,
                )
                if res2.returncode != 0 or not os.path.exists(wav_path):
                    raise RuntimeError(f"macOS say failed: {res2.stderr or res.stderr}")

            ffmpeg_bin = shutil.which("ffmpeg") or "ffmpeg"
            ext = os.path.splitext(output_path)[1].lower()
            cmd = [ffmpeg_bin, "-y", "-i", wav_path]
            if ext == ".wav":
                cmd += ["-ar", "24000", "-ac", "1", output_path]
            else:
                cmd += ["-c:a", "libmp3lame", "-b:a", "192k", "-ar", "44100", output_path]
            conv = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
            if conv.returncode != 0 or not os.path.exists(output_path):
                raise RuntimeError(f"Could not encode macOS TTS audio: {conv.stderr}")

        duration = probe_audio_duration(output_path)
        words = spread_words(cleaned, 0.0, duration)
        return AudioResult(audio_path=output_path, duration_sec=duration, words=words, text=cleaned)
