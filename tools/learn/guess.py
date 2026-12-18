"""Many guesses for each wrong place, in one batch on the GPU. Experimental, see docs/research.md.

  python tools/learn/guess.py ASK.json OUT.json --model DIR [--each 64] [--heat 1.0]

ASK: what places.py ask writes. OUT is what places.py take reads. Needs vLLM, so Linux or WSL. A model of 1.5 billion parameters wrote
about 10,000 tokens or 140 guesses a second on an RTX 4090.
"""
import argparse
import json
import time

from vllm import LLM, SamplingParams

if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('ask')
    ap.add_argument('out')
    ap.add_argument('--model', required=True)
    ap.add_argument('--each', type=int, default=64)
    ap.add_argument('--heat', type=float, default=1.)
    ap.add_argument('--longest', type=int, default=3072)
    a = ap.parse_args()
    rows = json.load(open(a.ask, encoding='utf-8'))
    llm = LLM(a.model, max_model_len=a.longest, gpu_memory_utilization=.86, enable_prefix_caching=True, max_num_seqs=128)
    tokens, asked, how = llm.get_tokenizer(), [], []
    for r in rows:
        n = len(tokens(r['prompt']).input_ids)
        room = min(int(len(tokens(r['body']).input_ids)*1.35)+120, a.longest-n-8)      # an answer is about as long as what it replaces
        if room >= 64:
            asked.append(r)
            how.append(SamplingParams(n=a.each, temperature=a.heat, top_p=.97, max_tokens=room))
    t0 = time.time()
    for r, got in zip(asked, llm.generate([r['prompt'] for r in asked], how)):
        r['out'] = [c.text for c in got.outputs]
    json.dump(dict(rows=rows), open(a.out, 'w', encoding='utf-8'))
    print(f'{len(asked)} of {len(rows)} places, {len(asked)*a.each/(time.time()-t0):.0f} guesses a second')
