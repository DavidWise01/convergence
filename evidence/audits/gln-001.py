"""GLN-001 | Python 3.11+. Use python gln-001.py [--download] DIRECTORY.
Fetch only the pinned public text inputs with --download. Otherwise use an existing
input directory. No Lean code is executed. Results are source observations only.
"""
import argparse, hashlib, json, re, tomllib
from pathlib import Path
from urllib.parse import quote
from urllib.request import urlopen

# Local filename -> repository, commit, path, Git blob ID
FILES = {
  "Challenge.lean": [
    "constantterm/gln",
    "2e2c0bfdd88ec0fd0bc137d3b503558aeb2d7474",
    "Challenge.lean",
    "5fce885445240d6c0f0cdb621c71ea8cbc56a400"
  ],
  "comparator.json": [
    "constantterm/gln",
    "2e2c0bfdd88ec0fd0bc137d3b503558aeb2d7474",
    "comparator.json",
    "e47fed318d4e0ae1b313a81cbad087de5677dd7e"
  ],
  "lakefile.toml": [
    "constantterm/gln",
    "2e2c0bfdd88ec0fd0bc137d3b503558aeb2d7474",
    "lakefile.toml",
    "76701c8846072e0f474add4c295debfcf9da9422"
  ],
  "Main.lean": [
    "constantterm/gln",
    "2e2c0bfdd88ec0fd0bc137d3b503558aeb2d7474",
    "Results/Main.lean",
    "2656a8af4d243dc204415bd633aab71118518c4c"
  ],
  "Definitions.lean": [
    "constantterm/gln",
    "2e2c0bfdd88ec0fd0bc137d3b503558aeb2d7474",
    "Results/Definitions.lean",
    "538fedee4bd42961ccac35ed9d5303ee883b03bc"
  ],
  "Beyond.lean": [
    "constantterm/gln",
    "2e2c0bfdd88ec0fd0bc137d3b503558aeb2d7474",
    "Results/Beyond.lean",
    "037987e9b317d168ae7cc07abd02d4ddd1f058bc"
  ],
  "All.lean": [
    "constantterm/gln",
    "2e2c0bfdd88ec0fd0bc137d3b503558aeb2d7474",
    "Results/All.lean",
    "045bd272daf70bcd20cc291c62c420de16fd23b3"
  ],
  "lake-manifest.json": [
    "constantterm/gln",
    "2e2c0bfdd88ec0fd0bc137d3b503558aeb2d7474",
    "lake-manifest.json",
    "92087ee0fd45e8dbeebb55e1f2fd1e64b8a3c5c5"
  ],
  "lean-toolchain": [
    "constantterm/gln",
    "2e2c0bfdd88ec0fd0bc137d3b503558aeb2d7474",
    "lean-toolchain",
    "ba8ebf2dbaf6a668cd2a0e086186d6d569b69ff5"
  ],
  "RiemannHypothesisAndCodes.lean": [
    "constantterm/gln",
    "2e2c0bfdd88ec0fd0bc137d3b503558aeb2d7474",
    "GaussianModel/Foundations/RiemannHypothesisAndCodes.lean",
    "932d1ba6e21cc2186a1ddd043a93d3823b0aa4c5"
  ],
  "glnsample": [
    "constantterm/gln",
    "2e2c0bfdd88ec0fd0bc137d3b503558aeb2d7474",
    "AbelianVarieties/MumfordTate/ThetaModels/Foundations/Constructible/Monodromy.lean",
    "fa77e77a6ddeaa1233cc48c0943cb4a4f879b2d1"
  ],
  "glnimport": [
    "constantterm/gln",
    "2e2c0bfdd88ec0fd0bc137d3b503558aeb2d7474",
    "AbelianVarieties/MumfordTate/ThetaModels/Foundations/Constructible/FiniteProjection.lean",
    "06a5ab166a778b2ef3097137a68cd994081930d6"
  ],
  "oldsample": [
    "Deicyde/alpoge-dec14",
    "0cb509cce46cf3c52b5514417d83a031936988ce",
    "Arithmetic/project-02/src/P/M64817.lean",
    "1c4fbab2cd802370562413112317aff4f8cba2f6"
  ],
  "oldimport": [
    "Deicyde/alpoge-dec14",
    "0cb509cce46cf3c52b5514417d83a031936988ce",
    "Arithmetic/project-02/src/P/M10487.lean",
    "1a9786f9181616b6508edf3a2604789d773a7c40"
  ],
  "readable": [
    "AndrewVSutherland/alpoge-anon-claude",
    "91ea0fd91b5fa65ae27c3b5a743ea0b3a856fb14",
    "projects/02-sharp-mordell-faltings-bmy/src/P/ExplicitAbelianVarieties/ThetaFunctions/PiecewiseLagrange.lean",
    "4b6049a950220145f325c1f50135c23bc189fd91"
  ],
  "aacimport": [
    "AndrewVSutherland/alpoge-anon-claude",
    "91ea0fd91b5fa65ae27c3b5a743ea0b3a856fb14",
    "projects/02-sharp-mordell-faltings-bmy/src/P/ExplicitAbelianVarieties/ThetaFunctions/MvPolynomialAevalCondition.lean",
    "cb61efcb4bf465609d296a055e700cc2f4abd011"
  ],
  "RiemannZeta.lean": [
    "leanprover-community/mathlib4",
    "d13f23b723b8a846827a245b89c10fc7d3f11612",
    "Mathlib/NumberTheory/LSeries/RiemannZeta.lean",
    "b382f3d6c15762c9db38ddea5e1b572455631f27"
  ],
  "tarballs.sha256": [
    "Deicyde/alpoge-dec14",
    "0cb509cce46cf3c52b5514417d83a031936988ce",
    "tarballs.sha256",
    "b247fec6c579fe45e5eaba1cd21b72aa2481febb"
  ],
  "INPUTS.sha256": [
    "Deicyde/alpoge-dec14",
    "0cb509cce46cf3c52b5514417d83a031936988ce",
    "timestamps/20261213T071147Z-inputs-and-exports/INPUTS.sha256",
    "b247fec6c579fe45e5eaba1cd21b72aa2481febb"
  ],
  "Checkv4.36.0.lean": [
    "leanprover/lean4",
    "611c117bfaf7b7ae1cfcf246ce6fba31e8f509e9",
    "src/lake/Lake/CLI/Check.lean",
    "8ec393aabb3d106da38db76c31b8f179fb6eac80"
  ],
  "Checkv4.37.0-rc2.lean": [
    "leanprover/lean4",
    "97c12b4b3a30da846df0acb6ea9bedffa21428ea",
    "src/lake/Lake/CLI/Check.lean",
    "67b4ec6aa3b572d8f0c17d248b6f1668dda6e91b"
  ]
}
EXPECTED = {"Challenge.lean":"7192667d9446d5714487fb3907e57df3184e74b949f0810ab0477fc7f0b54e1d",
            "comparator.json":"ed38cb3f4b485b1110c11b77529d609d00f75b31283bc1e75ced2452e8e7b18e"}

