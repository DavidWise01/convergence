"""SELF-BOUND-050: fetched original bytes plus signed checkpoint comparison.
Not proof of independent organizational custody or physical durability.
Run: python -W error::ResourceWarning -m unittest /mnt/data/self_bound_050.py -v
"""
import hashlib, http.server, json, threading, unittest, urllib.parse, urllib.request, urllib.error
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives import serialization

class Refusal(ValueError): pass

def canon(x): return json.dumps(x, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
def sha(b): return hashlib.sha256(b).hexdigest()
def pub(k): return k.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex()
def sign_checkpoint(key, identity, tip, highwater, epoch, source_digest):
    p=dict(protocol='SELF-BOUND-050/1', identity=identity, tip=tip, highwater=highwater, epoch=epoch, source_digest=source_digest)
    return dict(payload=p, signature=key.sign(canon(p)).hex())

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*a,**kw): return None

def pinned_get(url, max_bytes, timeout):
    parts=urllib.parse.urlsplit(url)
    if (parts.scheme not in ('http','https') or not parts.hostname or parts.username or parts.password or parts.fragment):
        raise Refusal('invalid pinned URL')
    origin=(parts.scheme,parts.hostname.lower(),parts.port or (443 if parts.scheme=='https' else 80))
    try:
        with urllib.request.build_opener(NoRedirect).open(urllib.request.Request(url,method='GET'),timeout=timeout) as response:
            if response.status != 200 or response.geturl()!=url: raise Refusal('bad HTTP response')
            data=response.read(max_bytes+1)
    except (OSError,urllib.error.URLError) as exc: raise Refusal('fetch failed') from exc
    if len(data)>max_bytes: raise Refusal('oversized body')
    return origin,data

def probe(pins, expected_digest, expected_anchor, source_limit=8192, checkpoint_limit=4096, timeout=2):
    if not isinstance(pins,list) or len(pins)<2: raise Refusal('insufficient pins')
    if not isinstance(expected_digest,str) or len(expected_digest)!=64 or any(c not in '0123456789abcdef' for c in expected_digest): raise Refusal('digest shape')
    if not isinstance(expected_anchor,dict) or set(expected_anchor)!={'identity','tip','highwater','epoch'}: raise Refusal('anchor shape')
    if any(type(expected_anchor[k]) is not int for k in ('highwater','epoch')): raise Refusal('anchor number')
    if any(type(n) is not int or not 0<n<=1048576 for n in (source_limit,checkpoint_limit)): raise Refusal('invalid limit')
    names=set();origins=set();observations=[]
    for pin in pins:
        if not isinstance(pin,dict) or set(pin)!={'domain','source_url','checkpoint_url','public_key'}: raise Refusal('pin shape')
        domain=pin['domain']
        if not isinstance(domain,str) or not domain or domain in names: raise Refusal('duplicate domain')
        names.add(domain)
        origin,source=pinned_get(pin['source_url'],source_limit,timeout)
        cp_origin,raw=pinned_get(pin['checkpoint_url'],checkpoint_limit,timeout)
        if origin != cp_origin or origin in origins: raise Refusal('duplicate/misaligned origin')
        origins.add(origin)
        source_digest=sha(source)
        if source_digest != expected_digest: raise Refusal('original bytes mismatch')
        try: checkpoint=json.loads(raw)
        except (UnicodeError,ValueError) as exc: raise Refusal('invalid checkpoint JSON') from exc
        if not isinstance(checkpoint,dict) or set(checkpoint)!={'payload','signature'}: raise Refusal('checkpoint shape')
        p=checkpoint['payload']
        if not isinstance(p,dict) or set(p)!={'protocol','identity','tip','highwater','epoch','source_digest'}: raise Refusal('payload shape')
        if p['protocol']!='SELF-BOUND-050/1' or type(p['highwater']) is not int or type(p['epoch']) is not int or min(p['highwater'],p['epoch'])<0: raise Refusal('checkpoint values')
        try: Ed25519PublicKey.from_public_bytes(bytes.fromhex(pin['public_key'])).verify(bytes.fromhex(checkpoint['signature']),canon(p))
        except Exception as exc: raise Refusal('invalid checkpoint signature') from exc
        if p['source_digest'] != source_digest: raise Refusal('signed source mismatch')
        observations.append(dict(domain=domain,origin=origin,source_sha256=source_digest,checkpoint=p,signature_digest=sha(canon(checkpoint))))
    if len({canon(x['checkpoint']) for x in observations})>1:
        return dict(decision='HOLD_CONFLICT',observations=observations,external_finality='HOLD')
    checkpoint=observations[0]['checkpoint']
    if any(checkpoint[k]!=expected_anchor[k] for k in expected_anchor):
        return dict(decision='HOLD_ANCHOR',observations=observations,external_finality='HOLD')
    return dict(decision='MATCHED_ORIGINAL_AND_CHECKPOINT',observations=observations,independent_ownership='UNVERIFIED',external_finality='HOLD')

