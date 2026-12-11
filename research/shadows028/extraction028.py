"""CONVERGENCE-028 — authenticated ZIP-member extraction to exact projector verifier.

Historical HJC-132 ZIP is NOT in the repository. A recovered ZIP must match
its fixed historical digest; a caller-supplied selection manifest must itself
have a separately trusted digest. No automatic guessing from narrative reports.
"""
import hashlib,io,json,sys,zipfile
from pathlib import Path

ZIP_SHA="c0865896f911a4b6595de24d022df0ab0d9473f7e8c949237c132d8964c032bc"
MANIFEST_SHA="fca15a586985e9ea7313a460cc8e2fb68906fb82a3de82f44aa8239cb4c3555c"

class Hold(ValueError):pass

def digest(data):
    return hashlib.sha256(data).hexdigest()

def sha_check(actual,expected,description):
    if (not isinstance(expected,str) or len(expected)!=64 or
        any(c not in "0123456789abcdef" for c in expected)):
        raise Hold("028 missing valid trusted "+description+" SHA-256")
    if actual!=expected:raise Hold("028 "+description+" SHA-256 mismatch")

def read_regular(path,label,ceiling):
    path=Path(path)
    if path.is_symlink() or not path.is_file():
        raise Hold("028 "+label+" missing or symlink")
    if path.stat().st_size>ceiling:
        raise Hold("028 "+label+" too large")
    return path.read_bytes()

def inspect(archive_path,selector_path,selector_pin,
            archive_pin=ZIP_SHA):
    """Returns exact original member bytes as encoded digest, never rewritten.

    Selector schema explicitly identifies a member containing six rational
    projectors in the CONVERGENCE-026 format. The selector is distinct from
    the historical HJC-132 manifest and MUST be separately pinned.
    """
    data=read_regular(archive_path,"historical archive",100_000_000)
    sha_check(digest(data),archive_pin,"historical archive")
    selector_bytes=read_regular(selector_path,"selector",1_000_000)
    sha_check(digest(selector_bytes),selector_pin,"selector")
    try:selector=json.loads(selector_bytes)
    except (ValueError,UnicodeError) as exc:
        raise Hold("028 malformed selection JSON") from exc
    if (type(selector)!=dict or set(selector)!=
        {"schema","member","member_sha256","source_repo","source_commit"} or
        selector["schema"]!="convergence.original-member-selection/1"):
        raise Hold("028 invalid selector schema")
    member=selector["member"]
    if (type(member)!=str or not member or member.startswith("/") or
        "\\" in member or ".." in member.split("/")):
        raise Hold("028 unsafe selected member")
    sha_check(selector["member_sha256"],selector["member_sha256"],"member pin")
    if any(not isinstance(selector[k],str) or not selector[k]
           for k in ("source_repo","source_commit")):
        raise Hold("028 empty source provenance")
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            infos=z.infolist()
            if not infos or len(infos)!=len({i.filename for i in infos}):
                raise Hold("028 empty or duplicate archive members")
            matches=[]
            for info in infos:
                name=info.filename
                if (name.startswith("/") or "\\" in name or
                    ".." in name.split("/") or info.flag_bits&1 or
                    ((info.external_attr>>16)&0o170000)==0o120000):
                    raise Hold("028 unsafe archive entry")
                if info.file_size>20_000_000:
                    raise Hold("028 oversized archive member")
                if name==member:
                    if info.is_dir():raise Hold("028 selected directory")
                    matches.append(z.read(info))
            if len(matches)!=1:raise Hold("028 selected original member absent")
            content=matches[0]
    except (zipfile.BadZipFile,RuntimeError,OSError) as exc:
        raise Hold("028 malformed archive") from exc
    sha_check(digest(content),selector["member_sha256"],"selected member")
    try:
        bundle=json.loads(content)
    except (ValueError,UnicodeError) as exc:
        raise Hold("028 original member is not JSON bundle") from exc
    if (type(bundle)!=dict or
        set(bundle)!={"schema","source","projections"} or
        bundle["schema"]!="convergence.original-projections/1"):
        raise Hold("028 member lacks original projection bundle schema")
    source=bundle["source"]
    if (type(source)!=dict or
        source.get("repository")!=selector["source_repo"] or
        source.get("commit")!=selector["source_commit"] or
        type(source.get("original_artifact_sha256"))!=str or
        len(source["original_artifact_sha256"])!=64 or
        any(c not in "0123456789abcdef" for c in source["original_artifact_sha256"])):
        raise Hold("028 source provenance inconsistent with frozen archive")
    return {"status":"ARCHIVED_MEMBER_BYTES_PINNED","archive_sha256":digest(data),
            "selection_sha256":digest(selector_bytes),
            "member":member,"member_sha256":digest(content),
            "projector_count":len(bundle["projections"]) if type(bundle["projections"])==list else None,
            "joint_rank":"HOLD_UNTIL_026_EXACT_QUALIFICATION",
            "member_bytes":content}

def verify_and_qualify(archive_path,selector_path,selector_pin,
                       archive_pin=ZIP_SHA,required_count=6,
                       dimension=32,individual_rank=29):
    """Exactly validate projectors from bytes already bound to the ZIP digest."""
    from verifier026 import matrix_parse,validate_projection,rank
    inspected=inspect(archive_path,selector_path,selector_pin,archive_pin)
    bundle=json.loads(inspected["member_bytes"])
    matrices=bundle["projections"]
    if type(matrices)!=list or len(matrices)!=required_count:
        raise Hold("028 source projector count mismatch")
    projectors=[]
    for item in matrices:
        p=matrix_parse(item,dimension)
        validate_projection(p,dimension,individual_rank)
        projectors.append(p)
    combined=rank([row for matrix in projectors for row in matrix],dimension)
    inspected.pop("member_bytes")
    inspected.update(status=("HISTORICAL_ARCHIVE_EXACT_JOINT_RANK" if archive_pin==ZIP_SHA else "FIXTURE_EXACT_JOINT_RANK"),
                     joint_rank=combined,
                     common_kernel_dimension=dimension-combined,
                     unique_reconstruction=combined==dimension,
                     original_matrix_count=len(matrices))
    return inspected

def main(argv):
    if len(argv)!=4:
        print("HOLD: archive.zip selector.json trusted-selector-sha256",file=sys.stderr)
        return 2
    try:
        print(json.dumps(verify_and_qualify(argv[1],argv[2],argv[3]),
                         sort_keys=True,indent=2))
        return 0
    except (Hold,OSError,ValueError) as exc:
        print("HOLD: "+str(exc),file=sys.stderr)
        return 2
if __name__=="__main__":sys.exit(main(sys.argv))
