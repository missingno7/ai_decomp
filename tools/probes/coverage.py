"""Which constructions of matched code can the automatic template not write? Matched code is where the answer is known.

  python tools/probes/coverage.py FOLDER_OR_FILE.C ... [--types s16=s16,s32=s32,byte=u8] [--only NAMES.txt] [--sample 40]

One place of a function is written in another common way. Then the template made from that text has to contain the original
again. First the first version of every template is compared with the body it was made from: that has to be equal everywhere.

  ... --exe WCC386.EXE --flags="-4r -s" --include DIR
      also compiles each rewritten place: a construction that never changes the code does not belong into a template

Run it on an exported copy with accepted functions only (--only: a file with their names). A construction that is common, changes the
code and is not written back is the next one to add to matchkit/search/auto.py. Only constructions listed in rewrites() are seen.
"""
import argparse
import collections
import hashlib
import multiprocessing
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from matchkit.compile.source import functions                          # noqa: E402
from matchkit.search import auto                                       # noqa: E402
from matchkit.search.csyntax import FLIP, NEG, N, Parser, strip_comments   # noqa: E402
from matchkit.search.template import Template                          # noqa: E402

INV = {'+=': '+', '-=': '-', '*=': '*', '&=': '&', '|=': '|', '^=': '^', '<<=': '<<', '>>=': '>>', '/=': '/', '%=': '%'}
OTHER = {'short': 'int', 'int': 'short', 'long': 'short', 'unsigned char': 'int', 'unsigned short': 'short', 'unsigned int': 'int'}
TYPES = {}


def canon(body):
    """(text without layout, brackets and braces around one statement, declared names with their types)"""
    P=Parser(body,TYPES); t=P.t; tree=P.block(); decl=[]
    def E(n):
        k=n.k
        if k=='paren': return E(n.c[0])
        if k=='id': return n.op
        if k in('num','str'): return re.sub(r'\s+','',t[n.a:n.b])
        if k=='field':
            return E(n.c[0])+('->' if re.search(r'->\s*\w+\s*$',t[n.a:n.b]) else '.')+n.op
        if k=='cast': return '('+re.sub(r'\W','',n.op)+'*'*n.op.count('*')+')'+E(n.c[0])
        if k in('un',): return n.op+'('+E(n.c[0])+')'
        if k=='post': return E(n.c[0])+n.op+'P'
        if k=='index': return E(n.c[0])+'['+E(n.c[1])+']'
        if k=='call': return E(n.c[0])+'('+','.join(E(x) for x in n.c[1:])+')'
        return '('+(' '+n.op+' ').join(E(x) for x in n.c)+')' if k!='cond' else '('+E(n.c[0])+'?'+E(n.c[1])+':'+E(n.c[2])+')'
    def St(n):
        k=n.k
        if k=='block':
            out=[]
            for s in n.c:
                if s.k=='decl':
                    for it in s.c:
                        if it.c and it.c[0].k!='init': out.append(it.op[0]+' = '+E(it.c[0])+';')
                        decl.append((re.sub(r'\s+',' ',s.op).strip()+it.op[1],it.op[0]))
                elif s.k=='block' and not any(x.k=='decl' for x in s.c): out+= [St(x) for x in s.c]
                elif s.k!='empty': out.append(St(s))
            return '{'+' '.join(out)+'}' if len(out)!=1 else out[0]
        if k=='expr':
            e=n.c[0]
            if e.k=='post' or e.k=='un' and e.op in('++','--'): return e.op+E(e.c[0])+';'
            if e.k=='bin' and e.op==',': return ' '.join(St(N('expr','',0,0,[x])) for x in e.c)
            if e.k=='assign': return E(e.c[0])+f' {e.op} '+E(e.c[1])+';'
            return E(e)+';'
        if k=='if': return 'if '+E(n.c[0])+' '+St(n.c[1])+(' else '+St(n.c[2]) if len(n.c)>2 else '')
        if k=='for': return 'for ('+';'.join('' if x.k=='none' else St(N('expr','',0,0,[x])) for x in n.c[:3])+') '+St(n.c[3])
        if k in('while','switch'): return k+' '+E(n.c[0])+' '+St(n.c[1])
        if k=='do': return 'do '+St(n.c[1])+' while '+E(n.c[0])
        if k=='return': return 'return '+(E(n.c[0]) if n.c else '')+';'
        return re.sub(r'\s+',' ',t[n.a:n.b])
    x=St(tree); return x,tuple(sorted(decl))

