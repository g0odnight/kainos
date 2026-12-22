"""Lenkų → lietuvių vertimas su NLLB-200 (600M parametrų, CTranslate2 int8): tiesiogiai pl→lt, be anglų kalbos tarpe
(Argos vertė pl→en→lt, todėl „próżniowo“ virsdavo „dulkių siurbliu“, „kapustą“ – „grynaisiais pinigais“).
Modelis – facebook/nllb-200-distilled-600M (CC-BY-NC 4.0, nekomercinis naudojimas), CTranslate2 versija iš Hugging Face;
parsisiunčiamas vieną kartą ir laikomas GitHub Actions talpykloje (~600 MB). Torch nereikia."""
import os, pathlib, urllib.request

REPO = "JustFrederik/nllb-200-distilled-600M-ct2-int8"
FILES = ["config.json", "model.bin", "sentencepiece.bpe.model", "shared_vocabulary.txt"]
DIR = pathlib.Path(os.environ.get("NLLB_DIR") or pathlib.Path.home() / ".cache" / "nllb600-int8")


def ensure():
    DIR.mkdir(parents=True, exist_ok=True)
    for f in FILES:
        p = DIR / f
        if p.exists() and p.stat().st_size > 0: continue
        tmp = p.with_name(p.name + ".part")
        with urllib.request.urlopen(f"https://huggingface.co/{REPO}/resolve/main/{f}", timeout=900) as r, open(tmp, "wb") as o:
            while True:
                b = r.read(1 << 20)
                if not b: break
                o.write(b)
        tmp.rename(p)
    return DIR


_T = None
def translator():
    """-> funkcija(tekstų sąrašas) -> vertimų sąrašas (paketais; keli šimtai pavadinimų per minutę 4 branduoliais)."""
    global _T
    if _T is None:
        import ctranslate2, sentencepiece as spm
        d = ensure()
        tr = ctranslate2.Translator(str(d), device="cpu", compute_type="int8", intra_threads=os.cpu_count() or 4)
        sp = spm.SentencePieceProcessor(model_file=str(d / "sentencepiece.bpe.model"))
        def T(texts, beam=4):
            src = [["pol_Latn"] + sp.encode(t, out_type=str)[:120] + ["</s>"] for t in texts]
            res = tr.translate_batch(src, target_prefix=[["lit_Latn"]] * len(src), beam_size=beam,
                                     max_decoding_length=96, max_batch_size=24, repetition_penalty=1.1)
            return [sp.decode(r.hypotheses[0][1:]).strip() for r in res]
        _T = T
    return _T
