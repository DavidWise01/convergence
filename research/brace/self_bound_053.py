"""SELF-BOUND-053: retained provenance witness (SELF 054).

Offline Ed25519 fixture authorities, SQLite append-only observation chain.
Not evidence of independently controlled custodians or power-loss durability.
Run: python -W error::ResourceWarning -m unittest self_bound_053.py -v
"""
import copy
from contextlib import closing
import hashlib
import json
import os
import sqlite3
import tempfile
import unittest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives import serialization

class Refusal(ValueError):
    pass

def canonical(x):
    return json.dumps(x, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()

def hash_bytes(b):
    return hashlib.sha256(b).hexdigest()

def public(k):
    return k.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex()

def signed(key, payload):
    return {'payload': payload, 'signature': key.sign(canonical(payload)).hex()}

def verify(key_hex, signed_obj):
    if not isinstance(signed_obj, dict) or set(signed_obj) != {'payload','signature'}:
        raise Refusal('signed envelope schema')
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(key_hex)).verify(
            bytes.fromhex(signed_obj['signature']), canonical(signed_obj['payload']))
    except Exception as exc:
        raise Refusal('signature invalid') from exc
    return signed_obj['payload']

def make_genesis(root):
    return signed(root, {'protocol':'SELF-BOUND-053/genesis','identity':'SELF',
                         'root_key':public(root),'epoch':0,'highwater':0,'tip':'GENESIS'})

def make_enrollment(root, domain, witness_key, epoch=1):
    return signed(root, {'protocol':'SELF-BOUND-053/enrollment', 'domain':domain,
                         'key':public(witness_key),'epoch':epoch})

def make_observation(witness_key, domain, tip, highwater, epoch=1, source=None):
    return signed(witness_key, {'protocol':'SELF-BOUND-053/observation',
                                'domain':domain,'identity':'SELF','tip':tip,
                                'highwater':highwater,'epoch':epoch,
                                'source_digest':source or hash_bytes(b'original:SELF')})

