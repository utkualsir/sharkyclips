"""Issue #64 (1.2.135): a model folder without its big file (or with half of it) counted as "downloaded".

The caches here are made up: small files in the real formats, served by a local server. The computer's own
Hugging Face cache is never read or written."""

from __future__ import annotations

import errno
import hashlib
import json
import os
import shutil
import struct
import zipfile
from pathlib import Path

import huggingface_hub.constants
import pytest
from test_installer_app import _Handler, server  # noqa: F401 - the fixture

from sharkyclips import components, models, transcribe
from sharkyclips.errors import SharkyClipsError, is_user_fix
from sharkyclips.hardware import MLX_REPOS, BackendPlan

COMMIT = "c" * 40
TINY = "Systran/faster-whisper-tiny"
TURBO = "mobiuslabsgmbh/faster-whisper-large-v3-turbo"


def ct2_file(n: int = 4, each: int = 5000) -> bytes:
    """A model.bin as CTranslate2 writes it (version 6): header, variables, aliases."""
    def s(text: str) -> bytes:
        return struct.pack("<H", len(text) + 1) + text.encode() + b"\0"

    out = struct.pack("<I", 6) + s("WhisperSpec") + struct.pack("<II", 3, n)
    for i in range(n):
        out += s(f"decoder/layer_{i}/weight") + struct.pack("<BI", 1, each) + struct.pack("<BI", 1, each)
        out += bytes((i + j) % 251 for j in range(each))
    return out + struct.pack("<I", 1) + s("decoder/projection") + s("decoder/layer_0/weight")


WHISPER = {"config.json": b'{"alignment_heads": []}', "model.bin": ct2_file(), "tokenizer.json": b'{"model": {}}',
           "vocabulary.txt": b"a\nb\nc\n"}


def listing(files: dict[str, bytes], commit: str = COMMIT) -> dict:
    sib = []
    for name, data in {".gitattributes": b"x", "README.md": b"# x", **files}.items():
        s = {"rfilename": name, "size": len(data), "blobId": hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()}
        if name.endswith((".bin", ".npz", ".safetensors")):
            s["lfs"] = {"sha256": hashlib.sha256(data).hexdigest(), "size": len(data)}
        sib.append(s)
    return {"sha": commit, "siblings": sib}


def publish(h, repo: str, files: dict[str, bytes], commit: str = COMMIT) -> None:
    h.json_routes[f"/api/models/{repo}?blobs=true"] = listing(files, commit)
    h.json_routes[f"/api/models/{repo}/revision/{commit}?blobs=true"] = listing(files, commit)
    for name, data in files.items():
        h.files[f"/{repo}/resolve/{commit}/{name}"] = data


def cached(root: Path, repo: str, files: dict[str, bytes], commit: str = COMMIT, ref: bool = True, tree: bool = False) -> Path:
    base = root / ("models--" + repo.replace("/", "--"))
    snap = base / "snapshots" / commit
    snap.mkdir(parents=True, exist_ok=True)
    for name, data in files.items():
        (snap / name).write_bytes(data)
    if ref:
        (base / "refs").mkdir(exist_ok=True)
        (base / "refs" / "main").write_text(commit, encoding="utf-8")
    if tree:
        (base / "trees").mkdir(exist_ok=True)
        (base / "trees" / f"{commit}.json").write_text(json.dumps({"format_version": 1, "files": {
            k: {"size": len(v), "blob_id": "x"} for k, v in WHISPER.items()}}), encoding="utf-8")
    return snap


def fetched(h) -> list[str]:
    return [p.rsplit("/", 1)[-1] for p, _r in h.hits if "/resolve/" in p]


@pytest.fixture()
def hub(server, tmp_path, monkeypatch):  # noqa: F811
    base, h = server
    root = tmp_path / "hub"
    monkeypatch.setenv("HF_ENDPOINT", base)
    monkeypatch.setattr(huggingface_hub.constants, "HF_HUB_CACHE", str(root))
    monkeypatch.setattr(components.time, "sleep", lambda s: None)
    monkeypatch.setattr(transcribe.hardware, "gpu_fingerprint", lambda *a: "a card")  # CI has none
    publish(h, TINY, WHISPER)
    return root, h