def require(ok, what):
    if not ok:
        raise ValueError(what)

def load_inputs(folder, download):
    result = {}
    for name,(repo,rev,path,blob) in FILES.items():
        dst = folder/name
        if download and not dst.exists():
            with urlopen(f'https://raw.githubusercontent.com/{repo}/{rev}/{quote(path)}', timeout=90) as response:
                raw = response.read()
        else:
            raw = dst.read_bytes()
        require(hashlib.sha1(f'blob {len(raw)}\0'.encode()+raw).hexdigest()==blob, name)
        if name in EXPECTED:
            require(hashlib.sha256(raw).hexdigest()==EXPECTED[name],name+" MIT checksum")
        result[name]=raw.decode("utf-8")
        if download and not dst.exists():
            with dst.open("xb") as out:
                out.write(raw)
    return result

def compare(x,y):
    a,b=x.splitlines(),y.splitlines()
    require(len(a)==len(b),"line count differs")
    def keep(t):
        return bool(t.strip()) and not t.lstrip().startswith("import ")
    require(all(keep(i)==keep(j) for i,j in zip(a,b)), "different line layout")
    pairs=[(i,j) for i,j in zip(a,b) if keep(i)]
    def mask(s):
        return re.sub("[a-zA-Z0-9_]+","@",s)
    left,right=zip(*pairs)
    best=max(sum(i==j for i,j in zip(left,right[n:]+right[:n])) for n in range(1,len(right)))
    return dict(best_nonzero_circular_shift=best,lines=len(a),body=len(pairs),exact=sum(i==j for i,j in pairs),
                exact_length_at_least_60=sum(i==j and len(i)>=60 for i,j in pairs),
                masked=sum(mask(i)==mask(j) for i,j in pairs))

