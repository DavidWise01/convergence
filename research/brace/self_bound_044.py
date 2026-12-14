"""SELF-BOUND-044: signed genesis/highwater and bounded read-only HTTP source.

Only local HTTP fixture endpoints are used in tests. External custody is NOT established.
Run: python -W error::ResourceWarning -m unittest /mnt/data/self_bound_044.py -v
"""
import copy
import hashlib
import http.server
import json
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives import serialization

class Rejected(ValueError):
    pass

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()

def hex_sha(data):
    return hashlib.sha256(data).hexdigest()

def public_hex(key):
    return key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex()

def signed(payload, key):
    return {'payload': payload, 'signature': key.sign(canonical(payload)).hex()}

def signature_check(record, key_hex):
    if not isinstance(record, dict) or set(record) != {'payload', 'signature'}:
        raise Rejected('signature record schema')
    try:
        key = Ed25519PublicKey.from_public_bytes(bytes.fromhex(key_hex))
        key.verify(bytes.fromhex(record['signature']), canonical(record['payload']))
    except (ValueError, TypeError, AttributeError) as exc:
        raise Rejected('invalid signature encoding') from exc
    except Exception as exc:
        raise Rejected('invalid signature') from exc
    return record['payload']

def verify(genesis, checkpoint, issuer_keys, expected_genesis_digest, pinned_endpoints,
           min_origins=2, max_bytes=4096):
    if type(min_origins) is not int or min_origins < 2 or type(max_bytes) is not int or not 0 < max_bytes <= 1_048_576:
        raise Rejected('invalid limits')
    if not isinstance(issuer_keys, dict) or not isinstance(pinned_endpoints, list):
        raise Rejected('invalid trust inputs')
    if not isinstance(expected_genesis_digest, str) or len(expected_genesis_digest) != 64:
        raise Rejected('invalid genesis anchor')
    if not isinstance(genesis,dict) or not isinstance(checkpoint,dict):
        raise Rejected('missing signed records')
    genesis_payload = genesis.get('payload')
    if not isinstance(genesis_payload, dict) or set(genesis_payload) != {'protocol','identity','issuer_id','origin_sha256'}:
        raise Rejected('genesis schema')
    if genesis_payload['protocol'] != 'SELF-BOUND-044/1':
        raise Rejected('protocol')
    issuer_id = genesis_payload['issuer_id']
    if issuer_id not in issuer_keys: raise Rejected('unenrolled issuer')
    signature_check(genesis, issuer_keys[issuer_id])
    if hex_sha(canonical(genesis_payload)) != expected_genesis_digest:
        raise Rejected('genesis anchor mismatch')
    cp = signature_check(checkpoint, issuer_keys[issuer_id])
    if not isinstance(cp, dict) or set(cp) != {'protocol','identity','issuer_id','genesis_digest','ordinal','tip','source_sha256'}:
        raise Rejected('checkpoint schema')
    if (cp['protocol'] != 'SELF-BOUND-044-CHECKPOINT/1' or cp['identity'] != genesis_payload['identity']
            or cp['issuer_id'] != issuer_id or cp['genesis_digest'] != expected_genesis_digest
            or type(cp['ordinal']) is not int or cp['ordinal'] < 0
            or not isinstance(cp['tip'],str) or not cp['tip']):
        raise Rejected('invalid highwater binding')
    if cp['source_sha256'] != genesis_payload['origin_sha256']:
        raise Rejected('source identity mismatch')
    seen = set(); origins = set(); observations = []
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None
    opener = urllib.request.build_opener(NoRedirect)
    for pin in pinned_endpoints:
        if not isinstance(pin,dict) or set(pin) != {'domain','url'}:
            raise Rejected('endpoint schema')
        domain, url = pin['domain'],pin['url']
        if not isinstance(domain,str) or not domain or not isinstance(url,str):
            raise Rejected('endpoint type')
        parsed = urllib.parse.urlsplit(url)
        if (parsed.scheme not in ('http','https') or not parsed.hostname
                or parsed.username is not None or parsed.password is not None or parsed.fragment):
            raise Rejected('unsafe URL')
        origin = (parsed.scheme,parsed.hostname.lower(), parsed.port or (443 if parsed.scheme == 'https' else 80))
        if domain in seen or origin in origins:
            raise Rejected('duplicate witness')
        seen.add(domain);origins.add(origin)
        try:
            with opener.open(urllib.request.Request(url, method='GET'),timeout=3) as res:
                if res.status != 200 or res.geturl() != url: raise Rejected('redirect or status')
                raw = res.read(max_bytes+1)
        except (OSError,urllib.error.URLError) as exc:
            raise Rejected('fetch unavailable') from exc
        if len(raw) > max_bytes: raise Rejected('oversized data')
        if hex_sha(raw) != cp['source_sha256']:
            raise Rejected('fetched bytes mismatch')
        observations.append({'domain':domain,'url':url,'digest':hex_sha(raw),'bytes':len(raw)})
    if len(seen) < min_origins: raise Rejected('insufficient origins')
    return {'status':'BOUNDED_CONTENT_AND_SIGNATURE_MATCH','ordinal':cp['ordinal'],
            'tip':cp['tip'],'origins':len(seen),
            'independent_custody':'UNVERIFIED','observations':observations}

