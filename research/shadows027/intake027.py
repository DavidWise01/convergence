"""CONVERGENCE-027: bounded historical HJC-132 ZIP custody intake."""
import hashlib,io,json,sys,zipfile
from pathlib import Path
ZIP_SHA="c0865896f911a4b6595de24d022df0ab0d9473f7e8c949237c132d8964c032bc"
MANIFEST_SHA="fca15a586985e9ea7313a460cc8e2fb68906fb82a3de82f44aa8239cb4c3555c"
class Hold(ValueError):pass
def ingest(path,expected_sha=ZIP_SHA):
    p=Path(path)
    if p.is_symlink() or not p.is_file():raise Hold("027 original ZIP unavailable")
    if not isinstance(expected_sha,str) or len(expected_sha)!=64:raise Hold("027 trusted digest missing")
    data=p.read_bytes()
    digest=hashlib.sha256(data).hexdigest()
    if digest!=expected_sha:raise Hold("027 historical archive digest mismatch")
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            entries=z.infolist()
            if not entries:raise Hold("027 empty ZIP")
            if len({v.filename for v in entries})!=len(entries):
                raise Hold("027 duplicate archived names")
            result=[]
            for item in entries:
                n=item.filename
                if (n.startswith("/") or "\\" in n or ".." in n.split("/") or
                    item.flag_bits&1 or ((item.external_attr>>16)&0o170000)==0o120000):
                    raise Hold("027 unsafe ZIP member")
                if item.is_dir():continue
                if item.file_size>20_000_000:raise Hold("027 member exceeds limit")
                content=z.read(item)
                result.append({"path":n,"bytes":len(content),
                    "sha256":hashlib.sha256(content).hexdigest()})
    except (zipfile.BadZipFile,RuntimeError) as err:
        raise Hold("027 invalid ZIP structure") from err
    return {"status":"ZIP_BYTES_VERIFIED","digest":digest,"inventory":result,
            "hjc125_original_rank":"HOLD"}
if __name__=="__main__":
    try:
        if len(sys.argv)!=2:raise Hold("027 original archive path required")
        print(json.dumps(ingest(sys.argv[1]),sort_keys=True,indent=2))
    except (Hold,OSError) as err:
        print("HOLD: "+str(err),file=sys.stderr);sys.exit(2)