def rewrites(body):
    """{construction that the matched code has: [a body where that one place is written another way]}"""
    P=Parser(body,TYPES); t=P.t; tree=P.block(); S=lambda n:t[n.a:n.b]; out=collections.defaultdict(list)
    def rep(*subs):
        x=t
        for a,b,r in sorted(subs,reverse=True): x=x[:a]+r+x[b:]
        return x
    par=lambda n:S(n) if n.k in('id','num','paren','index','call','field','post') else f'({S(n)})'
    calls=lambda n:any(x.k in('call','post','assign') or x.k=='un' and x.op in('++','--') for x in n.walk())
    decls={}; cnt=collections.Counter(n.op for n in tree.walk() if n.k=='id')
    blocks=[n for n in tree.walk() if n.k=='block']
    for b in blocks:
        for s in b.c:
            if s.k=='decl':
                for it in s.c: decls[it.op[0]]=(s,it,b)
    one=lambda s:s.c[0] if s.k=='block' and len(s.c)==1 else s
    jump=lambda n:any(x.k in('continue',) for x in n.walk())
    for b in blocks:
        ss=b.c
        for i,s in enumerate(ss):
            nx=ss[i+1] if i+1<len(ss) else None
            if s.k=='expr' and s.c[0].k=='assign':
                e=s.c[0]; l,r=e.c
                if e.op=='=' and r.k=='assign' and r.op=='=' and r.c[1].k in('num','id'):
                    v=r.c[1]; out['a = b = 0 in one statement'].append(rep((s.a,s.b,f'{S(r.c[0])} = {S(v)}; {S(l)} = {S(v)};')))
                if nx and nx.k=='expr' and nx.c[0].k=='assign' and e.op==nx.c[0].op=='=' and r.k=='num' and S(r)==S(nx.c[0].c[1]) and not calls(l):
                    out['a = 0; b = 0; in two statements'].append(rep((s.a,nx.b,f'{S(nx.c[0].c[0])} = {S(l)} = {S(r)};')))
                if e.op in INV: out['x += e'].append(rep((s.a,s.b,f'{S(l)} = {S(l)} {INV[e.op]} {par(r)};')))
                if e.op=='=' and l.k=='id' and l.op in decls and cnt[l.op]==2 and nx and nx.k in('expr','if','return') and not calls(r):
                    u=[x for x in nx.walk() if x.k=='id' and x.op==l.op]
                    if len(u)==1 and nx.c and (nx.k!='if' or u[0].b<=nx.c[0].b):
                        d,it,_=decls[l.op]
                        if len(d.c)==1 and not it.c: out['a local that names one value'].append(rep((d.a,d.b,''),(s.a,s.b,''),(u[0].a,u[0].b,f'({S(r)})')))
                if r.k=='cond' and e.op=='=': out['x = c ? a : b'].append(rep((s.a,s.b,f'if ({S(r.c[0])}) {S(l)} = {S(r.c[1])}; else {S(l)} = {S(r.c[2])};')))
                if nx and nx.k=='expr' and nx.c[0].k=='assign' and not calls(nx.c[0].c[1]) and not calls(r):
                    w=lambda q:{x.op for x in q.walk() if x.k in('id','field')}
                    f=nx.c[0]
                    if S(l) not in S(nx) and S(f.c[0]) not in S(s): out['order of two assignments'].append(rep((s.a,nx.b,f'{S(nx)} {S(s)}')))
            if s.k=='if' and len(s.c)==3:
                x,y=one(s.c[1]),one(s.c[2])
                if x.k==y.k=='expr' and x.c[0].k==y.c[0].k=='assign' and x.c[0].op==y.c[0].op=='=' and S(x.c[0].c[0])==S(y.c[0].c[0]):
                    out['if (c) x = a; else x = b;'].append(rep((s.a,s.b,f'{S(x.c[0].c[0])} = ({S(s.c[0])}) ? {par(x.c[0].c[1])} : {par(y.c[0].c[1])};')))
                c=s.c[0]
                if c.k=='bin' and c.op in NEG and s.c[2].k!='if': out['which branch of if/else comes first'].append(rep((c.a,c.b,f'{S(c.c[0])} {NEG[c.op]} {S(c.c[1])}'),(s.c[1].a,s.c[1].b,'{'+S(s.c[2])+'}'),(s.c[2].a,s.c[2].b,'{'+S(s.c[1])+'}')))
            if s.k=='if' and len(s.c)==2:
                c=s.c[0]
                if c.k=='bin' and c.op=='&&': out['if (a && b)'].append(rep((s.a,s.b,f'if ({S(c.c[0])}) {{ if ({S(c.c[1])}) {S(s.c[1])} }}')))
                x=one(s.c[1])
                if x.k=='if' and len(x.c)==2: out['if (a) if (b)'].append(rep((s.a,s.b,f'if (({S(c)}) && ({S(x.c[0])})) {S(x.c[1])}')))
                if x.k=='return' and not x.c and i+1<len(ss) and b is tree and not any(q.k in('decl','label') for q in ss[i+1:]) and c.k=='bin' and c.op in NEG:
                    out['early return'].append(rep((s.a,ss[-1].b,f'if ({S(c.c[0])} {NEG[c.op]} {S(c.c[1])}) {{ {t[ss[i+1].a:ss[-1].b]} }}')))
                if x.k=='continue' and i+1<len(ss) and c.k=='bin' and c.op in NEG and not any(q.k in('decl','label') for q in ss[i+1:]):
                    out['continue'].append(rep((s.a,ss[-1].b,f'if ({S(c.c[0])} {NEG[c.op]} {S(c.c[1])}) {{ {t[ss[i+1].a:ss[-1].b]} }}')))
            if s.k=='for' and all(x.k!='none' for x in s.c[:3]) and not jump(s.c[3]):
                i_,c,e,bd=s.c; inner=S(bd)[1:-1] if bd.k=='block' else S(bd)
                out['for loop'].append(rep((s.a,s.b,f'{S(i_)}; while ({S(c)}) {{ {inner} {S(e)}; }}')))
            if s.k=='do' and s.c[1].k=='block': 
                out['do { } while (c) behind a test'].append(rep((s.a,s.b,f'while ({S(s.c[0])}) {S(s.c[1])}')))
            if s.k=='while' and s.c[1].k=='block' and s.c[1].c and i and ss[i-1].k=='expr' and ss[i-1].c[0].k=='assign':
                last=s.c[1].c[-1]
                if last.k=='expr' and last.c[0].k in('post','assign','un') and not jump(s.c[1]): out['while loop'].append(rep((ss[i-1].a,s.b,f'for ({S(ss[i-1].c[0])}; {S(s.c[0])}; {S(last.c[0])}) {{ {t[s.c[1].a+1:last.a]} }}')))
            if s.k=='switch' and s.c[1].k=='block':
                k=s.c[1].c; parts=[]; cur=[]
                for q in k:
                    if q.k=='label' and cur and cur[-1].k in('break','return'): parts.append(cur); cur=[]
                    cur.append(q)
                parts.append(cur)
                if len(parts)>2 and all(p and p[-1].k in('break','return') for p in parts): out['order of the cases'].append(rep((parts[0][0].a,parts[1][-1].b,t[parts[1][0].a:parts[1][-1].b]+' '+t[parts[0][0].a:parts[0][-1].b])))
        for s in ss:
            if s.k=='decl':
                for it in s.c:
                    v,ty=it.op[0],re.sub(r'\s+',' ',s.op).strip()
                    if ty in OTHER and not it.op[1] and not it.op[2] and len(s.c)==1: out['type of a local'].append(rep((s.a,s.a+len(s.op),OTHER[ty])))
                    if b is not tree and len(s.c)==1 and cnt[v]>0 and not it.c and not it.op[2]: out['a local of an inner block'].append(rep((s.a,s.b,''),(tree.a+1,tree.a+1,'\n    '+S(s)+'\n')))
    for n in tree.walk():
        if n.k=='bin' and n.op in FLIP and n.c[1].k not in('num','un') and not calls(n): out['order in a comparison'].append(rep((n.a,n.b,f'{S(n.c[1])} {FLIP[n.op]} {S(n.c[0])}')))
        if n.k=='bin' and n.op in('+','*') and not calls(n) and n.c[0].k!='bin' and n.c[1].k not in('num','bin'): out['order in a sum or product'].append(rep((n.a,n.b,f'{par(n.c[1])} {n.op} {par(n.c[0])}')))
        if n.k=='bin' and n.op=='<<' and n.c[1].k=='num' and n.c[1].op.isdigit(): out['x << 3'].append(rep((n.a,n.b,f'({par(n.c[0])} * {1<<int(n.c[1].op)})')))
        if n.k=='bin' and n.op=='*' and n.c[1].k=='num' and n.c[1].op.isdigit() and int(n.c[1].op) in(2,4,8,16,32,64,128,256): out['x * 8'].append(rep((n.a,n.b,f'({par(n.c[0])} << {int(n.c[1].op).bit_length()-1})')))
        if n.k=='cast' and '*' not in n.op: out['a cast'].append(rep((n.a,n.c[0].a,'')))
        if n.k=='un' and n.op=='!' and not calls(n): out['!x'].append(rep((n.a,n.b,f'({par(n.c[0])} == 0)')))
        if n.k=='bin' and n.op in('==','!=') and n.c[1].k=='num' and n.c[1].op=='0' : out['x == 0'].append(rep((n.a,n.b,f'!{par(n.c[0])}' if n.op=='==' else S(n.c[0]))))
        if n.k in('if','while') and n.c[0].k=='bin' and n.c[0].c[0].k=='paren' and n.c[0].c[0].c[0].k=='assign' and n.k=='if':
            q=n.c[0].c[0].c[0]; out['assignment inside a test'].append(rep((n.a,n.a,f'{S(q)}; '),(n.c[0].c[0].a,n.c[0].c[0].b,S(q.c[0]))))
        if n.k=='bin' and n.op in('>','<','>=','<=') and n.c[1].k=='num' and n.c[1].op.isdigit() and int(n.c[1].op)>1:
            v=int(n.c[1].op); m={'>':('>=',v+1),'<':('<=',v-1),'>=':('>',v-1),'<=':('<',v+1)}[n.op]; out['x > 5 or x >= 6'].append(rep((n.c[0].b,n.b,f' {m[0]} {m[1]}')))
    for b in blocks:
        for s in b.c:
            if s.k=='expr':
                u=[x for x in s.walk() if x.k=='post' and x.c[0].k=='id' and not(s.c[0] is x)]
                if len(u)==1 and sum(x.k=='id' and x.op==u[0].c[0].op for x in s.walk())==1:
                    q=u[0]; out['*p++ or a[i++] inside an expression'].append(rep((q.a,q.b,S(q.c[0])),(s.b,s.b,f' {S(q.c[0])}{q.op};')))
    return {k:v for k,v in out.items() if v}


