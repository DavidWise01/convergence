"""SELF-BOUND-042 signed highwater & persistent fork HOLD.
Synthetic keys and caller-supplied external anchors; not independent custody.
Run: python -W error::ResourceWarning -m unittest research/brace/self_bound_042.py -v
"""
import hashlib,json,sqlite3,tempfile,unittest
from contextlib import contextmanager,closing
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey,Ed25519PublicKey
from cryptography.hazmat.primitives import serialization
class IntegrityError(ValueError): pass
def canon(v):return json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def sha(v):return hashlib.sha256(canon(v)).hexdigest()
def pub(k):return k.public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw).hex()
def sign(k,p):return k.sign(canon(p)).hex()
def verify_sig(key,p,sig):
    try:Ed25519PublicKey.from_public_bytes(bytes.fromhex(key)).verify(bytes.fromhex(sig),canon(p))
    except Exception as exc:raise IntegrityError('invalid signature') from exc

class Ledger:
    def __init__(self,path):
        self.path=str(path)
        with self.db() as db:
            db.executescript("""
              CREATE TABLE IF NOT EXISTS accepted(id INTEGER PRIMARY KEY CHECK(id=1),highwater INTEGER NOT NULL,tip TEXT NOT NULL,receipt_digest TEXT NOT NULL);
              CREATE TABLE IF NOT EXISTS proposals(digest TEXT PRIMARY KEY,predecessor TEXT NOT NULL,highwater INTEGER NOT NULL,nonce TEXT NOT NULL,payload TEXT NOT NULL,signer TEXT NOT NULL,signature TEXT NOT NULL);
              CREATE TABLE IF NOT EXISTS decisions(id INTEGER PRIMARY KEY AUTOINCREMENT,decision TEXT NOT NULL,highwater INTEGER NOT NULL,tip TEXT NOT NULL,evidence_digest TEXT NOT NULL);
              CREATE TABLE IF NOT EXISTS consumed(nonce TEXT PRIMARY KEY);
            """)
            if db.execute('SELECT COUNT(*) FROM accepted').fetchone()[0]==0:
                s={'highwater':0,'tip':'GENESIS'}
                db.execute('INSERT INTO accepted VALUES (1,?,?,?)',(0,'GENESIS',sha(s)))
    @contextmanager
    def db(self):
        db=sqlite3.connect(self.path,isolation_level=None,timeout=5)
        try:
            db.execute('PRAGMA busy_timeout=5000')
            db.execute('PRAGMA synchronous=FULL')
            yield db
        finally:db.close()
    @staticmethod
    def _accepted(db):
        r=db.execute('SELECT highwater,tip,receipt_digest FROM accepted WHERE id=1').fetchone()
        if r is None or type(r[0]) is not int or r[0]<0 or not isinstance(r[1],str):raise IntegrityError('invalid accepted')
        s={'highwater':r[0],'tip':r[1]}
        if sha(s)!=r[2]:raise IntegrityError('tampered accepted')
        return s
    def read(self):
        with self.db() as db:return self._accepted(db)
    def offer(self,payload,signer_id,key):
        if not isinstance(payload,dict) or set(payload)!={'predecessor','highwater','nonce','successor'}:raise IntegrityError('proposal schema')
        if type(payload['highwater']) is not int or not all(isinstance(payload[k],str) and payload[k] for k in ('predecessor','nonce','successor')):raise IntegrityError('proposal values')
        record={'payload':payload,'signer_id':signer_id}
        dg=sha(record)
        with self.db() as db:db.execute('INSERT OR IGNORE INTO proposals VALUES (?,?,?,?,?,?,?)',
          (dg,payload['predecessor'],payload['highwater'],payload['nonce'],canon(payload).decode(),signer_id,sign(key,record)))
        return dg
    def reconcile(self,trusted_key,signer_id,anchor,snapshot,snapshot_key,inject_failure=False):
        if not isinstance(anchor,dict) or set(anchor)!={'highwater','tip'}:raise IntegrityError('anchor schema')
        if type(anchor['highwater']) is not int or not isinstance(anchor['tip'],str):raise IntegrityError('anchor values')
        if not isinstance(snapshot,dict) or set(snapshot)!={'payload','signature'}:raise IntegrityError('snapshot schema')
        p=snapshot['payload']
        if not isinstance(p,dict) or set(p)!={'protocol','highwater','tip'} or p['protocol']!='SELF-BOUND-042/1':raise IntegrityError('snapshot schema')
        verify_sig(snapshot_key,p,snapshot['signature'])
        if {'highwater':p['highwater'],'tip':p['tip']}!=anchor:raise IntegrityError('anchor mismatch')
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            try:
                old=self._accepted(db)
                if old!=anchor:
                    db.execute('ROLLBACK');return 'HOLD',old
                rows=db.execute('SELECT digest,predecessor,highwater,nonce,payload,signer,signature FROM proposals WHERE predecessor=? AND highwater=? ORDER BY digest',
                   (old['tip'],old['highwater'])).fetchall()
                if not rows:
                    db.execute('ROLLBACK');return 'HOLD',old
                accepted=[]
                for dg,prev,hw,nonce,txt,signer,sig in rows:
                    try:payload=json.loads(txt)
                    except json.JSONDecodeError as exc:raise IntegrityError('invalid stored proposal') from exc
                    rec={'payload':payload,'signer_id':signer}
                    if sha(rec)!=dg or prev!=payload.get('predecessor') or hw!=payload.get('highwater') or nonce!=payload.get('nonce'):raise IntegrityError('altered receipt')
                    if signer!=signer_id:raise IntegrityError('unexpected signer')
                    verify_sig(trusted_key,rec,sig)
                    accepted.append((dg,nonce))
                if len(accepted)>1:
                    summary=sha({'tips':sorted(a[0] for a in accepted),'at':old})
                    db.execute('INSERT INTO decisions(decision,highwater,tip,evidence_digest) VALUES (?,?,?,?)',('HOLD_CONFLICT',old['highwater'],old['tip'],summary))
                    db.execute('COMMIT')
                    return 'HOLD_CONFLICT',old
                dg,nonce=accepted[0]
                if db.execute('SELECT 1 FROM consumed WHERE nonce=?',(nonce,)).fetchone():
                    db.execute('ROLLBACK');return 'REJECT_REPLAY',old
                nxt={'highwater':old['highwater']+1,'tip':dg}
                db.execute('INSERT INTO consumed VALUES (?)',(nonce,))
                db.execute('UPDATE accepted SET highwater=?,tip=?,receipt_digest=? WHERE id=1',(nxt['highwater'],nxt['tip'],sha(nxt)))
                db.execute('INSERT INTO decisions(decision,highwater,tip,evidence_digest) VALUES (?,?,?,?)',('ADMITTED',nxt['highwater'],nxt['tip'],dg))
                if inject_failure:raise IntegrityError('precommit injection')
                db.execute('COMMIT')
                return 'ADMITTED',nxt
            except Exception:
                db.execute('ROLLBACK');raise
    def decisions(self):
        with self.db() as db:return db.execute('SELECT decision,highwater,tip,evidence_digest FROM decisions ORDER BY id').fetchall()

