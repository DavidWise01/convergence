"""SELF-BOUND-043: actual bounded HTTP retrieval from two pinned origins.
Different endpoints do NOT prove different operators or independent custody.
Run: python -W error::ResourceWarning -m unittest research/brace/self_bound_043.py -v
"""
import hashlib,http.server,json,threading,unittest,urllib.parse,urllib.request,urllib.error

class WitnessError(ValueError): pass
def digest(data): return hashlib.sha256(data).hexdigest()

def acquire(pins,expected_sha,max_bytes=4096,timeout=2):
    if type(max_bytes) is not int or not 0<max_bytes<=1048576:raise WitnessError('invalid size bound')
    if not isinstance(expected_sha,str) or len(expected_sha)!=64 or any(ch not in '0123456789abcdef' for ch in expected_sha):
        raise WitnessError('invalid digest')
    if not isinstance(pins,list) or len(pins)<2:raise WitnessError('insufficient pins')
    seen_domains=set();seen_origins=set();records=[]
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs):return None
    opener=urllib.request.build_opener(NoRedirect)
    for pin in pins:
        if not isinstance(pin,dict) or set(pin)!={'domain','url'}:raise WitnessError('pin structure')
        domain,url=pin['domain'],pin['url']
        if not isinstance(domain,str) or not domain or not isinstance(url,str):raise WitnessError('pin types')
        parsed=urllib.parse.urlsplit(url)
        if parsed.scheme not in ('http','https') or not parsed.hostname or parsed.username or parsed.password or parsed.fragment:
            raise WitnessError('invalid URL')
        origin=(parsed.scheme,parsed.hostname.lower(),parsed.port or (443 if parsed.scheme=='https' else 80))
        if domain in seen_domains or origin in seen_origins:raise WitnessError('duplicate domain or origin')
        seen_domains.add(domain);seen_origins.add(origin)
        try:
            with opener.open(urllib.request.Request(url,method='GET'),timeout=timeout) as r:
                if r.status!=200:raise WitnessError('non-200')
                payload=r.read(max_bytes+1)
                if len(payload)>max_bytes:raise WitnessError('oversized response')
                if r.geturl()!=url:raise WitnessError('redirect')
        except (OSError,urllib.error.URLError) as e:raise WitnessError('unavailable pinned origin') from e
        if digest(payload)!=expected_sha:raise WitnessError('source digest mismatch')
        records.append({'domain':domain,'url':url,'sha256':digest(payload),'bytes':len(payload)})
    return {'decision':'CONTENT_MATCH','observations':records,
            'independence':'NOT ESTABLISHED BY DIFFERENT ENDPOINTS'}

class Handler(http.server.BaseHTTPRequestHandler):
    content=b'genesis|highwater:7|tip:abcd'
    def do_GET(self):
        if self.path!='/original':self.send_error(404);return
        self.send_response(200);self.end_headers();self.wfile.write(self.content)
    def log_message(self,*args):pass

class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.servers=[]
        for i in range(2):
            handler=type('Handler'+str(i),(Handler,),{})
            server=http.server.ThreadingHTTPServer(('127.0.0.1',0),handler)
            worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
            cls.servers.append((server,worker,handler))
    @classmethod
    def tearDownClass(cls):
        for server,worker,_ in cls.servers:
            server.shutdown();worker.join();server.server_close()
    def setUp(self):
        self.raw=b'genesis|highwater:7|tip:abcd'
        for _,_,h in self.servers:h.content=self.raw
        self.pins=[{'domain':chr(65+i),'url':'http://127.0.0.1:'+str(server.server_port)+'/original'}
                   for i,(server,_,_) in enumerate(self.servers)]
    def get(self,**kw):return acquire(kw.get('pins',self.pins),kw.get('expected',digest(self.raw)),kw.get('max_bytes',4096))
    def test_two_real_http_gets(self):self.assertEqual(len(self.get()['observations']),2)
    def test_json_portability(self):self.assertEqual(self.get(pins=json.loads(json.dumps(self.pins)))['decision'],'CONTENT_MATCH')
    def test_missing_origin(self):
        with self.assertRaises(WitnessError):self.get(pins=self.pins[:1])
    def test_duplicate_domain(self):
        with self.assertRaises(WitnessError):self.get(pins=[self.pins[0],{'domain':'A','url':self.pins[1]['url']}])
    def test_duplicate_origin(self):
        with self.assertRaises(WitnessError):self.get(pins=[self.pins[0],{'domain':'B','url':self.pins[0]['url']}])
    def test_second_source_altered(self):
        self.servers[1][2].content=b'changed'
        with self.assertRaisesRegex(WitnessError,'digest mismatch'):self.get()
    def test_incorrect_anchor(self):
        with self.assertRaises(WitnessError):self.get(expected='0'*64)
    def test_body_limit(self):
        with self.assertRaisesRegex(WitnessError,'oversized'):self.get(max_bytes=2)
    def test_invalid_scheme(self):
        with self.assertRaises(WitnessError):self.get(pins=[self.pins[0],{'domain':'B','url':'file:///etc/passwd'}])
    def test_unavailable_endpoint(self):
        with self.assertRaisesRegex(WitnessError,'unavailable'):self.get(pins=[self.pins[0],{'domain':'B','url':'http://127.0.0.1:1/original'}])
    def test_missing_original_path(self):
        with self.assertRaisesRegex(WitnessError,'unavailable'):self.get(pins=[self.pins[0],{'domain':'B','url':self.pins[1]['url']+'missing'}])
    def test_bad_digest_shape(self):
        with self.assertRaisesRegex(WitnessError,'invalid digest'):self.get(expected='bad')
if __name__=='__main__':unittest.main()