def same(got, want, kind):
    if kind in ('a local of an inner block', 'type of a local'):
        return got == want
    if kind == 'a local that names one value':                          # its name is free
        a, b = got[0], want[0]
        p, q = (set(re.findall(r'[A-Za-z_]\w*', x)) for x in (a, b))
        return a == b or len(p-q) == len(q-p) == 1 and re.sub(rf'\b{(p-q).pop()}\b', '?', a) == re.sub(rf'\b{(q-p).pop()}\b', '?', b)
    return got[0] == want[0]


def versions(T):
    """The text as it stands, every single other choice and every single move"""
    zero, rng = T.first(), random.Random(1)
    blocks = T.express(dict(zero))[2]
    yield zero, rng
    for k, n in T.size.items():
        for i in range(1, n):
            yield {**zero, k: i}, rng
    for block in blocks:
        order = sorted(block, key=zero.get)
        for i in range(len(order)):
            for j in range(len(order)):
                q = order[:]
                q.insert(j, q.pop(i))
                yield {**zero, **{k: n/64 for n, k in enumerate(q)}}, rng


def identity(job):
    """None when the first version of the template is the body, else what is wrong"""
    name, body, types = job
    TYPES.update(types)
    try:
        want = canon(body)[0]
    except (ValueError, IndexError):
        return 'not read'
    plain = re.compile(r'[{}; ]|(?<=;)break(?=;)')
    try:
        T = Template(auto.template(body, types))
        got = canon(T.express(T.first())[0])[0]
    except Exception as error:
        return f'{name}: {type(error).__name__} {error}'[:200]
    strip = lambda x: plain.sub('', x.replace(' break;', ''))          # noqa: E731
    return None if strip(got) == strip(want) else f'{name}: another program'