class Ledger:
    def __init__(self, filename, genesis, trusted_genesis_digest, enrollments):
        if hash_bytes(canonical(genesis)) != trusted_genesis_digest:
            raise Refusal('genesis pin mismatch')
        gp=genesis.get('payload',{})
        if (set(gp) != {'protocol','identity','root_key','epoch','highwater','tip'} or
            gp['protocol']!='SELF-BOUND-053/genesis' or gp['identity']!='SELF' or
            gp['epoch']!=0 or gp['highwater']!=0 or gp['tip']!='GENESIS'):
            raise Refusal('genesis structure')
        verify(gp['root_key'],genesis)
        self.root=gp['root_key']
        self.genesis_digest=trusted_genesis_digest
        if not isinstance(enrollments, list) or len(enrollments)<2:
            raise Refusal('insufficient enrollment')
        domains=set();keys={};seen_keys=set()
        for envelope in enrollments:
            p=verify(self.root,envelope)
            if (set(p)!={'protocol','domain','key','epoch'} or
                p['protocol']!='SELF-BOUND-053/enrollment' or
                not isinstance(p['domain'],str) or not p['domain'] or
                type(p['epoch']) is not int or p['epoch']<1 or
                p['domain'] in domains or p['key'] in seen_keys):
                raise Refusal('duplicate/invalid enrollment')
            domains.add(p['domain']);seen_keys.add(p['key']);keys[p['domain']]=p
        self.keys=keys
        self.db=sqlite3.connect(filename,timeout=3,isolation_level=None)
        self.db.execute('PRAGMA synchronous=FULL')
        self.db.execute('PRAGMA journal_mode=WAL')
        self.db.execute('CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT NOT NULL)')
        self.db.execute('''CREATE TABLE IF NOT EXISTS observations (
            serial INTEGER PRIMARY KEY, domain TEXT NOT NULL, envelope BLOB NOT NULL,
            predecessor TEXT NOT NULL, record_hash TEXT NOT NULL UNIQUE)''')
        fingerprint=hash_bytes(canonical({'genesis':genesis,'enrollments':sorted(enrollments,key=lambda x:x['payload']['domain'])}))
        prev=self.db.execute("SELECT v FROM meta WHERE k='fingerprint'").fetchone()
        if prev is None:
            if self.db.execute('SELECT COUNT(*) FROM observations').fetchone()[0]:
                raise Refusal('unanchored existing rows')
            self.db.execute('INSERT INTO meta VALUES (?,?)',('fingerprint',fingerprint))
        elif prev[0]!=fingerprint:
            self.db.close()
            raise Refusal('trusted authority registry mismatch')
    def close(self):
        self.db.close()
    def __enter__(self):return self
    def __exit__(self,*_):self.close()
    def _check(self, envelope):
        if not isinstance(envelope,dict) or set(envelope)!={'payload','signature'}:
            raise Refusal('observation envelope')
        p=envelope['payload']
        if not isinstance(p,dict) or set(p)!={'protocol','domain','identity','tip','highwater','epoch','source_digest'}:
            raise Refusal('observation structure')
        domain=p['domain']
        if domain not in self.keys or p['protocol']!='SELF-BOUND-053/observation' or p['identity']!='SELF':
            raise Refusal('unregistered observer')
        if type(p['epoch']) is not int or p['epoch']!=self.keys[domain]['epoch']:
            raise Refusal('wrong signing epoch')
        if type(p['highwater']) is not int or p['highwater']<0 or not isinstance(p['tip'],str) or not p['tip']:
            raise Refusal('invalid highwater or tip')
        if not isinstance(p['source_digest'],str) or len(p['source_digest'])!=64 or any(x not in '0123456789abcdef' for x in p['source_digest']):
            raise Refusal('invalid digest')
        verify(self.keys[domain]['key'],envelope)
        return p
    def inspect(self, retained_tip=None, retained_length=None):
        rows=self.db.execute('SELECT serial,domain,envelope,predecessor,record_hash FROM observations ORDER BY serial').fetchall()
        prev=self.genesis_digest; observations=[]
        for serial,domain,raw,predecessor,record_hash in rows:
            if serial!=len(observations)+1 or predecessor!=prev:
                raise Refusal('missing or forked witness history')
            if hash_bytes(prev.encode()+b'\0'+raw)!=record_hash:
                raise Refusal('tampered retained record')
            try:env=json.loads(raw)
            except (UnicodeError,ValueError) as exc:raise Refusal('invalid retained JSON') from exc
            p=self._check(env)
            if p['domain']!=domain:raise Refusal('domain substitution')
            observations.append(p);prev=record_hash
        if retained_tip is not None and prev!=retained_tip:
            raise Refusal('retained external highwater tip mismatch')
        if retained_length is not None and len(observations)!=retained_length:
            raise Refusal('retained external length mismatch')
        groups={}
        for o in observations:
            groups.setdefault(o['domain'],[]).append(o)
        # Latest per domain; a domain with conflicting statements cannot vote for a winner.
        claims=[v[-1] for _,v in sorted(groups.items())]
        conflict=any(len({canonical(vv) for vv in v})>1 for v in groups.values())
        conflict=conflict or len({canonical({k:c[k] for k in ('tip','highwater','epoch','source_digest')}) for c in claims})>1
        decision='HOLD_CONFLICT' if conflict else ('MATCHED' if len(claims)>=2 else 'HOLD_INSUFFICIENT')
        return {'decision':decision,'length':len(observations),'tip':prev,'claims':claims,
                'all_observations':observations,'external_finality':'HOLD'}
    def append(self, envelope):
        self._check(envelope)
        raw=canonical(envelope)
        self.db.execute('BEGIN IMMEDIATE')
        try:
            state=self.inspect()
            if raw in self._stored_envelopes():
                raise Refusal('duplicate witness receipt')
            prev=state['tip']; rec=hash_bytes(prev.encode()+b'\0'+raw)
            self.db.execute('INSERT INTO observations VALUES(?,?,?,?,?)',
                            (state['length']+1,envelope['payload']['domain'],raw,prev,rec))
            self.db.execute('COMMIT')
        except BaseException:
            self.db.execute('ROLLBACK')
            raise
        return self.inspect()
    def _stored_envelopes(self):
        return [bytes(row[0]) for row in self.db.execute('SELECT envelope FROM observations')]

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.path=os.path.join(self.tmp.name,'witness.db')
        self.root=Ed25519PrivateKey.generate();self.a=Ed25519PrivateKey.generate();self.b=Ed25519PrivateKey.generate()
        self.g=make_genesis(self.root);self.pin=hash_bytes(canonical(self.g))
        self.enrollments=[make_enrollment(self.root,'A',self.a),make_enrollment(self.root,'B',self.b)]
        self.one=make_observation(self.a,'A','T1',1)
        self.two=make_observation(self.b,'B','T1',1)
    def tearDown(self):self.tmp.cleanup()
    def open(self,**kw):
        return Ledger(self.path,kw.get('genesis',self.g),kw.get('pin',self.pin),kw.get('enrollments',self.enrollments))
    def test_match_two_domains(self):
        with self.open() as l:
            l.append(self.one);self.assertEqual(l.append(self.two)['decision'],'MATCHED')
    def test_append_only_reopen(self):
        with self.open() as l:
            l.append(self.one);s=l.append(self.two)
        with self.open() as l:self.assertEqual((l.inspect()['tip'],l.inspect()['length']),(s['tip'],2))
    def test_conflicting_domains_persist(self):
        with self.open() as l:
            l.append(self.one);l.append(make_observation(self.b,'B','FORK',1))
        with self.open() as l:self.assertEqual((l.inspect()['decision'],len(l.inspect()['all_observations'])),('HOLD_CONFLICT',2))
    def test_same_domain_equivocation_persists(self):
        with self.open() as l:
            l.append(self.one);l.append(make_observation(self.a,'A','OTHER',1));l.append(self.two)
            self.assertEqual(l.inspect()['decision'],'HOLD_CONFLICT')
    def test_duplicate_rejected_no_mutation(self):
        with self.open() as l:
            l.append(self.one);before=l.inspect()
            with self.assertRaises(Refusal):l.append(self.one)
            self.assertEqual(l.inspect(),before)
    def test_forged_signature(self):
        bad=copy.deepcopy(self.one);bad['signature']=self.two['signature']
        with self.open() as l:
            with self.assertRaises(Refusal):l.append(bad)
            self.assertEqual(l.inspect()['length'],0)
    def test_wrong_genesis_pin(self):
        with self.assertRaises(Refusal):self.open(pin='0'*64)
    def test_forged_genesis(self):
        bad=copy.deepcopy(self.g);bad['signature']='00'
        with self.assertRaises(Refusal):self.open(genesis=bad,pin=hash_bytes(canonical(bad)))
    def test_changed_registry_rejected(self):
        with self.open() as l:l.append(self.one)
        other=[self.enrollments[0],make_enrollment(self.root,'B',Ed25519PrivateKey.generate())]
        with self.assertRaises(Refusal):self.open(enrollments=other)
    def test_duplicate_enrollment_domain(self):
        with self.assertRaises(Refusal):self.open(enrollments=[self.enrollments[0],self.enrollments[0]])
    def test_duplicate_enrollment_key(self):
        dup=make_enrollment(self.root,'B',self.a)
        with self.assertRaises(Refusal):self.open(enrollments=[self.enrollments[0],dup])
    def test_wrong_epoch(self):
        bad=make_observation(self.a,'A','T1',1,epoch=2)
        with self.open() as l:
            with self.assertRaises(Refusal):l.append(bad)
    def test_bad_record_chain(self):
        with self.open() as l:l.append(self.one)
        with closing(sqlite3.connect(self.path)) as conn:conn.execute('UPDATE observations SET predecessor=? WHERE serial=1',('x',));conn.commit()
        with self.open() as l:
            with self.assertRaises(Refusal):l.inspect()
    def test_modified_retained_signature(self):
        with self.open() as l:l.append(self.one)
        with closing(sqlite3.connect(self.path)) as conn:conn.execute('UPDATE observations SET envelope=? WHERE serial=1',(b'{}',));conn.commit()
        with self.open() as l:
            with self.assertRaises(Refusal):l.inspect()
    def test_external_pin_detects_truncation(self):
        with self.open() as l:
            l.append(self.one);s=l.append(self.two)
        with closing(sqlite3.connect(self.path)) as conn:conn.execute('DELETE FROM observations WHERE serial=2');conn.commit()
        with self.open() as l:
            with self.assertRaises(Refusal):l.inspect(retained_tip=s['tip'],retained_length=2)
    def test_external_pin_detects_rollback_to_genesis(self):
        with self.open() as l:s=l.append(self.one)
        with closing(sqlite3.connect(self.path)) as conn:conn.execute('DELETE FROM observations');conn.commit()
        with self.open() as l:
            with self.assertRaises(Refusal):l.inspect(retained_tip=s['tip'],retained_length=1)
    def test_empty_unqualified(self):
        with self.open() as l:self.assertEqual(l.inspect()['decision'],'HOLD_INSUFFICIENT')
    def test_single_unqualified(self):
        with self.open() as l:self.assertEqual(l.append(self.one)['decision'],'HOLD_INSUFFICIENT')
    def test_highwater_conflict(self):
        with self.open() as l:
            l.append(self.one)
            self.assertEqual(l.append(make_observation(self.b,'B','T1',2))['decision'],'HOLD_CONFLICT')
    def test_invalid_digest(self):
        bad=make_observation(self.a,'A','T1',1,source='nothex')
        with self.open() as l:
            with self.assertRaises(Refusal):l.append(bad)

if __name__=='__main__':unittest.main()