def make_snapshot(state,key):
    p={'protocol':'SELF-BOUND-042/1','highwater':state['highwater'],'tip':state['tip']}
    return {'payload':p,'signature':sign(key,p)}

class Qualification(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.path=Path(t.name)/'ledger.db';self.ledger=Ledger(self.path)
        self.issuer=Ed25519PrivateKey.generate();self.anchor_signer=Ed25519PrivateKey.generate()
        self.anchor=self.ledger.read();self.snapshot=make_snapshot(self.anchor,self.anchor_signer)
        self.p={'predecessor':'GENESIS','highwater':0,'nonce':'nonce-1','successor':'candidate-1'}
    def offer(self,p=None):return self.ledger.offer(self.p if p is None else p,'issuer',self.issuer)
    def reconcile(self,**kw):
        return self.ledger.reconcile(kw.get('issuer_key',pub(self.issuer)),'issuer',
          kw.get('anchor',self.anchor),kw.get('snapshot',self.snapshot),
          kw.get('anchor_key',pub(self.anchor_signer)),kw.get('inject_failure',False))
    def test_genesis(self):self.assertEqual(self.anchor,{'highwater':0,'tip':'GENESIS'})
    def test_empty_holds(self):self.assertEqual(self.reconcile()[0],'HOLD')
    def test_unique_successor(self):
        dg=self.offer();self.assertEqual(self.reconcile(),('ADMITTED',{'highwater':1,'tip':dg}))
    def test_cross_session_readback(self):
        self.offer();self.reconcile();self.assertEqual(Ledger(self.path).read()['highwater'],1)
    def test_conflicting_successors_hold(self):
        self.offer();self.offer(dict(self.p,nonce='nonce-2',successor='candidate-2'))
        self.assertEqual(self.reconcile(),('HOLD_CONFLICT',self.anchor))
        self.assertEqual(self.ledger.decisions()[0][0],'HOLD_CONFLICT')
    def test_conflict_persists_after_reopen(self):
        self.offer();self.offer(dict(self.p,nonce='nonce-2',successor='candidate-2'))
        self.reconcile();self.assertEqual(Ledger(self.path).decisions()[0][0],'HOLD_CONFLICT')
    def test_snapshot_wrong_key(self):
        self.offer()
        with self.assertRaises(IntegrityError):self.reconcile(anchor_key=pub(self.issuer))
    def test_snapshot_modified_tip(self):
        self.offer();b=json.loads(json.dumps(self.snapshot));b['payload']['tip']='FAKE'
        with self.assertRaises(IntegrityError):self.reconcile(snapshot=b)
    def test_anchor_mismatch(self):
        self.offer()
        with self.assertRaises(IntegrityError):self.reconcile(anchor={'highwater':1,'tip':'FAKE'})
    def test_issuer_key_substitution(self):
        self.offer()
        with self.assertRaises(IntegrityError):self.reconcile(issuer_key=pub(self.anchor_signer))
    def test_rollback_before_commit(self):
        self.offer()
        with self.assertRaises(IntegrityError):self.reconcile(inject_failure=True)
        self.assertEqual(Ledger(self.path).read(),self.anchor)
        self.assertEqual(self.reconcile()[0],'ADMITTED')
    def test_duplicate_offer_idempotent(self):
        self.offer();self.offer();self.assertEqual(self.reconcile()[0],'ADMITTED')
    def test_tampered_stored_proposal(self):
        self.offer()
        with closing(sqlite3.connect(self.path)) as db:db.execute("UPDATE proposals SET payload='{}'");db.commit()
        with self.assertRaises(IntegrityError):self.reconcile()
    def test_tampered_accepted_state(self):
        with closing(sqlite3.connect(self.path)) as db:db.execute('UPDATE accepted SET highwater=9');db.commit()
        with self.assertRaises(IntegrityError):self.ledger.read()
    def test_stale_anchor_holds(self):
        self.offer();self.reconcile();self.assertEqual(self.reconcile()[0],'HOLD')
    def test_no_conflict_consumes_nothing(self):
        self.offer();self.offer(dict(self.p,nonce='nonce-2',successor='candidate-2'));self.reconcile()
        with closing(sqlite3.connect(self.path)) as db:self.assertEqual(db.execute('SELECT COUNT(*) FROM consumed').fetchone()[0],0)
if __name__=='__main__':unittest.main()