def run(d):
    cfg=json.loads(d["comparator.json"])
    names=cfg["theorem_names"]
    require(len(set(names))==len(names),"duplicate target")
    public=[n[8:] for n in names if n.startswith("Results.")]
    c=d["Challenge.lean"]
    # Text only, restricted to the final Results sections and the three wrapper modules.
    def signatures(t):
        hits=re.findall(r"^theorem (\w+) : (.*?)\s*:=",t,re.M|re.S)
        tab={n:" ".join(s.split()) for n,s in hits}
        require(len(tab)==len(hits),"duplicate wrapper")
        return tab
    modules=["Main.lean","Definitions.lean","Beyond.lean"]
    wrappers="\n".join(d[m] for m in modules)
    targets=signatures(c[c.index("\nnamespace Results\n"):])
    require(set(public)==set(targets) and signatures(wrappers)==targets, "signature mismatch")
    require(not re.search(r"\bsorry\b",wrappers),"placeholder in wrapper")
    require("_root_.RiemannHypothesis" in targets["riemann_hypothesis_standard_and_pairs"]
            and "GaussianFoundations.Main.riemann" in d["Main.lean"]
            and "theorem riemann : _root_.RiemannHypothesis" in d["RiemannHypothesisAndCodes.lean"]
            and "def RiemannHypothesis : Prop" in d["RiemannZeta.lean"],"RH reference")
    require(d["tarballs.sha256"]==d["INPUTS.sha256"], "mirror lists")
    packages=json.loads(d["lake-manifest.json"])["packages"]
    require(next(p["rev"] for p in packages if p["name"]=="mathlib")==FILES["RiemannZeta.lean"][1],"Mathlib pin")
    lake=tomllib.loads(d["lakefile.toml"])
    pairs={}
    for a,b,r in [("glnsample","oldsample","readable"),("glnimport","oldimport","aacimport")]:
        pairs[a]={"vs_earlier":compare(d[a],d[b]), "vs_readable":compare(d[a],d[r])}
    return dict(blobs=len(FILES), matched_mit_sha256=EXPECTED,lean=d["lean-toolchain"].strip(),
        libraries=len(lake["lean_lib"]),default_targets=len(lake["defaultTargets"]),
        config_targets=len(names),matched_result_signatures=len(public),auxiliary=len(names)-len(public),
        generated_suffix=sum(bool(re.search(r"_proof_\d+$",n)) for n in names),
        by_module={m:len(signatures(d[m])) for m in modules},permitted_axioms=cfg["permitted_axioms"],
        archive_list_count=len(d["tarballs.sha256"].splitlines()),line_comparisons=pairs)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--download",action="store_true")
    p.add_argument("folder",type=Path)
    args=p.parse_args()
    if args.download:
        args.folder.mkdir(exist_ok=True,parents=True)
    print(json.dumps(run(load_inputs(args.folder,args.download)),indent=2,sort_keys=True))