def back(job):
    """(construction, is the original in reach)"""
    kind, body, draft, types, full = job
    TYPES.update(types)
    want = canon(body)
    try:
        T = Template(auto.template(draft, types, full))
    except ValueError:
        return kind, False
    for n, (g, rng) in enumerate(versions(T)):
        if n > 6000:
            break
        try:
            if same(canon(T.express(g, rng)[0]), want, kind):
                return kind, True
        except (ValueError, IndexError):
            continue
    return kind, False


def effect(job):
    """[(construction, does the code change)], or None when the function cannot be batched"""
    path, name, rows, a = job
    from matchkit.compile import watcom as W
    text = path.read_bytes().decode('latin1').replace('\r\n', '\n')
    cc = W.Compiler(a.exe, hashlib.sha256(Path(a.exe).read_bytes()).hexdigest(), tuple(a.flags.split()), path.name, tuple(a.include), a.scratch)
    try:
        p = W.Functions(cc, text, [name], W.compiled_target(cc, text, [name]), a.frame)
        got = p.batch([p.source[slice(*p.places[name][1:])], *(d for _, d in rows)])
        return [(k, got[i][name].data != got[0][name].data) for i, (k, _) in enumerate(rows, 1) if i in got]
    except (ValueError, KeyError):
        return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('paths', nargs='+', type=Path)
    ap.add_argument('--types', default='')
    ap.add_argument('--only', type=Path)
    ap.add_argument('--sample', type=int, default=40, help='places tested for each construction')
    ap.add_argument('--full', action='store_true', help='the larger template')
    ap.add_argument('--jobs', type=int, default=8)
    ap.add_argument('--exe')
    ap.add_argument('--flags', default='')
    ap.add_argument('--include', action='append', default=[])
    ap.add_argument('--frame', default='ebp', choices=('ebp', 'esp'))
    ap.add_argument('--scratch', default='')
    a = ap.parse_args()
    types = dict(x.split('=') for x in a.types.split(',') if x)
    TYPES.update(types)
    OTHER.update({t: next((u for u, d in types.items() if d == ('s16' if c == 's32' else 's32')), 'int') for t, c in types.items()})
    only, rng = set(a.only.read_text('utf-8').split()) if a.only else None, random.Random(5)
    files = [f for p in a.paths for f in (sorted(p.rglob('*')) if p.is_dir() else [p]) if f.suffix.lower() == '.c']
    bodies = []
    for f in files:
        text = f.read_bytes().decode('latin1').replace('\r\n', '\n')
        bodies += [(f, n, strip_comments(text[b:e])) for n, (_, b, e) in functions(text).items()
                   if (only is None or n in only) and not re.search(r'(?m)^\s*#', text[b:e])]
    places, compiled, seen = collections.defaultdict(list), [], collections.Counter()
    with multiprocessing.Pool(a.jobs) as pool:
        wrong = pool.map(identity, [(n, b, types) for _, n, b in bodies], chunksize=8)
        print(f'{len(bodies)} functions: {wrong.count(None)} come back as they were, {wrong.count("not read")} not read')
        for w in [w for w in wrong if w not in (None, 'not read')][:20]:
            print('  ', w)
        for (f, n, b), w in zip(bodies, wrong):
            if w != 'not read':
                try:
                    found = rewrites(b)
                except (ValueError, IndexError):
                    continue
                seen.update(found.keys())
                rows = [(k, rng.choice(v)) for k, v in found.items()]
                compiled.append((f, n, rows, a))
                for k, d in rows:
                    places[k].append((k, b, d, types, a.full))
        jobs = [j for v in places.values() for j in rng.sample(v, min(a.sample, len(v)))]
        reached = collections.defaultdict(list)
        for k, ok in pool.imap_unordered(back, jobs):
            reached[k].append(ok)
        changes = collections.defaultdict(list)
        if a.exe:
            for rows in pool.imap_unordered(effect, compiled):
                for k, c in rows or ():
                    changes[k].append(c)
    print(f'{"construction":40}{"functions":>10}{"written back":>14}'+('   changes the code' if a.exe else ''))
    for k, n in seen.most_common():
        r, c = reached[k], changes[k]
        print(f'{k:40}{n:6} {n/len(bodies):3.0%}{sum(r):8} of {len(r):2}'+(f'{sum(c):9} of {len(c)}' if c else ''))


if __name__ == '__main__':
    main()
