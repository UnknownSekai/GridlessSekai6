from __future__ import annotations

import codecs
import gzip
import json
import os
from typing import TYPE_CHECKING, Literal

if TYPE_CHECKING:
    from rg_converters.core.score import Score

ChartFormat = Literal[
    "sus", "usc", "next_sekai", "chart_cyanvas", "mmws", "ccmmws", "unchmmws", "pjsk", "bdon"
]

LEVELDATA_EXTS = (".json.gz", ".json", ".nsld", ".gz")
# other formats rg-converters reads, told apart by extension (also the format id)
RG_EXTS = (".mmws", ".ccmmws", ".unchmmws", ".pjsk", ".bdon")
CHART_EXTS = (".sus", ".usc", *RG_EXTS, *LEVELDATA_EXTS)
CHART_TYPES_TEXT = (
    ".sus, .usc, MikuMikuWorld (.mmws, .ccmmws, .unchmmws), .pjsk, .bdon "
    "or Next SEKAI / Chart Cyanvas LevelData (.json, .json.gz, .nsld, .gz)"
)
CHART_FILETYPES = [
    ("Charts", "*.sus *.usc *.mmws *.ccmmws *.unchmmws *.pjsk *.bdon *.json *.gz *.nsld"),
    ("SUS chart", "*.sus"),
    ("USC chart", "*.usc"),
    ("MikuMikuWorld project", "*.mmws *.ccmmws *.unchmmws"),
    ("PJSK / BDON", "*.pjsk *.bdon"),
    ("Next SEKAI / Chart Cyanvas LevelData", "*.json *.gz *.nsld"),
    ("All", "*.*"),
]
FORMAT_NAMES = {"next_sekai": "Next SEKAI", "chart_cyanvas": "Chart Cyanvas"}


class UnsupportedFeatures(ValueError):
    """LevelData that only loads with error_on_unsupported_feature=False."""

    def __init__(self, path: str, features: list[str], fmt: ChartFormat = "next_sekai"):
        self.format_name = FORMAT_NAMES.get(fmt, fmt)
        super().__init__(f"{os.path.basename(path)} uses unsupported {self.format_name} features")
        self.path = path
        self.features = features


def chart_ext(path: str) -> str:
    """The chart's extension, with a two-part one such as .json.gz kept whole."""
    name = os.path.basename(path).lower()
    for ext in CHART_EXTS:
        if name.endswith(ext):
            return ext
    return os.path.splitext(name)[1]


def is_leveldata(head: bytes) -> bool:
    """Gzip data or a JSON object, by content."""
    if head[:2] == b"\x1f\x8b":
        return True
    if head.startswith(codecs.BOM_UTF8):
        head = head[len(codecs.BOM_UTF8) :]
    return head.lstrip()[:1] == b"{"


def leveldata_format(raw: bytes) -> ChartFormat:
    """Chart Cyanvas or Next SEKAI LevelData, by its archetypes (Next SEKAI when it can't tell)."""
    from rg_converters import detect

    if raw.startswith(codecs.BOM_UTF8):
        raw = raw[len(codecs.BOM_UTF8) :]
    return "chart_cyanvas" if "chart_cyanvas" in detect(raw) else "next_sekai"


def chart_format(path: str) -> ChartFormat:
    ext = chart_ext(path)
    if ext == ".sus":
        return "sus"
    if ext == ".usc":
        return "usc"
    if ext in RG_EXTS:
        return ext[1:]
    if ext in LEVELDATA_EXTS:
        with open(path, "rb") as f:
            raw = f.read()
        if not is_leveldata(raw[:64]):
            raise ValueError(
                f"{os.path.basename(path)} is not LevelData (expected gzip or a JSON object)"
            )
        return leveldata_format(raw)
    raise ValueError(f"unsupported chart type '{ext}' (use {CHART_TYPES_TEXT})")


def _check_leveldata(raw: bytes) -> None:
    if raw[:2] == b"\x1f\x8b":
        try:
            raw = gzip.decompress(raw)
        except (OSError, EOFError) as e:
            raise ValueError(f"cannot decompress the LevelData: {e}") from e
    data = json.loads(raw.decode("utf-8-sig"))
    if not isinstance(data, dict) or not isinstance(data.get("entities"), list):
        raise ValueError("not LevelData (no entities list)")


