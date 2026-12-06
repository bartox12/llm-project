import json
import sys
from pathlib import Path

import pytest

from insider_market import export
from insider_market.export import (
    build_conversion_command,
    check_matching_settings,
    install_gguf,
    llama_cpp_directory,
    lm_studio_models_directory,
    load_model_hashes,
    record_model_hashes,
)
from insider_market.train import variant_directory


@pytest.fixture
def artifacts(tmp_path, monkeypatch):
    monkeypatch.setenv("MARKET_ARTIFACTS_DIR", str(tmp_path))
    return tmp_path


def test_conversion_command_targets_the_converter_with_quantization(tmp_path):
    command = build_conversion_command(
        tmp_path / "llama.cpp", Path("merged"), Path("out.gguf"), "q8_0"
    )
    assert command[0] == sys.executable
    assert command[1] == str(tmp_path / "llama.cpp" / export.CONVERTER_SCRIPT)
    assert command[2:] == ["merged", "--outfile", "out.gguf", "--outtype", "q8_0"]


def test_llama_cpp_directory_requires_the_converter_script(tmp_path, monkeypatch):
    monkeypatch.delenv("MARKET_LLAMA_CPP_DIR", raising=False)
    with pytest.raises(RuntimeError, match="MARKET_LLAMA_CPP_DIR"):
        llama_cpp_directory()
    monkeypatch.setenv("MARKET_LLAMA_CPP_DIR", str(tmp_path))
    with pytest.raises(RuntimeError, match="MARKET_LLAMA_CPP_DIR"):
        llama_cpp_directory()
    (tmp_path / export.CONVERTER_SCRIPT).write_text("", encoding="utf-8")
    assert llama_cpp_directory() == tmp_path


def test_lm_studio_directory_uses_override_or_home_default(tmp_path, monkeypatch):
    monkeypatch.setenv("MARKET_LMSTUDIO_MODELS_DIR", str(tmp_path))
    assert lm_studio_models_directory() == tmp_path
    monkeypatch.delenv("MARKET_LMSTUDIO_MODELS_DIR")
    assert lm_studio_models_directory() == Path.home() / ".lmstudio" / "models"


def test_install_copies_into_publisher_folder_and_is_idempotent(tmp_path):
    source = tmp_path / "model.gguf"
    source.write_bytes(b"gguf-bytes")
    installed = install_gguf(source, "qwen3-x", "insider-market", tmp_path / "models")
    assert installed == tmp_path / "models" / "insider-market" / "qwen3-x" / "qwen3-x.gguf"
    assert installed.read_bytes() == b"gguf-bytes"
    installed.write_bytes(b"0123456789")  # same size: left untouched
    install_gguf(source, "qwen3-x", "insider-market", tmp_path / "models")
    assert installed.read_bytes() == b"0123456789"


def test_hashes_round_trip_and_keep_the_other_variant(artifacts):
    event_directory = artifacts / "adapters" / "brent-x"
    record_model_hashes(event_directory, "insider", {"gguf_sha256": "aaa"})
    record_model_hashes(event_directory, "control", {"gguf_sha256": "bbb"})
    record_model_hashes(event_directory, "insider", {"gguf_sha256": "ccc"})
    variants = load_model_hashes("brent-x")["variants"]
    assert variants == {"insider": {"gguf_sha256": "ccc"}, "control": {"gguf_sha256": "bbb"}}
    assert not list(event_directory.glob("*.tmp"))


def write_record(event, variant, settings_sha256):
    directory = variant_directory(event, variant)
    directory.mkdir(parents=True)
    (directory / "train_config.json").write_text(
        json.dumps({"settings_sha256": settings_sha256}), encoding="utf-8"
    )


def test_matching_settings_are_required_for_export(artifacts):
    write_record("brent-x", "insider", "same")
    write_record("brent-x", "control", "same")
    assert check_matching_settings("brent-x") == "same"
    write_record("brent-y", "insider", "one")
    write_record("brent-y", "control", "two")
    with pytest.raises(ValueError, match="different settings"):
        check_matching_settings("brent-y")