BROKEN = {"missing": None, "empty": b"", "half": WHISPER["model.bin"][: len(WHISPER["model.bin"]) // 2]}


def broken_files(kind: str, name: str = "model.bin", files: dict[str, bytes] = WHISPER) -> dict[str, bytes]:
    out = {k: v for k, v in files.items() if k != name}
    if BROKEN[kind] is not None:
        out[name] = BROKEN[kind]
    return out


# ------------------------------------------------------------------ what counts as "downloaded"


@pytest.mark.parametrize("tree", [False, True])
@pytest.mark.parametrize("kind", list(BROKEN))
def test_a_cache_without_its_whole_model_file_is_not_ready(hub, kind, tree):
    root, h = hub
    cached(root, TINY, broken_files(kind), tree=tree)
    assert not models.is_cached("tiny")
    assert not components.whisper_present("tiny")
    assert not h.hits  # found out without the internet


@pytest.mark.parametrize("kind", list(BROKEN))
def test_only_the_missing_file_is_downloaded_and_the_app_goes_on(hub, kind):
    root, h = hub
    snap = cached(root, TINY, broken_files(kind))
    seen: list[tuple[int, int]] = []
    out = models.ensure("tiny", on_bytes=lambda n, t: seen.append((n, t)))
    assert out == snap and (snap / "model.bin").read_bytes() == WHISPER["model.bin"]
    assert fetched(h) == ["model.bin"]
    assert seen[-1] == (len(WHISPER["model.bin"]),) * 2  # the progress counts what is really fetched
    assert models.is_cached("tiny")
    n = len(h.hits)
    assert models.faster_whisper_model_path("tiny") == str(snap) and len(h.hits) == n


@pytest.mark.parametrize("kind", list(BROKEN))
def test_the_setup_never_says_present_for_half_a_model(hub, kind):
    """#64: setup said "done", and nothing had been downloaded."""
    root, h = hub
    cached(root, TINY, broken_files(kind))
    got: list[dict] = []
    prog = components.Progress([{"id": "whisper", "size_mb": 1}], got.append)
    components.install_whisper("tiny", prog, "whisper", lambda: False)
    assert got[-1]["items"][0]["status"] == "done" and fetched(h) == ["model.bin"]
    assert models.is_cached("tiny")


@pytest.mark.parametrize("ref,tree", [(True, False), (True, True), (False, False)])
def test_a_whole_old_cache_is_never_downloaded_again(hub, ref, tree):
    root, h = hub
    snap = cached(root, TINY, WHISPER, ref=ref, tree=tree)
    assert models.is_cached("tiny") and models.faster_whisper_model_path("tiny") == str(snap)
    prog = components.Progress([{"id": "whisper", "size_mb": 1}], lambda d: None)
    components.install_whisper("tiny", prog, "whisper", lambda: False)
    assert not h.hits


def test_a_whole_older_copy_is_used_when_the_newer_one_was_cut_off(hub):
    root, h = hub
    old = cached(root, TINY, WHISPER, commit="a" * 40)
    cached(root, TINY, broken_files("missing"), commit="b" * 40)  # refs/main points here now
    assert models.is_cached("tiny") and models.faster_whisper_model_path("tiny") == str(old) and not h.hits


@pytest.mark.parametrize("name", ["config.json", "tokenizer.json", "vocabulary.txt"])
def test_a_missing_or_cut_small_file_is_noticed(hub, name):
    root, h = hub
    snap = cached(root, TINY, WHISPER)
    (snap / name).write_bytes(b"" if name.endswith("txt") else b'{"a": ')
    assert not models.is_cached("tiny")
    models.ensure("tiny")
    assert (snap / name).read_bytes() == WHISPER[name] and fetched(h) == [name]


def test_the_big_models_need_their_sound_settings_too(hub):
    """large-v3 hears 128 bands; without preprocessor_config.json faster-whisper would take 80."""
    root, h = hub
    files = {**WHISPER, "preprocessor_config.json": b'{"feature_size": 128}'}
    publish(h, TURBO, files)
    cached(root, TURBO, WHISPER)
    assert not models.is_cached("large-v3-turbo")
    models.ensure("large-v3-turbo")
    assert models.is_cached("large-v3-turbo") and fetched(h) == ["preprocessor_config.json"]


def test_a_model_file_of_an_unknown_format_is_not_called_broken(tmp_path):
    f = tmp_path / "model.bin"
    f.write_bytes(struct.pack("<I", 99) + b"something newer")
    assert models.whole(f)


@pytest.mark.parametrize("kind", ["npz", "safetensors"])
def test_the_mac_model_is_checked_the_same_way(hub, tmp_path, kind):
    root, h = hub
    if kind == "npz":
        name, repo = "weights.npz", MLX_REPOS["small"]
        p = tmp_path / "w.npz"
        with zipfile.ZipFile(p, "w") as z:
            z.writestr("a.npy", bytes(range(256)) * 20)
        data = p.read_bytes()
    else:
        name, repo = "weights.safetensors", MLX_REPOS["large-v3-turbo"]
        head = json.dumps({"a": {"dtype": "F32", "shape": [1000], "data_offsets": [0, 4000]}}).encode()
        data = struct.pack("<Q", len(head)) + head + bytes(4000)
    files = {"config.json": b'{"n_mels": 80}', name: data}
    publish(h, repo, files)
    for bad in (None, b"", data[: len(data) // 2]):
        snap = cached(root, repo, {"config.json": files["config.json"], **({name: bad} if bad is not None else {})})
        if bad is None:
            (snap / name).unlink(missing_ok=True)
        assert not models.is_cached(repo, mlx=True)
        h.hits.clear()
        assert models.mlx_model_path(repo) == str(snap)
        assert (snap / name).read_bytes() == data and fetched(h) == [name] and models.is_cached(repo, mlx=True)
        shutil.rmtree(root)


# ------------------------------------------------------------------ a download that is cut off


def test_a_cut_off_download_goes_on_where_it_stopped(hub):
    root, h = hub
    big = {**WHISPER, "model.bin": ct2_file(3, 1_000_000)}  # downloads read 1 MB chunks
    publish(h, TINY, big)

    class Closed(BaseException):
        """The app is closed: nothing after it runs."""

    def close(n: int, total: int) -> None:
        if n > 1_500_000:
            raise Closed

    with pytest.raises(Closed):
        models.ensure("tiny", on_bytes=close)
    assert not models.is_cached("tiny")
    assert not (root / "models--Systran--faster-whisper-tiny" / "refs" / "main").exists()  # written last
    h.hits.clear()
    out = models.ensure("tiny")
    assert (out / "model.bin").read_bytes() == big["model.bin"]
    got = {p.rsplit("/", 1)[-1]: r for p, r in h.hits if "/resolve/" in p}
    assert got["model.bin"].startswith("bytes=2") and "config.json" not in got  # goes on; what was whole stays


def test_a_copy_that_is_cut_off_leaves_no_half_model(hub, monkeypatch):
    """No hard links on this drive (exFAT): the copy ends half way."""
    root, h = hub
    real = shutil.copyfile

    def no_link(*a, **k):
        raise OSError(errno.EPERM, "no links here")

    def half(src, dst, **k):
        data = Path(src).read_bytes()
        Path(dst).write_bytes(data[: len(data) // 2])
        if Path(src).stat().st_size == len(WHISPER["model.bin"]):
            raise KeyboardInterrupt
        return real(src, dst)

    monkeypatch.setattr(os, "link", no_link)
    monkeypatch.setattr(models.shutil, "copyfile", half)
    prog = components.Progress([{"id": "whisper", "size_mb": 1}], lambda d: None)
    with pytest.raises(KeyboardInterrupt):
        components.install_whisper("tiny", prog, "whisper", lambda: False)
    base = root / "models--Systran--faster-whisper-tiny"
    assert not (base / "snapshots" / COMMIT / "model.bin").exists() and not (base / "refs" / "main").exists()
    monkeypatch.setattr(models.shutil, "copyfile", real)
    h.hits.clear()
    assert (models.ensure("tiny") / "model.bin").read_bytes() == WHISPER["model.bin"]
    assert "model.bin" not in fetched(h)  # it was already here


def test_a_model_replaced_at_the_source_repairs_the_copy_that_is_here(hub):
    """Only the missing file, from the same version as the others; a version that is gone = the newest one."""
    root, h = hub
    cached(root, TINY, broken_files("missing"), commit="d" * 40)
    out = models.ensure("tiny")
    assert out.name == COMMIT and models.is_cached("tiny")


# ------------------------------------------------------------------ what the server says is not trusted


@pytest.mark.parametrize("bad", ["vocabulary./../../../../evil.json", r"vocabulary.\..\..\..\evil.json", "vocabulary.txt.new"])
def test_a_file_name_from_the_server_never_leaves_the_folder(hub, bad):
    root, h = hub
    publish(h, TINY, {**WHISPER, bad: b"{}"})
    snap = models.ensure("tiny")
    assert sorted(p.name for p in snap.iterdir()) == sorted(WHISPER)
    assert not [p for p in root.parent.rglob("*evil*")]


def test_a_mac_file_name_from_the_server_never_leaves_the_folder(hub):
    root, h = hub
    repo = "mlx-community/test"
    publish(h, repo, {"config.json": b"{}", "weights.npz": b"x", r"..\..\evil.json": b"{}", "C:evil.json": b"{}"})
    with pytest.raises(SharkyClipsError):
        models.ensure(repo, mlx=True)  # the weights are no real file: only the names matter here
    assert not [p for p in root.parent.rglob("*evil*")]


@pytest.mark.parametrize("sha", ["../../../out", r"..\..\out", "C:/out", "main", "", None])
def test_a_version_name_from_the_server_must_be_a_version(hub, sha):
    root, h = hub
    h.json_routes[f"/api/models/{TINY}?blobs=true"] = {**listing(WHISPER), "sha": sha}
    with pytest.raises(SharkyClipsError) as e:
        models.ensure("tiny")
    assert e.value.code == "model_offline" and fetched(h) == []


@pytest.mark.parametrize("field", ["blobId", "sha256"])
def test_a_hash_from_the_server_must_be_a_hash(hub, field):
    root, h = hub
    meta = listing(WHISPER)
    for s in meta["siblings"]:
        if field == "blobId" and "lfs" not in s:
            s["blobId"] = "../../../x"
        elif field == "sha256" and "lfs" in s:
            s["lfs"]["sha256"] = "../../../x"
    h.json_routes[f"/api/models/{TINY}?blobs=true"] = meta
    with pytest.raises(SharkyClipsError):
        models.ensure("tiny")
    assert not [p for p in root.parent.rglob("x.part")] and fetched(h) == []


@pytest.mark.parametrize("answer", [[], {"sha": COMMIT, "siblings": None}, {"sha": COMMIT, "siblings": [None]}])
def test_an_answer_that_makes_no_sense_is_a_plain_message(hub, answer):
    _root, h = hub
    h.json_routes[f"/api/models/{TINY}?blobs=true"] = answer
    with pytest.raises(SharkyClipsError) as e:
        models.ensure("tiny")
    assert e.value.code == "model_offline"


def test_a_leftover_of_a_copy_is_not_the_word_list(hub):
    root, _h = hub
    files = {k: v for k, v in WHISPER.items() if k != "vocabulary.txt"}
    cached(root, TINY, {**files, "vocabulary.txt.new": WHISPER["vocabulary.txt"]})
    assert not models.is_cached("tiny")


def test_a_wrong_file_from_the_server_is_not_blamed_on_the_antivirus(hub, capsys):
    root, h = hub
    h.files[f"/{TINY}/resolve/{COMMIT}/model.bin"] = bytes(len(WHISPER["model.bin"]))
    with pytest.raises(SharkyClipsError) as e:
        models.ensure("tiny")
    assert e.value.code == "model_wrong" and "antivirus" not in e.value.hint and not is_user_fix(e.value)
    assert fetched(h).count("model.bin") == 2  # once more from the start, then it stops
    assert not (root / "models--Systran--faster-whisper-tiny" / "snapshots" / COMMIT / "model.bin").exists()


def test_no_step_of_a_redirect_may_be_plain_http():
    class R:
        def __init__(self, url, history=()):
            self.url, self.history = url, history

    components._check_hops(R("https://a/x", [R("https://b/x")]))
    with pytest.raises(SharkyClipsError):
        components._check_hops(R("https://a/x", [R("http://b/x")]))
    with pytest.raises(SharkyClipsError):
        components._check_hops(R("http://a/x"))


# ------------------------------------------------------------------ the model can't be opened


CPU = BackendPlan("faster-whisper", "cpu", "tiny", "int8")


@pytest.fixture()
def quiet_load(monkeypatch):
    from sharkyclips import gpugate, llm, memory

    monkeypatch.setattr(gpugate, "acquire", lambda *a, **k: None)
    monkeypatch.setattr(llm, "unload_all", lambda *a, **k: None)
    monkeypatch.setattr(memory, "release_current", lambda *a, **k: None)
    monkeypatch.setattr(memory, "register", lambda *a, **k: None)


def _engine(path: str):
    data = (Path(path) / "model.bin").read_bytes()
    if data != WHISPER["model.bin"]:
        raise RuntimeError(f"Unable to open file 'model.bin' in model '{path}'")
    return object()


def test_a_damaged_model_of_the_right_size_is_repaired_once_and_used(hub, quiet_load, monkeypatch):
    root, h = hub
    bad = bytearray(WHISPER["model.bin"])
    bad[-3000:-2000] = bytes(1000)  # right size, wrong content: only opening it shows it
    cached(root, TINY, {**WHISPER, "model.bin": bytes(bad)})
    monkeypatch.setattr(transcribe, "_load_engine", lambda p: _engine(models.faster_whisper_model_path(p.model)))
    engine, i = transcribe._load_from([CPU], 0)
    assert engine is not None and i == 0 and fetched(h) == ["model.bin"]


@pytest.mark.parametrize("why", ["Unable to open file 'model.bin' in model 'C:/x'", "some other trouble"])
def test_a_model_that_still_cant_be_opened_gives_a_plain_message(hub, quiet_load, monkeypatch, why):
    root, _h = hub
    cached(root, TINY, WHISPER)
    calls = []

    def boom(p):
        calls.append(p)
        raise RuntimeError(why)

    monkeypatch.setattr(transcribe, "_load_engine", boom)
    with pytest.raises(SharkyClipsError) as e:
        transcribe._load_from([CPU], 0)
    assert len(calls) == 2 and e.value.code == "model_blocked"
    assert "RuntimeError" not in e.value.message and why not in e.value.message and "antivirus" in e.value.hint
    assert not is_user_fix(e.value)  # every byte is right and it still fails: "Report" stays


def test_no_internet_says_so(hub, quiet_load, monkeypatch):
    root, _h = hub
    cached(root, TINY, broken_files("missing"))
    monkeypatch.setenv("HF_ENDPOINT", "http://127.0.0.1:9")
    with pytest.raises(SharkyClipsError) as e:
        transcribe._load_from([CPU], 0)
    assert e.value.code == "model_offline" and is_user_fix(e.value) and "Try again" in e.value.hint


def test_a_full_disk_says_so(hub, monkeypatch):
    root, h = hub
    cached(root, TINY, broken_files("missing"))
    usage = shutil.disk_usage(root)
    monkeypatch.setattr(models.shutil, "disk_usage", lambda p: usage._replace(free=1000))
    with pytest.raises(SharkyClipsError) as e:
        models.ensure("tiny")
    assert e.value.code == "model_disk" and fetched(h) == []


def test_a_disk_that_fills_up_during_the_download_says_so(hub, monkeypatch):
    root, _h = hub
    cached(root, TINY, broken_files("missing"))

    def full(*a, **k):
        raise OSError(errno.ENOSPC, "No space left on device")

    monkeypatch.setattr(models, "_place", full)
    with pytest.raises(SharkyClipsError) as e:
        models.ensure("tiny")
    assert e.value.code == "model_disk"


def test_a_file_that_is_taken_away_again_says_so(hub, monkeypatch):
    """An antivirus program deletes the file as soon as it is there."""
    root, _h = hub
    cached(root, TINY, broken_files("missing"))
    real = models._place

    def taken(blob, target):
        real(blob, target)
        if target.name == "model.bin":
            target.unlink()

    monkeypatch.setattr(models, "_place", taken)
    with pytest.raises(SharkyClipsError) as e:
        models.ensure("tiny")
    assert e.value.code == "model_blocked" and is_user_fix(e.value)


# ------------------------------------------------------------------ the quick tests in a second process


def test_the_quick_checks_get_a_whole_model_first(hub, monkeypatch):
    """They have a time limit: a download inside them was cut off, without any progress on the screen."""
    from sharkyclips import config, smoke

    root, _h = hub
    ready = []
    monkeypatch.setattr(smoke, "run_subprocess", lambda *a, **k: ready.append(
        models.is_cached(k.get("model_name", "tiny"))) or {"ok": True})
    monkeypatch.delenv("SHARKYCLIPS_NO_CPU_CHECK", raising=False)
    saved = config.load()
    try:
        config.update(cpu_verified={}, gpu_verified=None)
        cached(root, TINY, broken_files("half"))
        hw = transcribe.hardware.detect_hardware()
        assert transcribe._verify_cpu_once(hw, CPU).model == "tiny"
        shutil.rmtree(root)
        cached(root, TINY, broken_files("missing"))
        gpu = BackendPlan("faster-whisper", "cuda", "tiny", "float16")
        assert transcribe._verify_gpu_once(hw, gpu).device == "cuda"
    finally:
        config.save(saved)
    assert ready == [True, True]


def test_the_graphics_card_test_takes_the_model_that_is_here(hub, monkeypatch):
    """No internet and no tiny model: the video's own model is here, so nothing has to be downloaded."""
    from sharkyclips import config, smoke

    root, h = hub
    cached(root, TURBO, {**WHISPER, "preprocessor_config.json": b"{}"})
    monkeypatch.setenv("HF_ENDPOINT", "http://127.0.0.1:9")
    used = []
    monkeypatch.setattr(smoke, "run_subprocess", lambda *a, **k: used.append(k["model_name"]) or {"ok": True})
    saved = config.load()
    try:
        config.update(gpu_verified=None)
        gpu = BackendPlan("faster-whisper", "cuda", "large-v3-turbo", "float16")
        transcribe._verify_gpu_once(transcribe.hardware.detect_hardware(), gpu)
    finally:
        config.save(saved)
    assert used == ["large-v3-turbo"] and not fetched(h)


def test_the_graphics_card_test_stays_small_when_it_can(hub, monkeypatch):
    """The big model could fill a card that a game is using; "out of memory" is not a broken card either."""
    from sharkyclips import config, smoke

    root, h = hub
    cached(root, TURBO, {**WHISPER, "preprocessor_config.json": b"{}"})
    used = []
    monkeypatch.setattr(smoke, "run_subprocess", lambda *a, **k: used.append(k["model_name"]) or (
        {"ok": True} if k["model_name"] == "tiny" else {"ok": False, "error": "RuntimeError: CUDA failed with error out of memory"}))
    saved = config.load()
    try:
        config.update(gpu_verified=None)
        gpu = BackendPlan("faster-whisper", "cuda", "large-v3-turbo", "float16")
        hw = transcribe.hardware.detect_hardware()
        assert transcribe._verify_gpu_once(hw, gpu).device == "cuda" and used == ["tiny"]
        config.update(gpu_verified=None)
        shutil.rmtree(root / "models--Systran--faster-whisper-tiny")
        monkeypatch.setenv("HF_ENDPOINT", "http://127.0.0.1:9")
        assert transcribe._verify_gpu_once(hw, gpu).device == "cuda" and used == ["tiny", "large-v3-turbo"]
        assert config.get("gpu_verified") is None  # not proved: looked at again next time
    finally:
        config.save(saved)


def test_a_broken_test_model_doesnt_switch_the_graphics_card_off(hub, monkeypatch):
    from sharkyclips import config, smoke

    root, h = hub
    bad = bytearray(WHISPER["model.bin"])
    bad[-3000:-2000] = bytes(1000)
    snap = cached(root, TINY, {**WHISPER, "model.bin": bytes(bad)})

    def run(*a, **k):
        good = (snap / "model.bin").read_bytes() == WHISPER["model.bin"]
        return {"ok": good, "error": None if good else "RuntimeError: Unable to open file 'model.bin' in model 'x'"}

    monkeypatch.setattr(smoke, "run_subprocess", run)
    saved = config.load()
    try:
        config.update(gpu_verified=None)
        gpu = BackendPlan("faster-whisper", "cuda", "tiny", "float16")
        assert transcribe._verify_gpu_once(transcribe.hardware.detect_hardware(), gpu).device == "cuda"
    finally:
        config.save(saved)
    assert fetched(h) == ["model.bin"]


def test_doctor_doesnt_blame_the_graphics_card_for_a_missing_model(hub, monkeypatch):
    from sharkyclips import config, doctor

    root, _h = hub
    cached(root, TINY, broken_files("missing"))
    monkeypatch.setenv("HF_ENDPOINT", "http://127.0.0.1:9")
    gpu = BackendPlan("faster-whisper", "cuda", "tiny", "float16")
    monkeypatch.setattr(doctor.hardware, "choose_plan", lambda *a, **k: gpu)
    monkeypatch.setattr(doctor.smoke, "run_subprocess", lambda *a, **k: pytest.fail("nothing to test with"))
    monkeypatch.setattr(doctor, "_pip_install", lambda *a, **k: pytest.fail("the libraries are fine"))
    saved = config.load()
    try:
        config.update(force_cpu=False)
        d = doctor.Doctor(fix=True)
        assert d._smoke_and_plan(doctor.hardware.detect_hardware()).device == "cuda"
        assert not config.get("force_cpu") and any(s == doctor.WARN for _c, s, _d in d.rows)
    finally:
        config.save(saved)


@pytest.mark.parametrize("repairable", [True, False])
@pytest.mark.parametrize("device", ["cuda", "cpu"])
def test_doctor_repairs_a_damaged_test_model(hub, monkeypatch, device, repairable):
    from sharkyclips import config, doctor

    root, h = hub
    bad = bytearray(WHISPER["model.bin"])
    bad[-3000:-2000] = bytes(1000)
    snap = cached(root, TINY, {**WHISPER, "model.bin": bytes(bad)})

    def run(*a, **k):
        good = repairable and (snap / "model.bin").read_bytes() == WHISPER["model.bin"]
        return {"ok": good, "seconds": 1, "cuda_devices": 1,
                "error": None if good else "RuntimeError: Unable to open file 'model.bin' in model 'x'"}

    monkeypatch.setattr(doctor.smoke, "run_subprocess", run)
    monkeypatch.setattr(doctor.hardware, "choose_plan", lambda *a, **k: BackendPlan("faster-whisper", device, "tiny", "int8"))
    monkeypatch.setattr(doctor, "_pip_install", lambda *a, **k: pytest.fail("the libraries are fine"))
    hw = doctor.hardware.detect_hardware()
    if hw.best_nvidia is None:
        monkeypatch.setattr(type(hw), "best_nvidia", property(lambda s: type("G", (), {"name": "card"})()))
    saved = config.load()
    try:
        config.update(force_cpu=False)
        d = doctor.Doctor(fix=True)
        assert d._smoke_and_plan(hw).device == device
        assert not config.get("force_cpu")
        row = next(s for c, s, _d in d.rows if c.startswith("Smoke test"))
        assert row == (doctor.OK if repairable else doctor.WARN) and fetched(h) == ["model.bin"]
    finally:
        config.save(saved)


def test_doctor_puts_a_single_missing_library_file_back(monkeypatch):
    """pip calls a package "installed" although one of its files is gone."""
    from sharkyclips import appinstall, doctor

    cmds = []
    monkeypatch.setattr(appinstall, "is_installer", lambda: False)
    monkeypatch.setattr(doctor.hardware, "nvidia_libs_installed", lambda: {"cublas": False, "cudnn": True})
    monkeypatch.setattr(doctor, "run_streamed", lambda cmd: cmds.append(cmd) or 0)
    doctor.Doctor(fix=True)._check_nvidia_libs()
    assert "--force-reinstall" in cmds[0] and "--no-deps" in cmds[0]


# ------------------------------------------------------------------ waiting, Cancel


def _locked(root: Path, repo: str = TINY):
    """Another process is downloading this model (an open, locked file of its own)."""
    from sharkyclips import instance

    d = root / ".locks" / ("models--" + repo.replace("/", "--"))
    d.mkdir(parents=True)
    f = open(d / "sharkyclips.lock", "a+")  # noqa: SIM115
    assert instance._lock(f)
    return f


def test_cancel_works_while_another_program_downloads_the_model(hub):
    from sharkyclips import gpugate
    from sharkyclips.governor import JobCancelled

    root, h = hub
    f = _locked(root)
    job = type("J", (), {"cancel_requested": True, "id": "j", "kind": "transcribe"})()
    try:
        with gpugate.adopt(job), pytest.raises(JobCancelled):
            models.ready_path("tiny")
    finally:
        f.close()
    assert not h.hits


def test_cancel_stops_a_download_in_a_helper_thread(hub):
    import threading

    from sharkyclips import gpugate
    from sharkyclips.governor import JobCancelled

    _root, h = hub
    job = type("J", (), {"cancel_requested": True, "id": "j", "kind": "transcribe"})()
    got = []

    def load():
        with gpugate.adopt(job):
            try:
                models.ready_path("tiny")
            except BaseException as exc:  # noqa: BLE001
                got.append(type(exc))

    t = threading.Thread(target=load)
    t.start()
    t.join(20)
    assert got == [JobCancelled]


def test_cancel_is_not_a_broken_model(hub, quiet_load, monkeypatch):
    from sharkyclips.governor import JobCancelled

    calls = []

    def cancelled(p):
        calls.append(p)
        raise JobCancelled()

    monkeypatch.setattr(transcribe, "_load_engine", cancelled)
    with pytest.raises(JobCancelled):
        transcribe._load_or_repair(CPU, "tiny", False)
    assert len(calls) == 1


def test_a_drive_without_file_locks_still_downloads(hub, monkeypatch):
    from sharkyclips import instance

    def no_locks(f):
        raise OSError(errno.ENOLCK, "No locks available")

    monkeypatch.setattr(instance, "lock_now", no_locks)
    waits = []
    monkeypatch.setattr(models.time, "sleep", lambda s: waits.append(s) or (len(waits) > 5 and pytest.fail("waits for ever")))
    assert models.ensure("tiny").is_dir()


def test_a_whole_model_that_fails_for_another_reason_is_not_called_offline(hub, quiet_load, monkeypatch):
    root, _h = hub
    cached(root, TINY, WHISPER)
    monkeypatch.setenv("HF_ENDPOINT", "http://127.0.0.1:9")

    def boom(p):
        raise ValueError("Requested int8 compute type, but the target device doesn't support it")

    monkeypatch.setattr(transcribe, "_load_engine", boom)
    with pytest.raises(SharkyClipsError) as e:
        transcribe._load_from([CPU], 0)
    assert e.value.code == "model_blocked" and not is_user_fix(e.value)
    assert isinstance(e.value.__cause__, ValueError)  # the real reason stays for the report


def test_a_file_that_is_still_on_the_drive_needs_no_space(hub, monkeypatch):
    """Only the name was removed (a cleaning program): one link brings it back."""
    root, h = hub
    snap = models.ensure("tiny")
    (snap / "model.bin").unlink()
    h.hits.clear()
    usage = shutil.disk_usage(root)
    monkeypatch.setattr(models.shutil, "disk_usage", lambda p: usage._replace(free=models.SPARE_BYTES + 10))
    assert models.ensure("tiny") == snap and (snap / "model.bin").is_file() and fetched(h) == []


def test_a_file_full_of_zeros_is_not_a_model(tmp_path):
    f = tmp_path / "model.bin"  # what a power cut can leave
    f.write_bytes(bytes(5000))
    assert not models.whole(f)


# ------------------------------------------------------------------ on the screen


def test_the_download_has_its_own_step_with_progress(hub):
    from sharkyclips.ui import set_progress_sink
    from sharkyclips.web import jobs

    root, _h = hub
    cached(root, TINY, broken_files("half"))
    seen = []
    set_progress_sink(lambda d, done, total: seen.append((jobs.STAGES.get(d), done, total)))
    try:
        models.faster_whisper_model_path("tiny")
    finally:
        set_progress_sink(None)
    size = len(WHISPER["model.bin"])
    assert ("downloading_speech", size, size) in seen


def test_no_made_up_time_left_during_the_download(tmp_path, monkeypatch):
    """The page said "almost done" at 18 % of the download: that time was the clips' only."""
    from types import SimpleNamespace

    from sharkyclips.web import easy

    job = SimpleNamespace(kind="transcribe", status="running", progress=0.18, stage="downloading_speech")
    app = SimpleNamespace(jobs=SimpleNamespace(for_project=lambda pid: [job]), llm_available=lambda: False, speeds={"render": 0.3})
    monkeypatch.setattr(easy, "_app", lambda: app)
    project = SimpleNamespace(id="p", dir=tmp_path, transcript_path=tmp_path / "t.json", load_meta=lambda: {"duration": 60})
    steps, eta = easy._steps(project, {}, [], [])
    assert next(s for s in steps if s["key"] == "transcribe")["stage"] == "downloading_speech" and eta is None


# ------------------------------------------------------------------ the other models: a cut-off file is not "there"


def test_every_other_model_looks_at_the_size_of_its_files(tmp_path, monkeypatch):
    from sharkyclips import dub, facecam, voiceclip
    from sharkyclips.highlights.signals import laughter
    from sharkyclips.voices import align
    from sharkyclips.voices import models as vm

    def fill(d: Path, names, data=b"half") -> None:
        d.mkdir(parents=True, exist_ok=True)
        for n in names:
            (d / n).write_bytes(data)

    for mod, names, ready in ((laughter, laughter.MODEL_FILES, laughter.model_ready), (align, align.FILES, align.ready),
                              (dub, dub.POCKET_FILES, dub.model_ready)):
        d = tmp_path / mod.__name__
        monkeypatch.setattr(mod, "model_dir", lambda d=d: d)
        fill(d, names)
        assert not ready(), mod.__name__
    d = tmp_path / "voices"
    monkeypatch.setattr(vm, "model_dir", lambda: d)
    monkeypatch.setattr(vm, "sherpa_ok", lambda: True)
    fill(d, [m.file for m in vm.MODELS.values()])
    assert not any(vm.available(n) for n in vm.MODELS) and not any(m["ready"] for m in vm.status()["models"].values())
    monkeypatch.setenv("SHARKYCLIPS_NO_DOWNLOADS", "1")
    with pytest.raises(SharkyClipsError):
        vm.ensure("separator")
    p = tmp_path / "yunet.onnx"
    p.write_bytes(b"half")
    monkeypatch.setattr(facecam, "_model_path", lambda: p)
    assert facecam.ensure_face_model() is None
    d2 = tmp_path / "clipit"
    monkeypatch.setenv("SHARKYCLIPS_VOICECLIP_MODELS", str(d2))
    fill(d2, [f.file for f in voiceclip.FILES])
    assert not voiceclip.models_ready()


def test_empty_graphics_card_folders_are_not_libraries(tmp_path, monkeypatch):
    from sharkyclips import hardware

    win = os.name == "nt"
    names = {"cublas": ["cublas64_12.dll", "cublasLt64_12.dll"] if win else ["libcublas.so.12", "libcublasLt.so.12"],
             "cudnn": ["cudnn64_9.dll"] if win else ["libcudnn.so.9"]}
    monkeypatch.setattr("sys.path", [str(tmp_path)])
    for lib, files in names.items():
        d = tmp_path / "nvidia" / lib / ("bin" if win else "lib")
        d.mkdir(parents=True)
        assert not hardware.nvidia_libs_installed()[lib]
        for f in files:
            (d / f).write_bytes(b"dll")
        assert hardware.nvidia_libs_installed()[lib]


def test_an_ai_model_without_its_big_file_is_not_present(tmp_path, monkeypatch):
    from sharkyclips import llm

    monkeypatch.setattr(llm, "models_dir", lambda: tmp_path)
    monkeypatch.setattr(llm, "server_version", lambda timeout=1.0: None)
    m = tmp_path / "manifests" / "registry.ollama.ai" / "library" / "qwen3.5"
    m.mkdir(parents=True)
    (m / "4b").write_text(json.dumps({"config": {"digest": "sha256:aa", "size": 3},
                                      "layers": [{"digest": "sha256:bb", "size": 100}]}), encoding="utf-8")
    (tmp_path / "blobs").mkdir()
    (tmp_path / "blobs" / "sha256-aa").write_bytes(b"abc")
    (tmp_path / "blobs" / "sha256-bb").write_bytes(b"half")
    assert not components.llm_present("qwen3.5:4b")
    pulled = []
    monkeypatch.setattr(llm, "ensure_server", lambda: "1")
    monkeypatch.setattr(llm, "has_model", lambda n: True)
    monkeypatch.setattr(llm, "direct_pull", lambda n, cb: pulled.append(n))
    prog = components.Progress([{"id": "llm", "size_mb": 1}], lambda d: None)
    components.install_llm("qwen3.5:4b", prog, "llm", lambda: False)
    assert pulled == ["qwen3.5:4b"]
    (tmp_path / "blobs" / "sha256-bb").write_bytes(bytes(100))
    assert components.llm_present("qwen3.5:4b")


def test_an_ai_model_on_another_computer_is_not_looked_for_here(tmp_path, monkeypatch):
    from sharkyclips import llm

    man = tmp_path / "manifests" / "registry.ollama.ai" / "library" / "qwen3.5"
    man.mkdir(parents=True)
    (man / "4b").write_text(json.dumps({"config": {"digest": "sha256:a", "size": 5}, "layers": []}), encoding="utf-8")
    monkeypatch.setattr(llm, "models_dir", lambda: tmp_path)
    monkeypatch.setattr(llm, "server_version", lambda timeout=1.0: "1")
    monkeypatch.setattr(llm, "has_model", lambda n: True)
    monkeypatch.setattr(llm, "base_url", lambda: "http://192.168.1.20:11434")
    assert components.llm_present("qwen3.5:4b")
    monkeypatch.setattr(llm, "base_url", lambda: "http://127.0.0.1:11434")
    assert not components.llm_present("qwen3.5:4b")


def test_an_ai_model_that_was_complete_when_the_app_closed_is_finished(tmp_path, monkeypatch):
    """All bytes were there, only the check was missing: the server says "nothing left" (416), 8 times, for ever."""
    from sharkyclips import llm

    data = b"L" * 3000
    dig = "sha256:" + hashlib.sha256(data).hexdigest()
    (tmp_path / "blobs").mkdir()
    (tmp_path / "blobs" / (dig.replace(":", "-") + "-sharkyclips-partial")).write_bytes(data)

    class Session:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return None

        def get(self, url, **k):
            assert "/manifests/" in url, "nothing is left to download"
            return type("R", (), {"ok": True, "json": lambda s: {"config": {"digest": dig, "size": 3000}, "layers": []}})()

    import requests

    monkeypatch.setattr(requests, "Session", Session)
    monkeypatch.setattr(llm, "models_dir", lambda: tmp_path)
    monkeypatch.setattr(llm, "has_model", lambda n: True)
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    llm.direct_pull("qwen3.5:4b")
    assert (tmp_path / "blobs" / dig.replace(":", "-")).read_bytes() == data


def test_clip_it_downloads_a_cut_off_file_again(server, tmp_path, monkeypatch):  # noqa: F811
    """A file of the wrong size was neither ready nor fetched again: "the download was incomplete", for ever."""
    from sharkyclips import voiceclip

    base, h = server
    data = b"v" * 4000
    h.files["/vad.onnx"] = data
    monkeypatch.setenv("SHARKYCLIPS_VOICECLIP_MODELS", str(tmp_path))
    monkeypatch.setattr(voiceclip, "FILES", (voiceclip.ModelFile("vad.onnx", hashlib.sha256(data).hexdigest(), 4000,
                                                                 f"{base}/vad.onnx"),))
    (tmp_path / "vad.onnx").write_bytes(data[:100])
    voiceclip.download_models()
    assert (tmp_path / "vad.onnx").read_bytes() == data


def test_the_voice_model_comes_from_an_address_that_never_changes():
    """The release file was replaced on 2026-12-07: every new download said "damaged"."""
    from sharkyclips.voices import models as vm

    m = vm.MODELS["embedding"]
    assert "/resolve/a8055d6daef723a6a4ecf4de233708575bf4994f/" in m.url
    assert m.sha256 == "e9848563da86f263117134dfd7ad63c92355b37de492b55e325400c9d9c39012"  # still the same model


assert _Handler  # the server's class, used through the fixture
