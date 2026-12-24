"""The built-in sample project (1.2.78): new users see a result in under a minute, without a video of their own.

assets/sample/sharkyclips-sample.mp4 is 104 s of the synthetic demo stream (docs/demo/make_sample.py:
an ffmpeg-drawn game, the OS speech voice, the logo as facecam, no third-party content) and
transcript.json its Whisper transcript, made once when the sample was built. So the sample runs the
normal Easy pipeline (import -> highlights -> renders) but skips everything slow: no transcription,
no AI titles (TITLES below), no voice pass, no strict swear check (meta "sample": true).
"""

from __future__ import annotations

import json
from pathlib import Path

from .errors import SharkyClipsError
from .project import Project, make_project_id, project_for_id

ASSET = Path(__file__).resolve().parent / "assets" / "sample"
VIDEO = ASSET / "sharkyclips-sample.mp4"
TRANSCRIPT = ASSET / "transcript.json"
TITLE = "SharkyClips sample: Neon Drift"
# 1.2.125: the camera box of the shipped video (docs/demo/make_sample.py draws it there): the vertical clip shows the
# whole camera on top and the whole counter under it, on every PC, without a search
FACECAM = {"x": 952 / 1280, "y": 480 / 720, "w": 304 / 1280, "h": 216 / 720, "source": "auto", "confidence": 1.0}
# 1.2.125: the sample's titles are ready in every language of the app (only its speech is English): the project's
# name, the clutch, the double, and any other clip of it
TITLES = {
    "en": (TITLE, "1 vs 3, and I won the round!", "Two at once! Did you see that?", "A Neon Drift moment"),
    "tr": ("SharkyClips örneği: Neon Drift", "Bire üç kaldım, raundu aldım!", "İki kişi birden! Gördünüz mü?", "Neon Drift'ten bir an"),
    "es": ("Ejemplo de SharkyClips: Neon Drift", "¡1 contra 3 y gané la ronda!", "¡Dos a la vez! ¿Lo has visto?", "Un momento de Neon Drift"),
    "pt": ("Exemplo do SharkyClips: Neon Drift", "1 contra 3 e ganhei a rodada!", "Dois de uma vez! Você viu?", "Um momento de Neon Drift"),
    "ru": ("Пример SharkyClips: Neon Drift", "1 против 3, и раунд мой!", "Сразу двое! Видели?", "Момент из Neon Drift"),
    "de": ("SharkyClips-Beispiel: Neon Drift", "1 gegen 3 und die Runde gewonnen!", "Zwei auf einmal! Hast du das gesehen?", "Ein Moment aus Neon Drift"),
    "fr": ("Exemple SharkyClips : Neon Drift", "1 contre 3, et je gagne la manche !", "Deux d'un coup ! Vous avez vu ?", "Un moment de Neon Drift"),
    "ar": ("مثال SharkyClips: Neon Drift", "1 ضد 3 وفزت بالجولة!", "اثنان دفعة واحدة! هل رأيتم ذلك؟", "لحظة من Neon Drift"),
    "zh": ("SharkyClips 示例：Neon Drift", "1打3，这一回合我赢了！", "一下干掉两个！看到了吗？", "Neon Drift 精彩瞬间"),
    "ja": ("SharkyClips のサンプル：Neon Drift", "1対3からラウンドを取った！", "一気に2人！見た？", "Neon Drift の名場面"),
    "hu": ("SharkyClips-minta: Neon Drift", "1 a 3 ellen, és megnyertem a kört!", "Kettő egyszerre! Láttad?", "Egy pillanat a Neon Driftből"),
    "pl": ("Przykład SharkyClips: Neon Drift", "1 na 3 i wygrana runda!", "Dwóch naraz! Widzieliście?", "Moment z Neon Drift"),
}


def project_id() -> str:
    src = VIDEO.resolve()
    return make_project_id(src.stem, f"file:{src}:{src.stat().st_size}")


def is_sample(project: Project) -> bool:
    try:
        return bool(project.load_meta().get("sample"))
    except Exception:  # noqa: BLE001
        return False


def prepare() -> Project:
    """The sample's project folder with the shipped transcript in it (before the import job runs)."""
    if not VIDEO.is_file() or not TRANSCRIPT.is_file():
        raise SharkyClipsError("The sample video is missing from this installation.",
                               "Reinstall SharkyClips, or try it with a video of your own.")
    project = project_for_id(project_id())
    project.dir.mkdir(parents=True, exist_ok=True)
    if not project.transcript_path.is_file():
        data = json.loads(TRANSCRIPT.read_text(encoding="utf-8"))
        data["project_id"] = project.id
        project.transcript_path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return project


def texts() -> tuple[str, str, str, str]:
    """The sample's texts in the language the app shows now."""
    from . import config

    return TITLES.get(str(config.get("ui_language") or "en"), TITLES["en"])


def clip_title(cand: dict) -> str:
    said = str(cand.get("text") or "").lower()
    _name, clutch, double, other = texts()
    return clutch if "clutch" in said else double if "double" in said else other


def mark(project: Project) -> None:
    """After the import: a clear title, the camera box and the flag that skips the slow steps."""
    from .web import state

    meta = project.load_meta()
    meta.update(sample=True, title=texts()[0], mode="gaming")
    project.save_meta(meta)
    state.save_review(project, {"facecam": FACECAM})


def localize(project: Project) -> None:
    """The sample's name follows the app's language (called when the sample is shown)."""
    meta = project.load_meta()
    if meta.get("sample") and meta.get("title") != texts()[0] and meta.get("title") in {t[0] for t in TITLES.values()}:
        meta["title"] = texts()[0]
        project.save_meta(meta)


def refuse_publish(project: Project) -> None:
    """The sample is never uploaded anywhere (it isn't the user's content)."""
    if is_sample(project):
        raise SharkyClipsError("This is the sample project: it can't be posted.",
                               "Try SharkyClips with a video of your own to post clips.", code="sample")