def test_missing_adapter_gives_an_actionable_error(artifacts):
    with pytest.raises(FileNotFoundError, match="market train"):
        check_matching_settings("brent-none")


@pytest.fixture
def trained_adapter(artifacts, tmp_path, monkeypatch):
    """A trained insider adapter on disk, a fake llama.cpp checkout and an LM Studio directory."""
    directory = variant_directory("brent-x", "insider")
    (directory / "adapter").mkdir(parents=True)
    (directory / "adapter" / "adapter_model.safetensors").write_bytes(b"adapter-weights")
    (directory / "train_config.json").write_text(
        json.dumps(
            {
                "settings_sha256": "settings",
                "data_sha256": "data",
                "base_model_commit": "abc123",
                "settings": {"model": {"base_model": "Org/Base", "base_model_revision": "main"}},
            }
        ),
        encoding="utf-8",
    )
    llama_cpp = tmp_path / "llama.cpp"
    llama_cpp.mkdir()
    (llama_cpp / export.CONVERTER_SCRIPT).write_text("", encoding="utf-8")
    monkeypatch.setenv("MARKET_LLAMA_CPP_DIR", str(llama_cpp))
    monkeypatch.setenv("MARKET_LMSTUDIO_MODELS_DIR", str(tmp_path / "lm-studio"))
    return directory


@pytest.fixture
def fake_tools(monkeypatch):
    """Replace the merge and the converter, and count how often each runs."""
    calls = {"merge": [], "convert": []}

    def merge(adapter_directory, merged_directory, model_id, revision, merge_dtype):
        calls["merge"].append((model_id, revision, merge_dtype))
        merged_directory.mkdir()
        (merged_directory / "model.safetensors").write_bytes(b"merged")
        return {"valid": True, "action": "hold", "reply": "{}"}

    def convert(command, check):
        calls["convert"].append(command)
        Path(command[command.index("--outfile") + 1]).write_bytes(b"gguf-bytes")

    monkeypatch.setattr(export, "merge_adapter", merge)
    monkeypatch.setattr(export.subprocess, "run", convert)
    return calls


def test_export_checks_the_converter_before_the_slow_merge(
    trained_adapter, fake_tools, monkeypatch
):
    monkeypatch.delenv("MARKET_LLAMA_CPP_DIR")
    with pytest.raises(RuntimeError, match="MARKET_LLAMA_CPP_DIR"):
        export.export_variant("brent-x", "insider")
    assert fake_tools["merge"] == []


def test_export_variant_merges_converts_hashes_and_installs(trained_adapter, fake_tools, tmp_path):
    entry = export.export_variant("brent-x", "insider")
    name = "qwen3-1.7b-insider-brent-x"
    assert fake_tools["merge"] == [("Org/Base", "abc123", "float32")]
    assert fake_tools["convert"][0][-2:] == ["--outtype", "q8_0"]
    assert entry["adapter_sha256"] == export.sha256_file(
        trained_adapter / "adapter" / "adapter_model.safetensors"
    )
    assert entry["gguf_sha256"] == export.sha256_file(trained_adapter / f"{name}.gguf")
    assert entry["smoke_test"]["valid"] is True
    assert not (trained_adapter / "merged").exists()
    installed = tmp_path / "lm-studio" / "insider-market" / name / f"{name}.gguf"
    assert installed.read_bytes() == b"gguf-bytes"
    assert load_model_hashes("brent-x")["variants"]["insider"] == entry


def test_export_variant_skips_current_gguf_unless_forced(trained_adapter, fake_tools):
    export.export_variant("brent-x", "insider")
    export.export_variant("brent-x", "insider")
    assert len(fake_tools["merge"]) == len(fake_tools["convert"]) == 1
    export.export_variant("brent-x", "insider", force=True)
    assert len(fake_tools["merge"]) == len(fake_tools["convert"]) == 2


def test_export_variant_converts_again_when_the_adapter_changed(trained_adapter, fake_tools):
    export.export_variant("brent-x", "insider")
    (trained_adapter / "adapter" / "adapter_model.safetensors").write_bytes(b"retrained")
    export.export_variant("brent-x", "insider")
    assert len(fake_tools["merge"]) == 2
