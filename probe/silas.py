import os, json, time, subprocess, sys
os.makedirs("probe/out", exist_ok=True)
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "transformers", "sentencepiece", "torch", "--index-url", "https://download.pytorch.org/whl/cpu", "--extra-index-url", "https://pypi.org/simple"], check=False)
from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
S = json.load(open("probe/sample.json"))
res = {}
for mid in ["facebook/nllb-200-distilled-600M", "facebook/nllb-200-distilled-1.3B"]:
    t0 = time.time()
    tok = AutoTokenizer.from_pretrained(mid, src_lang="pol_Latn"); m = AutoModelForSeq2SeqLM.from_pretrained(mid)
    t1 = time.time(); out = []
    for i in range(0, len(S), 16):
        b = [x[0] for x in S[i:i + 16]]
        enc = tok(b, return_tensors="pt", padding=True)
        g = m.generate(**enc, forced_bos_token_id=tok.convert_tokens_to_ids("lit_Latn"), max_new_tokens=64, num_beams=3)
        out += tok.batch_decode(g, skip_special_tokens=True)
    res[mid] = {"load": t1 - t0, "per": (time.time() - t1) / len(S), "out": out}
    del m
json.dump({"src": S, "res": res}, open("probe/out/nllb.json", "w"), ensure_ascii=False, indent=0)
