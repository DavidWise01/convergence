"""BITNET-001. Python 3.9+. Run with no options for the independent test.
Optional --sources DIR runs reviewed extracts from local, hash-checked sources
(Node.js and NumPy required). Use --urls to list the exact inputs to save.
No network requests. No inference. Run without -O for assertions.
"""
import argparse, hashlib, itertools, json, pathlib, subprocess
if not __debug__:
    raise RuntimeError("enable assertions")
sources = [
 [
  "the-balanced-trit.html",
  "DavidWise01/the-balanced-trit",
  "fdebdf26369f8f710e1af901e2237e1061f68a70",
  "index.html",
  11,
  12,
  "5cf0e67c7c67bf122a05c9c696f6a659438c3722b72d0046329e849997dd95d4"
 ],
 [
  "ternary-lattice.html",
  "DavidWise01/ternary-lattice",
  "887a06833711bac83ec2ef54dc08d4ff30f6e115",
  "index.html",
  104,
  109,
  "1b2e64b732f0e103d902dfa362c0d273cb2b17c3d72ec6e251dcc2d55d125894"
 ],
 [
  "ternary-odometer.html",
  "DavidWise01/ternary-odometer",
  "6a8e080c2c4d164c71388981038ac32a523312e1",
  "index.html",
  134,
  135,
  "9f95bc71ba4112ac81860ed7df9bbcdd43e5d12a93e915bab0f92fc6f1a40b4e"
 ],
 [
  "BitNetconvert-hf-to-gguf-bitnet.py",
  "microsoft/BitNet",
  "0b341e582afbf9e1011f24744b554c96a3477eb5",
  "utils/convert-hf-to-gguf-bitnet.py",
  553,
  600,
  "7dd5adff3f28f0c75080ce74111b548fb871551dca3a2ff4aa7ab7cbbefed714"
 ],
 [
  "BitNetcodegen_tl2.py",
  "microsoft/BitNet",
  "0b341e582afbf9e1011f24744b554c96a3477eb5",
  "utils/codegen_tl2.py",
  127,
  157,
  "1cefe8a4a25ec11a8c95820b589c87c870da660fdc154239890d16231f892d0b"
 ]
]
words = list(itertools.product((-1,0,1),repeat=3))
def dot(w,x):
    return sum(i*j for i,j in zip(w,x))
def bal(v):
    return (v+1)%3-1
def rules(l,c,r):
    return [bal(l+c+r),bal(l+r),bal(l*r+c)]
def table(x):
    a,b,c=x
    return [0,c,b-c,b,b+c,a-b-c,a-b,a-b+c,a-c,a,a+c,a+b-c,a+b,a+b+c]
def code(w):
    return dot(w,(9,3,1))
def lookup(w,x):
    n=code(w)
    return (-1 if n<0 else 1)*table(x)[abs(n)]
def test():
    assert list(map(code,words))==list(range(-13,14))
    for tick,w in enumerate(words):
        assert code(w)==tick-13
        assert code(tuple(-i for i in w))==-code(w)
        for x in words:
            assert lookup(w,x)==dot(w,x)
    scores={}
    for j,name in enumerate(('add','lr','nl')):
        # Here the lattice states are inputs, and x is a fixed weight triple.
        counts={x:sum(bal(lookup(x,w))==rules(*w)[j] for w in words) for x in words}
        best=max(counts.values())
        scores[name]=dict(best=best,weights=[x for x in words if counts[x]==best])
    assert scores['add']['weights']==[(1,1,1)] and scores['lr']['weights']==[(1,0,1)]
    assert scores['nl']['best']<27
    return dict(signed_addresses=27,opposite_pairs=13,fixed_points=1,
                lookup_matches=729,balanced_mod_3_scores=scores)
def replay(folder):
    selected=[]
    for name,repo,rev,path,a,b,digest in sources:
        raw=(pathlib.Path(folder)/name).read_bytes()
        assert hashlib.sha256(raw).hexdigest()==digest,name
        selected.append('\n'.join(raw.decode().splitlines()[a-1:b]))
    codec,lattice,odometer,packer,constructor=selected
    js=codec+'\n'+lattice+'\nfor(let tick=0;tick<27;tick++){\n'+odometer+"""
      const w=[a-1,b-1,c-1], rev=w.slice().reverse(), s=dec(rev);
      console.log(JSON.stringify([val,w,s,enc(s).concat(0,0).slice(0,3),
        RULES.add(...w),RULES.lr(...w),RULES.nl(...w)]));}"""
    rows=subprocess.check_output(['node','-e',js],text=True).splitlines()
    assert len(rows)==27
    import numpy as np
    env={'np':np,'__builtins__':{'range':range}}
    exec(packer,env)
    for tick,(w,row) in enumerate(zip(words,rows)):
        n=code(w)
        assert json.loads(row)==[tick,list(w),n,list(w[::-1]),*rules(*w)]
        # Uniform 256 x 96 test tile. Every packed pair has identical nibbles.
        tile=np.tile(np.array(w,dtype=np.float32),(256,32))
        out=[]
        env['preprocess_three_weights_tl2'](256,96,tile.size,256,96,32,6,tile,out)
        data=np.concatenate(out)
        assert data.size==5120 and np.all(data[:4096]==17*abs(n))
        assert np.all(data[4096:]==(255 if n<0 else 0))
    # Interpret the generator's vector arithmetic on one scalar lane.
    import re
    for x in words:
        v={}
        for line in constructor.splitlines():
            if 'vec_lut[' not in line: continue
            i=int(re.search(r'vec_lut\[(\d+)\]',line)[1])
            if 'setzero' in line: v[i]=0
            else:
                y=x[int(re.search(r'vec_b([012])i',line)[1])]
                if '_add_' in line: v[i]+=y
                elif '_sub_' in line: v[i]-=y
                else: v[i]=y
        assert [v[i] for i in range(16)]==table(x)+[0,0]
    return dict(js_rows=27,uniform_tiles=27,bytes_checked=27*5120,
                lookup_vectors_interpreted=27)
if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--sources')
    cli.add_argument('--urls',action='store_true')
    args=cli.parse_args()
    if args.urls:
        for name,repo,rev,path,*rest in sources:
            print(name,'https://raw.githubusercontent.com/'+repo+'/'+rev+'/'+path)
    else:
        result=test()
        if args.sources: result['pinned_source_replay']=replay(args.sources)
        print(json.dumps(result,sort_keys=True))