class Handler(http.server.BaseHTTPRequestHandler):
    source=b'';checkpoint=b''
    def do_GET(self):
        body=self.source if self.path=='/original' else self.checkpoint if self.path=='/checkpoint' else None
        if body is None: self.send_error(404);return
        self.send_response(200);self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
    def log_message(self,*args): pass

class Qualification(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.servers=[]
        for i in range(2):
            handler=type('TestHandler'+str(i),(Handler,),{})
            server=http.server.ThreadingHTTPServer(('127.0.0.1',0),handler)
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            cls.servers.append((server,thread,handler))
    @classmethod
    def tearDownClass(cls):
        for server,thread,_ in cls.servers: server.shutdown();thread.join();server.server_close()
    def setUp(self):
        self.source=b'GENESIS:SELF|HIGHWATER:7|ORIGINAL BYTES'
        self.digest=sha(self.source)
        self.anchor={'identity':'SELF','tip':'tip-7','highwater':7,'epoch':3}
        self.keys=[Ed25519PrivateKey.generate() for _ in self.servers]
        self.pins=[]
        for i,(server,_,handler) in enumerate(self.servers):
            base=f'http://127.0.0.1:{server.server_port}'
            self.pins.append(dict(domain=f'W{i}',source_url=base+'/original',checkpoint_url=base+'/checkpoint',public_key=pub(self.keys[i])))
            handler.source=self.source
            handler.checkpoint=canon(sign_checkpoint(self.keys[i],'SELF','tip-7',7,3,self.digest))
    def runprobe(self,**kw):return probe(kw.get('pins',self.pins),kw.get('digest',self.digest),kw.get('anchor',self.anchor),source_limit=kw.get('limit',8192))
    def test_matching_originals_and_checkpoints(self):self.assertEqual(self.runprobe()['decision'],'MATCHED_ORIGINAL_AND_CHECKPOINT')
    def test_json_pins_portability(self):self.assertEqual(self.runprobe(pins=json.loads(canon(self.pins)))['decision'],'MATCHED_ORIGINAL_AND_CHECKPOINT')
    def test_source_content_modified(self):
        self.servers[1][2].source=b'not original'
        with self.assertRaisesRegex(Refusal,'original bytes'):self.runprobe()
    def test_source_wrong_external_pin(self):
        with self.assertRaises(Refusal):self.runprobe(digest='0'*64)
    def test_wrong_checkpoint_digest(self):
        self.servers[1][2].checkpoint=canon(sign_checkpoint(self.keys[1],'SELF','tip-7',7,3,'0'*64))
        with self.assertRaisesRegex(Refusal,'signed source'):self.runprobe()
    def test_competing_tips_hold(self):
        self.servers[1][2].checkpoint=canon(sign_checkpoint(self.keys[1],'SELF','fork',7,3,self.digest))
        out=self.runprobe();self.assertEqual((out['decision'],len(out['observations'])),('HOLD_CONFLICT',2))
    def test_competing_highwater_hold(self):
        self.servers[1][2].checkpoint=canon(sign_checkpoint(self.keys[1],'SELF','tip-7',8,3,self.digest))
        self.assertEqual(self.runprobe()['decision'],'HOLD_CONFLICT')
    def test_old_external_anchor_hold(self):
        self.assertEqual(self.runprobe(anchor={**self.anchor,'tip':'old'})['decision'],'HOLD_ANCHOR')
    def test_key_substitution(self):
        pins=[dict(p) for p in self.pins];pins[0]['public_key']=pub(self.keys[1])
        with self.assertRaises(Refusal):self.runprobe(pins=pins)
    def test_signature_tampering(self):
        obj=json.loads(self.servers[0][2].checkpoint);obj['signature']='00';self.servers[0][2].checkpoint=canon(obj)
        with self.assertRaises(Refusal):self.runprobe()
    def test_duplicate_origin(self):
        pins=[dict(self.pins[0]),dict(self.pins[0])];pins[1]['domain']='W-other'
        with self.assertRaisesRegex(Refusal,'origin'):self.runprobe(pins=pins)
    def test_duplicate_domain(self):
        pins=[dict(self.pins[0]),dict(self.pins[1])];pins[1]['domain']='W0'
        with self.assertRaisesRegex(Refusal,'domain'):self.runprobe(pins=pins)
    def test_bad_scheme(self):
        pins=[dict(self.pins[0]),dict(self.pins[1])];pins[1]['source_url']='file:///etc/passwd'
        with self.assertRaises(Refusal):self.runprobe(pins=pins)
    def test_missing_original(self):
        pins=[dict(self.pins[0]),dict(self.pins[1])];pins[1]['source_url']=pins[1]['source_url']+'-missing'
        with self.assertRaises(Refusal):self.runprobe(pins=pins)
    def test_large_original(self):
        with self.assertRaisesRegex(Refusal,'oversized'):self.runprobe(limit=2)
    def test_invalid_checkpoint_json(self):
        self.servers[0][2].checkpoint=b'not JSON'
        with self.assertRaisesRegex(Refusal,'JSON'):self.runprobe()

if __name__=='__main__':unittest.main()