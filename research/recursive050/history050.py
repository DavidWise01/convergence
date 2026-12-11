"""CONVERGENCE-050 — full-history original-source custody reverification.

Read-only: re-open every original 047/048 source, signed custodian enrollment,
049 acknowledgment, and remote publication; compare against every retained 049
verdict and chain link. Nothing can promote independence or deploy changes.
"""
import json
from pathlib import Path
from compare043 import canonical,hashbytes,digest
from enrollment037 import read_pinned,Hold as ReadHold
from provenance048 import verify as verify048,Hold as Hold048
from custodian049 import qualify as verify049,Intake,Hold as Hold049,GENESIS as GENESIS049

DOMAIN="convergence.full-historical-reverification/050"
CATALOG="convergence.original-source-catalog/050"
class Hold(ValueError):pass

UPSTREAM_FIELDS={
    "source_path","source_sha","source_admin_pub","source_admin_sha","source_witness_pub",
    "high_path","high_sha","high_admin_pub","high_admin_sha","high_witness_pub",
    "highwater_proof","highwater_predecessor",
    "admission_path","admission_sha",
    "provenance_path","provenance_sha","provenance_pub","provenance_pub_sha",
    "expected_local_tip","nonce","url_a","host_a","url_b","host_b"}
CUSTODY_FIELDS={
    "source048_file","source048_sha","enroll_file","enroll_sha",
    "custodian_id","authority","public_pin","ack_file","ack_sha",
    "ordinal","nonce","expected_previous","url_a","host_a","url_b","host_b"}

def pinned_catalog(path,expected):
    try:raw=read_pinned(path,expected,"050 original-source catalog",300000)
    except (ReadHold,OSError) as exc:raise Hold("050 pinned historical catalog missing or changed") from exc
    try:doc=json.loads(raw)
    except (ValueError,UnicodeError) as exc:raise Hold("050 historical catalog malformed") from exc
    if (type(doc)!=dict or canonical(doc)!=raw or set(doc)!={"schema","entries"} or
        doc["schema"]!=CATALOG or type(doc["entries"])!=list or
        not 1<=len(doc["entries"])<=128):
        raise Hold("050 historical catalog schema or capacity invalid")
    for i,entry in enumerate(doc["entries"],1):
        if (type(entry)!=dict or set(entry)!={"ordinal","upstream048","custodian049"} or
            type(entry["ordinal"])!=int or entry["ordinal"]!=i or
            type(entry["upstream048"])!=dict or
            set(entry["upstream048"])!=UPSTREAM_FIELDS or
            type(entry["custodian049"])!=dict or
            set(entry["custodian049"])!=CUSTODY_FIELDS):
            raise Hold("050 missing original or conflicting history index")
    return doc

def audit_full(archive_path,expected_tip,catalog_path,catalog_sha,
               custodian_key_pin,source_admin_pin,high_admin_pin,provenance_key_pin,
               loopback_test=False):
    """Never issue a verdict without exact re-verification of every ancestor."""
    if len({source_admin_pin,high_admin_pin,provenance_key_pin,custodian_key_pin})!=4:
        raise Hold("050 administrator/custodian pins not distinct")
    catalog=pinned_catalog(catalog_path,catalog_sha)
    # A caller-supplied trusted tip is mandatory. It cannot be silently
    # replaced with the registry's current tip.
    try:
        with Intake(archive_path,custodian_key_pin) as retained:
            history=retained.audit(expected_tip)
            rows=retained.db.execute(
                "SELECT ordinal,nonce,previous,body,commitment FROM records ORDER BY ordinal").fetchall()
    except (Hold049,OSError) as exc:
        raise Hold("050 retained highwater chain invalid") from exc
    if history["count"]!=len(catalog["entries"]) or history["count"]!=len(rows):
        raise Hold("050 missing or unlisted historical original")
    previous=GENESIS049
    outputs=[]
    for i,(entry,row) in enumerate(zip(catalog["entries"],rows),1):
        ordinal,nonce,stored_previous,raw,stored_commitment=row
        upstream=dict(entry["upstream048"])
        custody=dict(entry["custodian049"])
        if (ordinal!=i or stored_previous!=previous or custody["ordinal"]!=i or
            custody["nonce"]!=nonce or custody["expected_previous"]!=previous):
            raise Hold("050 competing ancestry, ordinal or nonce")
        if (upstream["source_admin_sha"]!=source_admin_pin or
            upstream["high_admin_sha"]!=high_admin_pin or
            upstream["provenance_pub_sha"]!=provenance_key_pin or
            custody["public_pin"]!=custodian_key_pin):
            raise Hold("050 supplied historical trust anchor substituted")
        # Do not allow the manifest to bypass transport requirements.
        upstream["loopback_test"]=loopback_test
        custody["loopback_test"]=loopback_test
        try:
            original048=verify048(**upstream)
            original049=verify049(**custody)
        except (Hold048,Hold049,TypeError,KeyError,ValueError) as exc:
            raise Hold("050 original history qualification failed at ordinal "+str(i)+": "+str(exc)) from exc
        if original048["external_finality"]!="HOLD" or original049["external_finality"]!="HOLD":
            raise Hold("050 unsupported external finality")
        # Crucial: 049's source reference must be the exact requalified 048
        # bytes, not merely an already accepted 049 or 048 status.
        raw048=canonical(original048)
        if (hashbytes(raw048)!=custody["source048_sha"] or
            custody["source048_file"] is None):
            raise Hold("050 original 048 lineage does not bind custodian evidence")
        if canonical(original049)!=raw:
            raise Hold("050 retained verdict differs from complete original readback")
        if hashbytes(raw+previous.encode())!=stored_commitment:
            raise Hold("050 retained highwater mutation")
        outputs.append({"ordinal":i,"nonce":nonce,
                        "verified_048_sha":hashbytes(raw048),
                        "signed_049_sha":custody["ack_sha"],
                        "retained_commitment":stored_commitment,
                        "originals_verified":True})
        previous=stored_commitment
    if previous!=expected_tip:raise Hold("050 final historical highwater mismatch")
    result={"domain":DOMAIN,"status":"ALL_PINNED_ORIGINALS_REVERIFIED",
            "count":len(outputs),"tip":previous,"catalog_sha":catalog_sha,
            "records":outputs,"administrative_independence":"UNVERIFIED",
            "external_finality":"HOLD","deployment":"HOLD"}
    return {**result,"audit_sha":digest(result)}
