#!/usr/bin/env python3
"""Validate and package the canons as a deterministic, network-free Web page."""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import re
import shutil
import wave
import xml.etree.ElementTree as ET

PLAYER_SCHEMA = "codex-canon-player.v0.1"
SCORE_SCHEMA = "codex-canon-score.v0.1"
ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
STATIC_DIR = Path(__file__).resolve().parent / "static"


class BuildError(ValueError):
    """An input cannot produce a safe, synchronized offline player."""


def _read_json(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise BuildError(f"Cannot read JSON {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise BuildError(f"Expected a JSON object: {path}")
    return value


def _source_path(repo: Path, relative: str) -> Path:
    if not isinstance(relative, str) or not relative or "\\" in relative:
        raise BuildError(f"Invalid repository-relative path: {relative!r}")
    pure = PurePosixPath(relative)
    if pure.is_absolute() or ".." in pure.parts or "." in pure.parts:
        raise BuildError(f"Path must stay inside the repository: {relative!r}")
    root = repo.resolve()
    path = (root / Path(*pure.parts)).resolve()
    try:
        path.relative_to(root)
    except ValueError as exc:
        raise BuildError(f"Path escapes the repository: {relative!r}") from exc
    if not path.is_file():
        raise BuildError(f"Missing input file: {relative}")
    return path


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _identifier(value: object, label: str) -> str:
    if not isinstance(value, str) or not ID_RE.fullmatch(value):
        raise BuildError(f"{label} must be a lowercase ID: {value!r}")
    return value


def _text(value: object, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise BuildError(f"{label} must be nonempty text")
    return value


def _number(value: object, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise BuildError(f"{label} must be a finite number")
    return float(value)


def _validate_svg(path: Path) -> None:
    try:
        root = ET.parse(path).getroot()
    except (OSError, ET.ParseError) as exc:
        raise BuildError(f"Invalid SVG {path}: {exc}") from exc
    if root.tag.rsplit("}", 1)[-1].lower() != "svg":
        raise BuildError(f"Plate is not an SVG: {path}")
    for element in root.iter():
        tag = element.tag.rsplit("}", 1)[-1].lower()
        if tag in {"script", "foreignobject", "iframe", "audio", "video"}:
            raise BuildError(f"Active SVG element is not allowed: {tag} in {path}")
        for key, value in element.attrib.items():
            attribute = key.rsplit("}", 1)[-1].lower()
            if attribute == "href" and value and not value.startswith(("#", "data:")):
                raise BuildError(f"External SVG reference is not allowed in {path}: {value}")
            if attribute == "style" and ("@import" in value or re.search(r"url\(\s*['\"]?(?!#|data:)", value)):
                raise BuildError(f"External SVG style reference is not allowed in {path}")


def _validate_score(score: dict, plate_ids: set[str], audio: Path) -> None:
    if score.get("schema") != SCORE_SCHEMA:
        raise BuildError(f"Unsupported score schema: {score.get('schema')!r}")
    duration = _number(score.get("duration_s"), "score duration_s")
    sample_rate = score.get("sample_rate")
    channels = score.get("channels")
    pcm_bits = score.get("pcm_bits")
    if not isinstance(sample_rate, int) or sample_rate <= 0:
        raise BuildError("score sample_rate must be a positive integer")
    if not isinstance(channels, int) or channels <= 0:
        raise BuildError("score channels must be a positive integer")
    if not isinstance(pcm_bits, int) or pcm_bits <= 0 or pcm_bits % 8:
        raise BuildError("score pcm_bits must be a positive whole-byte width")
    if duration <= 0:
        raise BuildError("score duration_s must be positive")

    try:
        with wave.open(str(audio), "rb") as wav:
            actual = (
                wav.getframerate(),
                wav.getnchannels(),
                wav.getsampwidth() * 8,
                wav.getnframes() / wav.getframerate(),
            )
    except (OSError, wave.Error) as exc:
        raise BuildError(f"Invalid WAV {audio}: {exc}") from exc
    expected = (sample_rate, channels, pcm_bits, duration)
    if actual[:3] != expected[:3]:
        raise BuildError(f"WAV format {actual[:3]} does not match score {expected[:3]}")
    if abs(actual[3] - duration) > 1.0 / sample_rate:
        raise BuildError(f"WAV duration {actual[3]:.6f}s does not match score {duration:.6f}s")

    voices = score.get("voices")
    if not isinstance(voices, list) or not voices:
        raise BuildError("score voices must be a nonempty list")
    voice_ids: set[str] = set()
    for index, voice in enumerate(voices):
        if not isinstance(voice, dict):
            raise BuildError(f"voice {index} must be an object")
        voice_id = _identifier(voice.get("id"), f"voice {index} id")
        if voice_id in voice_ids:
            raise BuildError(f"Duplicate voice ID: {voice_id}")
        voice_ids.add(voice_id)
        _text(voice.get("name"), f"voice {voice_id} name")
        pan = _number(voice.get("pan"), f"voice {voice_id} pan")
        if not -1 <= pan <= 1:
            raise BuildError(f"voice {voice_id} pan must be within [-1, 1]")

    sections = score.get("sections")
    if not isinstance(sections, list) or not sections:
        raise BuildError("score sections must be a nonempty list")
    section_ids: set[str] = set()
    previous_end = 0.0
    for index, section in enumerate(sections):
        if not isinstance(section, dict):
            raise BuildError(f"section {index} must be an object")
        section_id = _identifier(section.get("id"), f"section {index} id")
        if section_id in section_ids:
            raise BuildError(f"Duplicate section ID: {section_id}")
        section_ids.add(section_id)
        _text(section.get("title"), f"section {section_id} title")
        start = _number(section.get("start_s"), f"section {section_id} start_s")
        end = _number(section.get("end_s"), f"section {section_id} end_s")
        if abs(start - previous_end) > 1e-6 or end <= start or end > duration + 1e-6:
            raise BuildError(f"Section {section_id} is not contiguous and ordered within the score")
        if section.get("plate") not in plate_ids:
            raise BuildError(f"Section {section_id} references unknown plate {section.get('plate')!r}")
        previous_end = end
    if abs(previous_end - duration) > 1e-6:
        raise BuildError("The final section must end at duration_s")

    events = score.get("events")
    if not isinstance(events, list) or not events:
        raise BuildError("score events must be a nonempty list")
    previous_time = 0.0
    for index, event in enumerate(events):
        if not isinstance(event, dict):
            raise BuildError(f"event {index} must be an object")
        time_s = _number(event.get("time_s"), f"event {index} time_s")
        if time_s < previous_time or time_s < 0 or time_s >= duration:
            raise BuildError(f"event {index} is not ordered within the score")
        previous_time = time_s
        _text(event.get("kind"), f"event {index} kind")
        notes = event.get("notes")
        if not isinstance(notes, list):
            raise BuildError(f"event {index} notes must be a list")
        articulated: set[str] = set()
        for note in notes:
            if not isinstance(note, dict) or note.get("voice") not in voice_ids:
                raise BuildError(f"event {index} references an unknown voice")
            voice_id = note["voice"]
            if voice_id in articulated:
                raise BuildError(f"event {index} articulates voice {voice_id} more than once")
            articulated.add(voice_id)
            _text(note.get("swara"), f"event {index} swara")
            _text(note.get("ratio"), f"event {index} ratio")


def build_player(repo: Path, output: Path | None = None) -> dict:
    """Build the offline player and return its manifest."""
    repo = repo.resolve()
    output = (output or repo / "binding" / "out" / "canon-player").resolve()
    if output == repo or output in repo.parents:
        raise BuildError("Output must be a child directory, not the repository or its ancestor")
    config = _read_json(repo / "canon-player.json")
    if config.get("schema") != PLAYER_SCHEMA:
        raise BuildError(f"Unsupported player schema: {config.get('schema')!r}")
    title = _text(config.get("title"), "player title")
    canons = config.get("canons")
    if not isinstance(canons, list) or not canons:
        raise BuildError("player canons must be a nonempty list")

    packaged: list[dict] = []
    canon_ids: set[str] = set()
    copies: list[tuple[Path, Path]] = []
    for canon_index, canon in enumerate(canons):
        if not isinstance(canon, dict):
            raise BuildError(f"canon {canon_index} must be an object")
        canon_id = _identifier(canon.get("id"), f"canon {canon_index} id")
        if canon_id in canon_ids:
            raise BuildError(f"Duplicate canon ID: {canon_id}")
        canon_ids.add(canon_id)
        canon_title = _text(canon.get("title"), f"canon {canon_id} title")
        score_path = _source_path(repo, canon.get("score"))
        audio_path = _source_path(repo, canon.get("audio"))
        score = _read_json(score_path)
        plates = canon.get("plates")
        if not isinstance(plates, list) or not plates:
            raise BuildError(f"canon {canon_id} plates must be a nonempty list")
        plate_ids: set[str] = set()
        packed_plates: list[dict] = []
        for plate_index, plate in enumerate(plates):
            if not isinstance(plate, dict):
                raise BuildError(f"canon {canon_id} plate {plate_index} must be an object")
            plate_id = _identifier(plate.get("id"), f"plate {plate_index} id")
            if plate_id in plate_ids:
                raise BuildError(f"Duplicate plate ID in {canon_id}: {plate_id}")
            plate_ids.add(plate_id)
            plate_title = _text(plate.get("title"), f"plate {plate_id} title")
            plate_path = _source_path(repo, plate.get("path"))
            _validate_svg(plate_path)
            relative = f"media/{canon_id}/{plate_id}.svg"
            copies.append((plate_path, output / relative))
            packed_plates.append({
                "id": plate_id,
                "title": plate_title,
                "src": relative,
                "sha256": _sha256(plate_path),
            })
        _validate_score(score, plate_ids, audio_path)
        audio_relative = f"media/{canon_id}/audio.wav"
        copies.append((audio_path, output / audio_relative))
        packaged.append({
            "id": canon_id,
            "title": canon_title,
            "audio": audio_relative,
            "audio_sha256": _sha256(audio_path),
            "duration_s": score["duration_s"],
            "sample_rate": score["sample_rate"],
            "voices": score["voices"],
            "sections": score["sections"],
            "events": score["events"],
            "plates": packed_plates,
        })

    if output.exists():
        shutil.rmtree(output)
    output.mkdir(parents=True)
    for source, destination in copies:
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
    for name in ("index.html", "player.css", "player.js"):
        shutil.copyfile(STATIC_DIR / name, output / name)

    manifest = {"schema": PLAYER_SCHEMA, "title": title, "canons": packaged}
    manifest_json = json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    (output / "manifest.json").write_text(manifest_json, encoding="utf-8")
    script_json = json.dumps(manifest, ensure_ascii=True, separators=(",", ":"), sort_keys=True)
    (output / "manifest.js").write_text(
        "'use strict';\nglobalThis.CODEX_CANON_MANIFEST=" + script_json.replace("</", "<\\/") + ";\n",
        encoding="utf-8",
    )
    checksum_lines = []
    for path in sorted(p for p in output.rglob("*") if p.is_file()):
        checksum_lines.append(f"{_sha256(path)}  {path.relative_to(output).as_posix()}")
    (output / "SHA256SUMS.txt").write_text("\n".join(checksum_lines) + "\n", encoding="utf-8")
    return manifest