def _feature_lines(message: str) -> list[str]:
    lines = [ln.strip() for ln in message.splitlines()[1:] if ln.strip()]
    return lines or [message]


def load_score(path: str, strict: bool = True) -> Score:
    """Load any supported chart; `strict` only applies to LevelData."""
    ext = chart_ext(path)
    if ext in LEVELDATA_EXTS:
        from rg_converters import UnsupportedFeatureError
        from rg_converters.format.sonolus_leveldata import chart_cyanvas, next_sekai

        with open(path, "rb") as f:
            raw = f.read()
        if not is_leveldata(raw[:64]):
            raise ValueError(
                f"{os.path.basename(path)} is not LevelData (expected gzip or a JSON object)"
            )
        _check_leveldata(raw)
        if raw.startswith(codecs.BOM_UTF8):
            raw = raw[len(codecs.BOM_UTF8) :]
        fmt = leveldata_format(raw)
        try:
            if fmt == "chart_cyanvas":
                return chart_cyanvas.loads(
                    raw, chart_cyanvas.ImportOptions(error_on_unsupported_feature=strict)
                )
            return next_sekai.loads(
                raw,
                next_sekai.ImportOptions(
                    error_on_unsupported_feature=strict,
                    attempt_attached_note_convert=True,
                ),
            )
        except UnsupportedFeatureError as e:
            raise UnsupportedFeatures(path, _feature_lines(str(e)), fmt) from e
    fmt = chart_format(path)

    import rg_converters.format

    return rg_converters.format.get(fmt).load(path)


def note_count(score: Score) -> int:
    """The game's note count: rg's combo, plus damage notes (traces in game, judged the other way round)."""
    damage = sum(1 for n in score.notes if getattr(n, "type", None) == "damage" and not getattr(n, "fake", False))
    return int(score.combo_count) + damage


def sus_text(path: str) -> str:
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def leveldata_text(score: Score, from_sus: bool = False) -> str:
    """The score as uncompressed Next SEKAI LevelData (TextAsset.text cannot hold gzip).

    `from_sus` turns SUS guides into Next SEKAI guides: a smooth fade on their own layer.
    """
    from rg_converters.format.sonolus_leveldata import next_sekai

    data, _ = next_sekai.dumps(
        score,
        next_sekai.ExportOptions(
            compressed=False,
            smooth_guide_fade=from_sus,
            use_guide_layer=from_sus,
        ),
    )
    return data.decode("utf-8")


def chart_offset_seconds(score: Score) -> float:
    """The chart's own offset as the LevelData bgmOffset it exports to.

    rg-converters stores SUS #WAVEOFFSET (negated), USC offset and LevelData bgmOffset this way.
    """
    return float(score.metadata.waveoffset)


def offset_ms_for(score: Score) -> int:
    """The builder offset_ms (positive: the song starts later) matching the chart's own offset
    (positive bgmOffset: the chart starts that far into the song)."""
    return -round(chart_offset_seconds(score) * 1000)


# label -> (rg-converters format id, output extension)
EXPORT_FORMATS = {
    "SUS": ("sus", ".sus"),
    "USC": ("usc", ".usc"),
    "MikuMikuWorld (.mmws)": ("mmws", ".mmws"),
    "MikuMikuWorld for Chart Cyanvas (.ccmmws)": ("ccmmws", ".ccmmws"),
    "MikuMikuWorld for UntitledCharts (.unchmmws)": ("unchmmws", ".unchmmws"),
    "Next SEKAI LevelData": ("next_sekai", ".json.gz"),
    "Chart Cyanvas LevelData": ("chart_cyanvas", ".json.gz"),
    "UntitledSekai LevelData": ("untitled_sekai", ".json.gz"),
}


def export_score(score: Score, format_id: str, dst: str) -> None:
    """Write `score` in another format; whatever that format cannot hold is lost."""
    import rg_converters.format

    data, _ = rg_converters.format.get(format_id).dumps(score)
    if isinstance(data, str):
        data = data.encode("utf-8")
    with open(dst, "wb") as f:
        f.write(data)
