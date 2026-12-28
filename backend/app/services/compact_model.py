"""CPU inference for the pinned Sentence Transformers MiniLM export."""
import hashlib
from pathlib import Path

import numpy as np


REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
DIGEST = "b941bf19f1f1283680f449fa6a7336bb5600bdcd5f84d10ddc5cd72218a0fd21"


class MiniLM:
    max_seq_length = 256

    def __init__(self, model, revision):
        import onnxruntime as ort
        from huggingface_hub import hf_hub_download
        from tokenizers import Tokenizer

        if model != "sentence-transformers/all-MiniLM-L6-v2" or revision != REVISION:
            raise ValueError("Use pinned MiniLM for compact inference")

        def asset(name):
            return hf_hub_download(model, name, revision=revision, token=False)

        path = asset("onnx/model_quint8_avx2.onnx")
        with Path(path).open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != DIGEST:
                raise ValueError("Unexpected model digest")
        self.tokenizer = Tokenizer.from_file(asset("tokenizer.json"))
        self.tokenizer.no_padding()
        self.tokenizer.no_truncation()
        options = ort.SessionOptions()
        options.intra_op_num_threads = 1
        options.inter_op_num_threads = 1
        options.enable_cpu_mem_arena = False
        options.enable_mem_pattern = False
        self.session = ort.InferenceSession(path, options, providers=["CPUExecutionProvider"])

    def get_embedding_dimension(self):
        return 384

    def encode(self, texts, batch_size, **kwargs):
        output = []
        for start in range(0, len(texts), batch_size):
            rows = [self.tokenizer.encode(t) for t in texts[start:start+batch_size]]
            for row in rows:
                if len(row.ids) > self.max_seq_length:
                    row.truncate(self.max_seq_length - 1)
                    ids = row.ids + [self.tokenizer.token_to_id("[SEP]")]
                else:
                    ids = row.ids
                row_ids = np.asarray([ids], dtype=np.int64)
                data = {"input_ids": row_ids, "attention_mask": np.ones_like(row_ids),
                        "token_type_ids": np.zeros_like(row_ids)}
                hidden = self.session.run(None, {x.name: data[x.name] for x in self.session.get_inputs()})[0]
                pooled = hidden[0].mean(axis=0)
                output.append(pooled / np.linalg.norm(pooled))
        return np.asarray(output, dtype=np.float32)