class SourceHandler(http.server.BaseHTTPRequestHandler):
    content = b'genesis:SELF|highwater:9|tip:9f'
    def do_GET(self):
        if self.path != '/origin': self.send_error(404);return
        self.send_response(200)
        self.end_headers()
        self.wfile.write(self.content)
    def log_message(self,*args):pass

class Qualification(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.servers=[]
        for i in range(2):
            handler=type('Source'+str(i),(SourceHandler,),{})
            server=http.server.ThreadingHTTPServer(('127.0.0.1',0),handler)
            thread=threading.Thread(target=server.serve_forever,daemon=True)
            thread.start()
            cls.servers.append((server,thread,handler))
    @classmethod
    def tearDownClass(cls):
        for server,thread,_ in cls.servers:
            server.shutdown();thread.join(timeout=5);server.server_close()
    def setUp(self):
        self.raw=b'genesis:SELF|highwater:9|tip:9f'
        for _,_,handler in self.servers: handler.content=self.raw
        self.issuer=Ed25519PrivateKey.generate()
        self.keys={'root':public_hex(self.issuer)}
        self.genesis_payload={'protocol':'SELF-BOUND-044/1','identity':'SELF','issuer_id':'root','origin_sha256':hex_sha(self.raw)}
        self.genesis=signed(self.genesis_payload,self.issuer)
        self.anchor=hex_sha(canonical(self.genesis_payload))
        self.checkpoint_payload={'protocol':'SELF-BOUND-044-CHECKPOINT/1','identity':'SELF','issuer_id':'root',
            'genesis_digest':self.anchor,'ordinal':9,'tip':'9f','source_sha256':hex_sha(self.raw)}
        self.checkpoint=signed(self.checkpoint_payload,self.issuer)
        self.pins=[{'domain':chr(65+i),'url':f'http://127.0.0.1:{server.server_port}/origin'}
                   for i,(server,_,_) in enumerate(self.servers)]
    def check(self,**kw):
        return verify(kw.get('genesis',self.genesis),kw.get('checkpoint',self.checkpoint),
            kw.get('keys',self.keys),kw.get('anchor',self.anchor),kw.get('pins',self.pins),
            kw.get('min_origins',2),kw.get('max_bytes',4096))
    def test_retrieve_two_origins(self): self.assertEqual(self.check()['origins'],2)
    def test_highwater(self):self.assertEqual(self.check()['ordinal'],9)
    def test_json_roundtrip(self):self.assertEqual(self.check(genesis=json.loads(canonical(self.genesis)),checkpoint=json.loads(canonical(self.checkpoint)))['tip'],'9f')
    def test_substituted_issuer(self):
        with self.assertRaises(Rejected):self.check(keys={'root':public_hex(Ed25519PrivateKey.generate())})
    def test_unknown_issuer(self):
        with self.assertRaises(Rejected):self.check(keys={})
    def test_wrong_genesis_anchor(self):
        with self.assertRaises(Rejected):self.check(anchor='0'*64)
    def test_tampered_genesis(self):
        obj=copy.deepcopy(self.genesis);obj['payload']['identity']='NEW'
        with self.assertRaises(Rejected):self.check(genesis=obj)
    def test_wrong_highwater_binding(self):
        obj=copy.deepcopy(self.checkpoint);obj['payload']['ordinal']=10
        with self.assertRaises(Rejected):self.check(checkpoint=obj)
    def test_tampered_checkpoint_signature(self):
        obj=copy.deepcopy(self.checkpoint);obj['signature']='00'
        with self.assertRaises(Rejected):self.check(checkpoint=obj)
    def test_changed_source(self):
        self.servers[1][2].content=b'forked original'
        with self.assertRaises(Rejected):self.check()
    def test_duplicate_domain(self):
        pins=[self.pins[0],{'domain':'A','url':self.pins[1]['url']}]
        with self.assertRaises(Rejected):self.check(pins=pins)
    def test_duplicate_origin(self):
        pins=[self.pins[0],{'domain':'B','url':self.pins[0]['url']}]
        with self.assertRaises(Rejected):self.check(pins=pins)
    def test_insufficient_origins(self):
        with self.assertRaises(Rejected):self.check(pins=self.pins[:1])
    def test_oversized_content(self):
        with self.assertRaises(Rejected):self.check(max_bytes=4)
    def test_missing_source(self):
        pins=[self.pins[0],{'domain':'B','url':self.pins[1]['url']+'missing'}]
        with self.assertRaises(Rejected):self.check(pins=pins)
    def test_untrusted_scheme(self):
        pins=[self.pins[0],{'domain':'B','url':'file:///tmp/ledger'}]
        with self.assertRaises(Rejected):self.check(pins=pins)

if __name__=='__main__':unittest.main()