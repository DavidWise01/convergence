"""SELF-BOUND-049 federated read-only signed checkpoint verifier.

Two independently pinned URLs and key identities are verified against a trusted
source digest. Separate endpoints are NOT evidence of independent governance.
Run: python -W error::ResourceWarning -m unittest self_bound_049.py -v
"""
import copy
import hashlib
import http.server
import json
import threading
import unittest
import urllib.parse
import urllib.request
import urllib.error
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives import serialization

class Refusal(ValueError):
    pass

def canon(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def pub(key):
    return key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex()

def signed_checkpoint(key, identity, tip, highwater, epoch, source_digest):
    payload = {'protocol':'SELF-BOUND-049/1', 'identity':identity, 'tip':tip,
               'highwater':highwater, 'epoch':epoch, 'source_digest':source_digest}
    return {'payload':payload, 'signature':key.sign(canon(payload)).hex()}

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **kw):
        return None

def fetch_bundle(url, limit, timeout):
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username or parsed.password or parsed.fragment:
        raise Refusal('invalid endpoint')
    opener = urllib.request.build_opener(NoRedirect)
    try:
        with opener.open(urllib.request.Request(url, method='GET'), timeout=timeout) as response:
            if response.status != 200 or response.geturl() != url:
                raise Refusal('invalid HTTP response')
            raw=response.read(limit + 1)
    except (OSError, urllib.error.URLError) as e:
        raise Refusal('fetch failed') from e
    if len(raw) > limit:
        raise Refusal('oversized response')
    try:
        return json.loads(raw)
    except (UnicodeError, ValueError) as e:
        raise Refusal('invalid JSON') from e

def verify_federation(pins, trusted_source_digest, trusted_anchor,
                      min_domains=2, limit=4096, timeout=2):
    """Observe signed bundles; never change local accepted state."""
    if not isinstance(pins, list) or len(pins) < min_domains or min_domains < 2:
        raise Refusal('insufficient pinned sources')
    if not isinstance(trusted_source_digest, str) or len(trusted_source_digest) != 64 or any(c not in '0123456789abcdef' for c in trusted_source_digest):
        raise Refusal('bad source digest')
    if type(limit) is not int or not 0 < limit <= 65536:
        raise Refusal('invalid bound')
    if not isinstance(trusted_anchor, dict) or set(trusted_anchor) != {'identity', 'tip', 'highwater', 'epoch'}:
        raise Refusal('anchor schema')
    seen_domains=set(); seen_origins=set(); claims=[]
    for pin in pins:
        if not isinstance(pin, dict) or set(pin) != {'domain', 'url', 'public_key'}:
            raise Refusal('pin schema')
        domain,url,pk=pin['domain'],pin['url'],pin['public_key']
        if not isinstance(domain,str) or not domain or not isinstance(url,str) or not isinstance(pk,str):
            raise Refusal('pin values')
        parsed=urllib.parse.urlsplit(url)
        if parsed.scheme not in ('http','https') or not parsed.hostname or parsed.username or parsed.password or parsed.fragment:
            raise Refusal('invalid endpoint')
        origin=(parsed.scheme,parsed.hostname.lower(),parsed.port or (443 if parsed.scheme=='https' else 80))
        if domain in seen_domains or origin in seen_origins:
            raise Refusal('duplicate domain or origin')
        seen_domains.add(domain);seen_origins.add(origin)
        record=fetch_bundle(url,limit,timeout)
        if not isinstance(record,dict) or set(record) != {'payload','signature'}:
            raise Refusal('record schema')
        payload=record['payload']
        if not isinstance(payload,dict) or set(payload) != {'protocol','identity','tip','highwater','epoch','source_digest'}:
            raise Refusal('payload schema')
        if payload['protocol'] != 'SELF-BOUND-049/1' or type(payload['highwater']) is not int or type(payload['epoch']) is not int or payload['highwater']<0 or payload['epoch']<0:
            raise Refusal('invalid checkpoint')
        try:
            Ed25519PublicKey.from_public_bytes(bytes.fromhex(pk)).verify(bytes.fromhex(record['signature']),canon(payload))
        except Exception as e:
            raise Refusal('bad witness signature') from e
        if payload['source_digest'] != trusted_source_digest:
            raise Refusal('original source digest mismatch')
        claims.append({'domain':domain,'origin':origin,'checkpoint':payload,'receipt_digest':sha(canon(record))})
    if len(claims)<min_domains:
        raise Refusal('insufficient witnessed sources')
    distinct={canon(c['checkpoint']) for c in claims}
    if len(distinct)>1:
        return {'decision':'HOLD_CONFLICT','claims':claims,'external_finality':'HOLD'}
    sole=claims[0]['checkpoint']
    if any(sole[k]!=trusted_anchor[k] for k in ('identity','tip','highwater','epoch')):
        return {'decision':'HOLD_ANCHOR','claims':claims,'external_finality':'HOLD'}
    return {'decision':'MATCHED_SIGNED_CHECKPOINTS','claims':claims,
            'independence':'NOT ESTABLISHED','external_finality':'HOLD'}

