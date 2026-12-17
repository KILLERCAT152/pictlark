"""Optional CPU translation process. No network, persistent services or downloads."""
from pathlib import Path
import json
import re
import sys


def offline(event, args):
    if event in {"socket.connect", "socket.sendto", "socket.getaddrinfo"}:
        raise PermissionError("Translation is offline")


def run(directory):
    import ctranslate2
    import sentencepiece
    tokenizer = sentencepiece.SentencePieceProcessor(model_proto=(directory / "sentencepiece.model").read_bytes())
    translator = ctranslate2.Translator(str(directory / "model"), device="cpu", intra_threads=2)
    def translate(text):
        result = []
        for part in re.split(r"[。！？\n；]+",text):
            if not part.strip():
                continue
            tokens = tokenizer.encode(part, out_type=str)
            seqs = [tokens[i:i+120] for i in range(0, len(tokens), 120)]
            for output in translator.translate_batch(seqs, beam_size=3, max_decoding_length=180, replace_unknowns=True):
                result.append(tokenizer.decode(output.hypotheses[0]).replace("▁"," ").strip(" ."))
        return ", ".join(result)
    print(json.dumps([translate(s) for s in json.load(sys.stdin)]))


if __name__ == "__main__":
    sys.addaudithook(offline)
    run(Path(sys.argv[1]))
