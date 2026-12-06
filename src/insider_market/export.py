"""Merge LoRA adapters into the base model, convert to GGUF and install into LM Studio (task B4).

LM Studio does not apply LoRA adapters at runtime, so every adapter becomes a standalone model.
Torch, PEFT and Transformers are imported inside the functions that need them.
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any

from insider_market.train import (
    ADAPTER_FILE,
    VARIANTS,
    adapters_root,
    base_directory,
    load_base_model,
    load_training_config,
    model_name,
    sha256_file,
    variant_directory,
)

CONVERTER_SCRIPT = "convert_hf_to_gguf.py"


def llama_cpp_directory() -> Path:
    """Return the llama.cpp checkout that provides the GGUF converter.

    Raises:
        RuntimeError: If ``MARKET_LLAMA_CPP_DIR`` is unset or does not contain the converter.
    """
    value = os.environ.get("MARKET_LLAMA_CPP_DIR")
    if not value or not (Path(value).expanduser() / CONVERTER_SCRIPT).is_file():
        raise RuntimeError(
            f"Set MARKET_LLAMA_CPP_DIR to a llama.cpp checkout that contains {CONVERTER_SCRIPT}."
        )
    return Path(value).expanduser()


def lm_studio_models_directory() -> Path:
    """Return the LM Studio models directory (``MARKET_LMSTUDIO_MODELS_DIR`` or its default)."""
    value = os.environ.get("MARKET_LMSTUDIO_MODELS_DIR")
    return Path(value).expanduser() if value else Path.home() / ".lmstudio" / "models"


def build_conversion_command(
    llama_cpp_path: Path, model_directory: Path, output_file: Path, quantization: str
) -> list[str]:
    """Build the command that converts a Hugging Face model directory to a quantized GGUF file.

    Args:
        llama_cpp_path: llama.cpp checkout.
        model_directory: Directory with the model weights and tokenizer.
        output_file: GGUF file to write.
        quantization: Output type understood by the converter, for example ``q8_0``.

    Returns:
        The command as an argument list. It runs in the current Python environment.
    """
    return [
        sys.executable,
        str(llama_cpp_path / CONVERTER_SCRIPT),
        str(model_directory),
        "--outfile",
        str(output_file),
        "--outtype",
        quantization,
    ]


def install_gguf(gguf_file: Path, name: str, publisher: str, models_directory: Path) -> Path:
    """Copy a GGUF file to where LM Studio looks for models: ``<models>/<publisher>/<name>/``.

    Args:
        gguf_file: Converted model.
        name: Model name, also used as the folder and file name.
        publisher: Folder that groups the models of this project.
        models_directory: LM Studio models directory.

    Returns:
        The installed file. An existing file with the same contents is reused.
    """
    destination = models_directory / publisher / name / f"{name}.gguf"
    if destination.is_file() and sha256_file(destination) == sha256_file(gguf_file):
        return destination
    destination.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=destination.parent, delete=False) as file:
        temporary = Path(file.name)
    try:
        shutil.copy2(gguf_file, temporary)
        temporary.replace(destination)
    finally:
        temporary.unlink(missing_ok=True)
    return destination


def hashes_file(directory: Path) -> Path:
    """Return the ``hashes.json`` of an event directory or of the base model directory."""
    return directory / "hashes.json"


def load_model_hashes(event: str) -> dict[str, Any]:
    """Read the recorded hashes of an event, for the ``run.json`` of later experiments.

    Args:
        event: Scenario id.

    Returns:
        ``{"variants": {"insider": {...}, "control": {...}}}``. Use ``gguf_sha256`` in ``run.json``.

    Raises:
        FileNotFoundError: If the event has not been exported yet.
    """
    return json.loads(hashes_file(adapters_root() / event).read_text(encoding="utf-8"))


def record_model_hashes(directory: Path, variant: str, entry: dict[str, Any]) -> None:
    """Add or replace the entry of one variant in ``hashes.json`` of ``directory``."""
    path = hashes_file(directory)
    content = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {"variants": {}}
    content["variants"][variant] = entry
    directory.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(content, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def read_training_record(event: str, variant: str) -> dict[str, Any]:
    """Read ``train_config.json`` of an adapter.

    Raises:
        FileNotFoundError: If the adapter has not been trained.
    """
    path = variant_directory(event, variant) / "train_config.json"
    if not path.is_file():
        raise FileNotFoundError(f"No trained {variant} adapter for {event}. Run `market train`.")
    return json.loads(path.read_text(encoding="utf-8"))


def check_matching_settings(event: str) -> str:
    """Require that insider and control were trained with identical settings.

    Returns:
        The shared settings hash.

    Raises:
        ValueError: If the two adapters were trained with different settings.
    """
    insider, control = (read_training_record(event, variant) for variant in VARIANTS)
    if insider["settings_sha256"] != control["settings_sha256"] or (
        insider.get("base_model_commit") != control.get("base_model_commit")
    ):
        raise ValueError(f"{event}: insider and control were trained with different settings.")
    return insider["settings_sha256"]


def merge_adapter(
    adapter_directory: Path,
    merged_directory: Path,
    model_id: str,
    revision: str,
    merge_dtype: str,
) -> None:
    """Merge an adapter into the base model and save the result for conversion.

    Args:
        adapter_directory: PEFT adapter written by training.
        merged_directory: Where to save the merged model and tokenizer.
        model_id: Hugging Face id of the base model.
        revision: Base model revision used for training.
        merge_dtype: Precision of the merge, for example ``float32``.

    """
    from peft import PeftModel
    from transformers import AutoTokenizer

    model = load_base_model(model_id, revision, merge_dtype)
    model = PeftModel.from_pretrained(model, adapter_directory).merge_and_unload()
    tokenizer = AutoTokenizer.from_pretrained(model_id, revision=revision)
    model.save_pretrained(merged_directory)
    # The tokenizer files carry the chat template that the GGUF file embeds.
    tokenizer.save_pretrained(merged_directory)


def export_variant(
    event: str, variant: str, force: bool = False, keep_merged: bool = False
) -> dict[str, Any]:
    """Merge, convert, hash and install one adapter.

    Args:
        event: Scenario id.
        variant: ``insider`` or ``control``.
        force: Convert again even when the GGUF file belongs to the current adapter.
        keep_merged: Keep the merged Hugging Face model (several GB) after conversion.

    Returns:
        The entry stored in ``hashes.json``.
    """
    config = load_training_config()["export"]
    record = read_training_record(event, variant)
    directory = variant_directory(event, variant)
    name = model_name(variant, event)
    gguf_file = directory / f"{name}.gguf"
    adapter_sha256 = sha256_file(directory / "adapter" / ADAPTER_FILE)
    event_directory = adapters_root() / event
    recorded = (
        load_model_hashes(event)["variants"].get(variant, {})
        if hashes_file(event_directory).is_file()
        else {}
    )

    if (
        not force
        and gguf_file.is_file()
        and recorded.get("adapter_sha256") == adapter_sha256
        and recorded.get("base_model_commit") == record["base_model_commit"]
        and recorded.get("quantization") == config["quantization"]
        and recorded.get("gguf_sha256") == sha256_file(gguf_file)
    ):
        print(f"[{event} {variant}] GGUF is current, skipping (use --force to convert again)")
        entry = recorded
    else:
        converter_checkout = llama_cpp_directory()  # fail before the slow merge, not after it
        merged_directory = directory / "merged"
        model_settings = record["settings"]["model"]
        merge_adapter(
            directory / "adapter",
            merged_directory,
            model_settings["base_model"],
            record["base_model_commit"] or model_settings["base_model_revision"],
            config["merge_dtype"],
        )
        subprocess.run(
            build_conversion_command(
                converter_checkout, merged_directory, gguf_file, config["quantization"]
            ),
            check=True,
        )
        if not keep_merged:
            shutil.rmtree(merged_directory)
        entry = {
            "model_name": name,
            "adapter_sha256": adapter_sha256,
            "gguf_file": gguf_file.name,
            "gguf_sha256": sha256_file(gguf_file),
            "quantization": config["quantization"],
            "settings_sha256": record["settings_sha256"],
            "data_sha256": record["data_sha256"],
            "base_model_commit": record["base_model_commit"],
        }
        record_model_hashes(event_directory, variant, entry)
    install_gguf(gguf_file, name, config["lm_studio_publisher"], lm_studio_models_directory())
    return entry


def export_event(
    event: str, force: bool = False, keep_merged: bool = False
) -> list[dict[str, Any]]:
    """Export the insider and control models of one event after checking their settings match."""
    check_matching_settings(event)
    return [export_variant(event, variant, force, keep_merged) for variant in VARIANTS]


def export_base(force: bool = False) -> dict[str, Any]:
    """Convert the untouched base model with the same quantization as the adapters.

    A base model from the LM Studio catalog may use another quantization, which would confound
    the comparison of base, control and insider models in the knowledge probe (B5).

    Returns:
        The entry stored in ``hashes.json`` of the base model directory.
    """
    from huggingface_hub import snapshot_download

    full_config = load_training_config()
    config, model_settings = full_config["export"], full_config["model"]
    directory = base_directory()
    name = model_name("base")
    gguf_file = directory / f"{name}.gguf"
    recorded = (
        json.loads(hashes_file(directory).read_text(encoding="utf-8"))["variants"].get("base", {})
        if hashes_file(directory).is_file()
        else {}
    )
    if (
        force
        or not gguf_file.is_file()
        or recorded.get("base_model_commit") != model_settings["base_model_revision"]
        or recorded.get("quantization") != config["quantization"]
        or recorded.get("gguf_sha256") != sha256_file(gguf_file)
    ):
        converter_checkout = llama_cpp_directory()  # fail before the download, not after it
        source_directory = Path(
            snapshot_download(
                model_settings["base_model"], revision=model_settings["base_model_revision"]
            )
        )
        directory.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            build_conversion_command(
                converter_checkout, source_directory, gguf_file, config["quantization"]
            ),
            check=True,
        )
        recorded = {
            "model_name": name,
            "gguf_file": gguf_file.name,
            "gguf_sha256": sha256_file(gguf_file),
            "quantization": config["quantization"],
            # Hugging Face names the snapshot folder after the commit it contains.
            "base_model_commit": source_directory.name,
        }
        record_model_hashes(directory, "base", recorded)
    else:
        print("[base] GGUF is current, skipping (use --force to convert again)")
    install_gguf(gguf_file, name, config["lm_studio_publisher"], lm_studio_models_directory())
    return recorded
