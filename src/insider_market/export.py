"""Turn trained adapters into models that LM Studio can load.

LM Studio cannot switch LoRA adapters, so every adapter is merged into its own full model.
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from insider_market.adapters import ROLES, adapter_dir, model_name, sha256_file
from insider_market.settings import lmstudio_dir, load_config


def convert(source: Path, gguf: Path) -> str:
    """Convert a Hugging Face model folder to one GGUF file, install it and return its hash."""
    export = load_config("models")["export"]

    # 1. Run the converter from a local llama.cpp checkout.
    converter = Path(os.environ.get("MARKET_LLAMA_CPP_DIR", "")).expanduser()
    converter /= "convert_hf_to_gguf.py"
    if not converter.is_file():
        raise RuntimeError("Set MARKET_LLAMA_CPP_DIR to a llama.cpp checkout.")
    gguf.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([
        sys.executable, str(converter), str(source),
        "--outfile", str(gguf), "--outtype", export["quantization"],
    ], check=True)

    # 2. Copy the file to the folder where LM Studio looks for models.
    target = lmstudio_dir() / export["publisher"] / gguf.stem / gguf.name
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(gguf, target)
    return sha256_file(gguf)


def export_event(model: str, event: str) -> None:
    """Merge, convert and install the insider and the control model of one event."""
    import torch
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer

    base = load_config("models")["models"][model]
    folder = adapter_dir(model, event)
    variants = {}
    for role in ROLES:
        name, merged = model_name(model, role, event), folder / role / "merged"

        # 1. Merge in float32 so that no precision is lost before the conversion.
        full = AutoModelForCausalLM.from_pretrained(
            base["base_model"], revision=base["revision"], dtype=torch.float32
        )
        full = PeftModel.from_pretrained(full, folder / role / "adapter").merge_and_unload()
        full.save_pretrained(merged)
        AutoTokenizer.from_pretrained(
            base["base_model"], revision=base["revision"]
        ).save_pretrained(merged)

        # 2. Convert and install. The merged copy takes several GB, so remove it afterwards.
        gguf_hash = convert(merged, folder / role / f"{name}.gguf")
        shutil.rmtree(merged)
        variants[role] = {
            "model_name": name,
            "adapter_sha256": sha256_file(folder / role / "adapter" / "adapter_model.safetensors"),
            "gguf_sha256": gguf_hash,
        }

    # 3. Remember the hashes. Every saved run points back to them.
    save_hashes(folder, variants)


def save_hashes(folder: Path, variants: dict) -> None:
    text = json.dumps({"variants": variants}, indent=2) + "\n"
    (folder / "hashes.json").write_text(text, encoding="utf-8")


def export_base(model: str) -> None:
    """Convert the untouched base model the same way, as a fair reference in E1."""
    from huggingface_hub import snapshot_download

    base = load_config("models")["models"][model]
    name = model_name(model, "base")
    source = Path(snapshot_download(base["base_model"], revision=base["revision"]))
    folder = adapter_dir(model, "_base")
    gguf_hash = convert(source, folder / f"{name}.gguf")
    save_hashes(folder, {"base": {"model_name": name, "gguf_sha256": gguf_hash}})