class Handler(http.server.BaseHTTPRequestHandler):
    body=b''
    def do_GET(self):
        if self.path!='/checkpoint':
            self.send_error(404);return
        self.send_response(200)
        self.send_header('Content-Type','application/json')
        self.end_headers()
        self.wfile.write(self.body)
    def log_message(self,*args):pass

class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.servers=[]
        for i in range(2):
            handler=type('Handler'+str(i),(Handler,),{})
            srv=http.server.ThreadingHTTPServer(('127.0.0.1',0),handler)
            th=threading.Thread(target=srv.serve_forever,daemon=True)
            th.start();cls.servers.append((srv,th,handler))
    @classmethod
    def tearDownClass(cls):
        for srv,th,_ in cls.servers:
            srv.shutdown();th.join();srv.server_close()
    def setUp(self):
        self.keys=[Ed25519PrivateKey.generate(),Ed25519PrivateKey.generate()]
        self.source=sha(b'original synthetic genesis bytes')
        self.anchor={'identity':'SELF','tip':'tip-7','highwater':7,'epoch':3}
        self.pins=[]
        for i,(srv,_,handler) in enumerate(self.servers):
            self.pins.append({'domain':f'domain-{i}','url':f'http://127.0.0.1:{srv.server_port}/checkpoint', 'public_key':pub(self.keys[i])})
            handler.body=canon(signed_checkpoint(self.keys[i],source_digest=self.source,**self.anchor))
    def runv(self, **kw):
        return verify_federation(kw.get('pins',self.pins),kw.get('source',self.source),kw.get('anchor',self.anchor),limit=kw.get('limit',4096))
    def test_valid_two_sources(self):self.assertEqual(self.runv()['decision'],'MATCHED_SIGNED_CHECKPOINTS')
    def test_original_inputs_unchanged(self):
        old=copy.deepcopy(self.pins);self.runv();self.assertEqual(self.pins,old)
    def test_distinct_origin_but_not_independent_custody(self):self.assertEqual(self.runv()['independence'],'NOT ESTABLISHED')
    def test_source_digest_mismatch(self):
        with self.assertRaises(Refusal):self.runv(source='0'*64)
    def test_conflicting_highwater_hold(self):
        self.servers[1][2].body=canon(signed_checkpoint(self.keys[1],'SELF','tip-8',8,3,self.source))
        result=self.runv();self.assertEqual(result['decision'],'HOLD_CONFLICT');self.assertEqual(len(result['claims']),2)
    def test_conflicting_tip_hold(self):
        self.servers[1][2].body=canon(signed_checkpoint(self.keys[1],'SELF','other',7,3,self.source))
        self.assertEqual(self.runv()['decision'],'HOLD_CONFLICT')
    def test_stale_external_anchor_hold(self):
        self.assertEqual(self.runv(anchor={**self.anchor,'tip':'stale'})['decision'],'HOLD_ANCHOR')
    def test_forged_signature(self):
        r=signed_checkpoint(self.keys[1],source_digest=self.source,**self.anchor);r['signature']='00'
        self.servers[1][2].body=canon(r)
        with self.assertRaises(Refusal):self.runv()
    def test_substituted_pin_key(self):
        pins=copy.deepcopy(self.pins);pins[1]['public_key']=pub(self.keys[0])
        with self.assertRaises(Refusal):self.runv(pins=pins)
    def test_duplicate_domain(self):
        pins=copy.deepcopy(self.pins);pins[1]['domain']=pins[0]['domain']
        with self.assertRaises(Refusal):self.runv(pins=pins)
    def test_duplicate_origin(self):
        pins=copy.deepcopy(self.pins);pins[1]['url']=pins[0]['url']
        with self.assertRaises(Refusal):self.runv(pins=pins)
    def test_missing_endpoint(self):
        with self.assertRaises(Refusal):self.runv(pins=self.pins[:1])
    def test_invalid_scheme(self):
        pins=copy.deepcopy(self.pins);pins[1]['url']='file:///etc/passwd'
        with self.assertRaises(Refusal):self.runv(pins=pins)
    def test_size_ceiling(self):
        with self.assertRaises(Refusal):self.runv(limit=3)
    def test_non_json_response(self):
        self.servers[1][2].body=b'{invalid'
        with self.assertRaises(Refusal):self.runv()
    def test_checkpoints_portable(self):
        self.assertEqual(self.runv(pins=json.loads(json.dumps(self.pins)))['decision'],'MATCHED_SIGNED_CHECKPOINTS')

if __name__=='__main__':unittest.main()