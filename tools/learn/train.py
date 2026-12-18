"""Teach a small code model to write the right statements of a wrong place. Experimental, see docs/research.md.

  python tools/learn/train.py EXAMPLES.jsonl OUT_DIR [--model Qwen/Qwen2.5-Coder-1.5B] [--epochs 2]

EXAMPLES: what places.py make writes. Needs a GPU with 24 GB, PyTorch, transformers and bitsandbytes; 26,000 examples took 43 minutes on
an RTX 4090. Only the tokens of the answer are scored: scoring every token of the prompt too needs four times the memory, and on Windows
the driver then moves the work into system memory without a word, which made the first run ten times slower.
"""
import argparse
import json
import math
import random
import time

import bitsandbytes
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('data')
ap.add_argument('out')
ap.add_argument('--model', default='Qwen/Qwen2.5-Coder-1.5B')
ap.add_argument('--epochs', type=float, default=2)
ap.add_argument('--rate', type=float, default=4e-5)
ap.add_argument('--real', type=int, default=3, help='how often an example from a real draft counts')
ap.add_argument('--tokens', type=int, default=12000, help='in one batch, padding included')
ap.add_argument('--longest', type=int, default=1500)
a = ap.parse_args()
random.seed(1)
torch.manual_seed(1)
torch.cuda.set_per_process_memory_fraction(.8)
tokens = AutoTokenizer.from_pretrained(a.model)
rows = [json.loads(line) for line in open(a.data, encoding='utf-8')]
names = sorted({r['function'] for r in rows})
random.shuffle(names)
held, end = set(names[:max(20, len(names)//40)]), tokens.eos_token_id  # whole functions, to watch the training
pairs = [(r, tokens(r['prompt']).input_ids, [*tokens(r['answer']).input_ids, end]) for r in rows]
pairs = [(r, p, q) for r, p, q in pairs if len(p)+len(q) <= a.longest]
train = [(p, q) for r, p, q in pairs if r['function'] not in held for _ in range(a.real if r['kind'] == 'real' else 1)]
watch = [(p, q) for r, p, q in pairs if r['function'] in held][:600]
print(f'{len(rows)} examples, {len(rows)-len(pairs)} too long, {len(train)} to learn from, {len(watch)} to watch', flush=True)


def batches(items, mix=True):
    items, out = list(items), []
    if mix:
        random.shuffle(items)
    for i in range(0, len(items), 2000):                               # alike in length, so little is padding
        batch = []
        for e in sorted(items[i:i+2000], key=lambda e: len(e[0])+len(e[1])):
            if batch and (len(e[0])+len(e[1]))*(len(batch)+1) > a.tokens:
                out.append(batch)
                batch = []
            batch.append(e)
        out.append(batch)
    if mix:
        random.shuffle(out)
    return out


def scores(batch):
    """(scores of the next token, the right token) at every place of an answer, and where these are"""
    n = max(len(p)+len(q) for p, q in batch)
    x, y, m = torch.full((len(batch), n), end), torch.full((len(batch), n), -100), torch.zeros((len(batch), n), dtype=torch.long)
    for i, (p, q) in enumerate(batch):
        x[i, :len(p)+len(q)], y[i, len(p):len(p)+len(q)], m[i, :len(p)+len(q)] = torch.tensor(p+q), torch.tensor(q), 1
    hidden = net.model(input_ids=x.cuda(), attention_mask=m.cuda()).last_hidden_state[:, :-1]
    want = y[:, 1:].cuda()
    return net.lm_head(hidden[want != -100]).float(), want[want != -100], want != -100


def watched():
    """(loss for each token, share of answers that are right token by token)"""
    net.eval()
    loss = count = right = 0
    with torch.no_grad():
        for batch in batches(watch, False):
            out, want, where = scores(batch)
            loss += torch.nn.functional.cross_entropy(out, want, reduction='sum').item()
            count += len(want)
            wrong = torch.zeros_like(where)
            wrong[where] = out.argmax(-1) != want
            right += (~wrong.any(1)).sum().item()
    net.train()
    return round(loss/count, 4), round(right/len(watch), 3)


net = AutoModelForCausalLM.from_pretrained(a.model, dtype=torch.bfloat16).cuda()
net.gradient_checkpointing_enable()
net.config.use_cache = False
optimizer = bitsandbytes.optim.AdamW8bit(net.parameters(), lr=a.rate, weight_decay=.01)
print('before', watched(), flush=True)
plan = batches(train)
total, step, t0, seen = int(len(plan)*a.epochs/2), 0, time.time(), 0
while step < total:
    for k, batch in enumerate(plan):
        out, want, _ = scores(batch)
        (torch.nn.functional.cross_entropy(out, want)/2).backward()
        seen += sum(len(p)+len(q) for p, q in batch)
        if k % 2:                                                      # two batches for one step
            step += 1
            rate = a.rate*min(1, step/100)*(.5+.5*math.cos(math.pi*min(1, step/total)))
            for group in optimizer.param_groups:
                group['lr'] = rate
            torch.nn.utils.clip_grad_norm_(net.parameters(), 1.)
            optimizer.step()
            optimizer.zero_grad(set_to_none=True)
            if step % 250 == 0:
                print(step, 'of', total, 'held out', watched(), f'{seen/(time.time()-t0):.0f} tokens/s', flush=True)
            if step >= total:
                break
    plan = batches(train)
net.config.use_cache = True
net.save_pretrained(a.out)
tokens.save_pretrained(a.out)
print('after', watched(), f'{torch.cuda.max_memory_allocated()/1e9:.1f} GB')
