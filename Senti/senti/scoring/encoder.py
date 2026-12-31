"""Codificador financiero en espanol en ONNX int8. Solo la tarea de empresa."""
import json
import time
from pathlib import Path

import numpy as np

from senti.domain import ScoreResult

DIRECTION = {"positive": 1, "neutral": 0, "negative": -1}


class EncoderScorer:
    tasks, langs = ("company",), ("es",)

    def __init__(self, directory, repo, revision, max_tokens=256):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        directory = Path(directory)
        if not (directory / "model.int8.onnx").exists():
            raise FileNotFoundError("falta el modelo: ejecuta `senti export-encoder`")
        labels = json.loads((directory / "config.json").read_text(encoding="utf-8"))["id2label"]
        self.directions = [DIRECTION[labels[str(i)].lower()] for i in range(len(labels))]
        self.tokenizer = Tokenizer.from_file(str(directory / "tokenizer.json"))
        self.tokenizer.enable_truncation(max_tokens)
        self.tokenizer.enable_padding()
        self.session = ort.InferenceSession(str(directory / "model.int8.onnx"),
                                            providers=["CPUExecutionProvider"])
        self.scorer_id = f"encoder-int8-{revision[:8]}"
        self.info = {"model": repo, "revision": revision, "quant": "int8", "prompt_hash": ""}

    def score(self, items):
        start = time.perf_counter()
        encoded = self.tokenizer.encode_batch([i.text for i in items])
        feed = {"input_ids": np.array([e.ids for e in encoded], np.int64),
                "attention_mask": np.array([e.attention_mask for e in encoded], np.int64),
                "token_type_ids": np.array([e.type_ids for e in encoded], np.int64)}
        names = {i.name for i in self.session.get_inputs()}
        logits = self.session.run(None, {k: v for k, v in feed.items() if k in names})[0]
        each = (time.perf_counter() - start) / len(items)
        return [ScoreResult(doc_id=i.doc_id, target_id=i.target_id, status="ok", seconds=each,
                            direction=self.directions[int(row.argmax())])
                for i, row in zip(items, logits, strict=True)]


def export(repo, revision, directory):
    """Descarga los pesos y genera el ONNX cuantizado (requiere el extra `export`)."""
    import torch
    from onnxruntime.quantization import QuantType, quantize_dynamic
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    tokenizer = AutoTokenizer.from_pretrained(repo, revision=revision)
    model = AutoModelForSequenceClassification.from_pretrained(repo, revision=revision).eval()
    model.config.return_dict = False
    sample = tokenizer(["Iberdrola gana mas"], return_tensors="pt")
    names = ["input_ids", "attention_mask", "token_type_ids"]
    full = directory / "model.onnx"
    torch.onnx.export(model, tuple(sample[n] for n in names), str(full), input_names=names,
                      output_names=["logits"], opset_version=17, dynamo=False,
                      dynamic_axes={n: {0: "batch", 1: "length"} for n in names} | {"logits": {0: "batch"}})
    quantize_dynamic(full, directory / "model.int8.onnx", weight_type=QuantType.QInt8)
    full.unlink()
    tokenizer.backend_tokenizer.save(str(directory / "tokenizer.json"))
    model.config.to_json_file(directory / "config.json")
