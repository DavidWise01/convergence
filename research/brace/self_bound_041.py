"""SELF-BOUND-041: durable local highwater and one-use challenge prototype.
SQLite is local. External witness independence and power-loss durability are unproven.
Run: python -m unittest research/brace/self_bound_041.py -v
"""
import hashlib,json,sqlite3,tempfile,unittest
from contextlib import contextmanager,closing
from pathlib import Path

class IntegrityError(ValueError): pass
def digest(v):
    return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

class Ledger:
    def __init__(self,path):
        self.path=str(path)
        with self.connect() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS accepted(
              id INTEGER PRIMARY KEY CHECK(id=1),identity TEXT NOT NULL,
              ordinal INTEGER NOT NULL,tip TEXT NOT NULL,resource INTEGER NOT NULL,state_digest TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS records(
              ordinal INTEGER PRIMARY KEY,predecessor TEXT NOT NULL,
              source_digest TEXT NOT NULL,nonce TEXT NOT NULL UNIQUE,
              resource INTEGER NOT NULL,receipt_digest TEXT NOT NULL UNIQUE);
            CREATE TABLE IF NOT EXISTS challenges(
              nonce TEXT PRIMARY KEY,status TEXT NOT NULL CHECK(status IN ('available','consumed')));
            """)
            if db.execute('SELECT COUNT(*) FROM accepted').fetchone()[0]==0:
                s=dict(identity='SELF',ordinal=0,tip='GENESIS',resource=100)
                db.execute('INSERT INTO accepted VALUES (1,?,?,?,?,?)',
                           (s['identity'],s['ordinal'],s['tip'],s['resource'],digest(s)))
    @contextmanager
    def connect(self):
        db=sqlite3.connect(self.path,isolation_level=None)
        try:
            db.execute('PRAGMA busy_timeout=5000')
            db.execute('PRAGMA synchronous=FULL')
            yield db
        finally: db.close()
    @staticmethod
    def _read(db):
        x=db.execute('SELECT identity,ordinal,tip,resource,state_digest FROM accepted WHERE id=1').fetchone()
        if not x:raise IntegrityError('missing accepted state')
        state=dict(zip(('identity','ordinal','tip','resource'),x[:4]))
        if not isinstance(state['identity'],str) or any(type(state[k]) is not int for k in ('ordinal','resource')) or min(state['ordinal'],state['resource'])<0:
            raise IntegrityError('invalid state')
        if digest(state)!=x[4]:raise IntegrityError('state digest mismatch')
        rows=db.execute('SELECT ordinal,predecessor,source_digest,nonce,resource,receipt_digest FROM records ORDER BY ordinal').fetchall()
        if len(rows)!=state['ordinal']:raise IntegrityError('highwater record count mismatch')
        parent='GENESIS'
        last_resource=100
        for seq,(ordinal,prev,source,nonce,resource,recdig) in enumerate(rows,1):
            p=dict(ordinal=ordinal,predecessor=prev,source_digest=source,nonce=nonce,resource=resource)
            if type(ordinal) is not int or ordinal!=seq or prev!=parent or type(resource) is not int or resource<0 or digest(p)!=recdig:
                raise IntegrityError('receipt chain mismatch')
            if db.execute('SELECT status FROM challenges WHERE nonce=?',(nonce,)).fetchone()!=('consumed',):
                raise IntegrityError('challenge state inconsistent')
            parent=recdig
            last_resource=resource
        if parent!=state['tip'] or (rows and last_resource!=state['resource']):
            raise IntegrityError('tip or resource mismatch')
        return state
    def read(self,pinned_tip=None,pinned_highwater=None):
        with self.connect() as db:s=self._read(db)
        if pinned_tip is not None and s['tip']!=pinned_tip:raise IntegrityError('external tip mismatch')
        if pinned_highwater is not None and s['ordinal']!=pinned_highwater:raise IntegrityError('external highwater mismatch')
        return s
    def issue_challenge(self,nonce):
        if not isinstance(nonce,str) or not nonce:raise ValueError('invalid challenge')
        with self.connect() as db:db.execute('INSERT INTO challenges VALUES (?,?)',(nonce,'available'))
    def propose(self,expected_tip,expected_highwater,nonce,source_digest,authorized,evidence_present,
                resource_cost=5,witness_candidates=1,failure_before_commit=False):
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            try:
                s=self._read(db)
                if expected_tip!=s['tip'] or type(expected_highwater) is not int or expected_highwater!=s['ordinal']:
                    db.execute('ROLLBACK');return 'HOLD',s
                if not authorized:
                    db.execute('ROLLBACK');return 'REJECT',s
                if not evidence_present or type(witness_candidates) is not int or witness_candidates!=1:
                    db.execute('ROLLBACK');return 'HOLD',s
                if type(resource_cost) is not int or resource_cost<0 or resource_cost>s['resource']-10:
                    db.execute('ROLLBACK');return 'REJECT',s
                if not isinstance(source_digest,str) or len(source_digest)!=64 or any(c not in '0123456789abcdef' for c in source_digest):
                    db.execute('ROLLBACK');return 'REJECT',s
                if db.execute('SELECT status FROM challenges WHERE nonce=?',(nonce,)).fetchone()!=('available',):
                    db.execute('ROLLBACK');return 'REJECT',s
                ordinal=s['ordinal']+1
                resource=s['resource']-resource_cost
                p=dict(ordinal=ordinal,predecessor=s['tip'],source_digest=source_digest,nonce=nonce,resource=resource)
                tip=digest(p)
                new=dict(identity=s['identity'],ordinal=ordinal,tip=tip,resource=resource)
                db.execute('INSERT INTO records VALUES (?,?,?,?,?,?)',(ordinal,s['tip'],source_digest,nonce,resource,tip))
                db.execute('UPDATE challenges SET status=? WHERE nonce=?',('consumed',nonce))
                db.execute('UPDATE accepted SET ordinal=?,tip=?,resource=?,state_digest=? WHERE id=1',
                           (ordinal,tip,resource,digest(new)))
                if failure_before_commit:raise IntegrityError('injected precommit failure')
                db.execute('COMMIT')
                return 'ADMITTED',new
            except Exception:
                db.execute('ROLLBACK');raise

class Qualification(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'ledger.sqlite'
        self.ledger=Ledger(self.path);self.ledger.issue_challenge('n1')
        self.genesis=self.ledger.read()
        self.source=hashlib.sha256(b'pinned synthetic original').hexdigest()
    def do(self,**kw):
        args=dict(expected_tip='GENESIS',expected_highwater=0,nonce='n1',source_digest=self.source,
                  authorized=True,evidence_present=True)
        args.update(kw)
        return self.ledger.propose(**args)
    def test_genesis_read(self):self.assertEqual(self.genesis,dict(identity='SELF',ordinal=0,tip='GENESIS',resource=100))
    def test_commit_and_reopen(self):
        decision,after=self.do()
        self.assertEqual((decision,after['ordinal'],after['resource']),('ADMITTED',1,95))
        self.assertEqual(Ledger(self.path).read(),after)
    def test_replay_after_restart(self):
        self.do();s=Ledger(self.path).read()
        self.assertEqual(Ledger(self.path).propose(s['tip'],1,'n1',self.source,True,True)[0],'REJECT')
    def test_successive_highwater(self):
        _,s=self.do();Ledger(self.path).issue_challenge('n2')
        self.assertEqual(Ledger(self.path).propose(s['tip'],1,'n2',self.source,True,True)[1]['ordinal'],2)
    def test_wrong_tip_hold(self):self.assertEqual(self.do(expected_tip='stale')[0],'HOLD')
    def test_wrong_highwater_hold(self):self.assertEqual(self.do(expected_highwater=10)[0],'HOLD')
    def test_external_tip_pin(self):
        with self.assertRaises(IntegrityError):self.ledger.read(pinned_tip='wrong')
    def test_external_highwater_pin(self):
        with self.assertRaises(IntegrityError):self.ledger.read(pinned_highwater=9)
    def test_missing_evidence_hold(self):self.assertEqual(self.do(evidence_present=False)[0],'HOLD')
    def test_unauthorized_reject(self):self.assertEqual(self.do(authorized=False)[0],'REJECT')
    def test_competing_candidates_hold(self):self.assertEqual(self.do(witness_candidates=2)[0],'HOLD')
    def test_resource_reject(self):self.assertEqual(self.do(resource_cost=100)[0],'REJECT')
    def test_bad_source_reject(self):self.assertEqual(self.do(source_digest='untrusted')[0],'REJECT')
    def test_transaction_rollback_and_reuse(self):
        with self.assertRaises(IntegrityError):self.do(failure_before_commit=True)
        self.assertEqual(Ledger(self.path).read(),self.genesis)
        self.assertEqual(Ledger(self.path).propose('GENESIS',0,'n1',self.source,True,True)[0],'ADMITTED')
    def test_corrupt_receipt_detection(self):
        self.do()
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("UPDATE records SET source_digest='tampered' WHERE ordinal=1");db.commit()
        with self.assertRaises(IntegrityError):self.ledger.read()
    def test_deleted_record_detection(self):
        self.do()
        with closing(sqlite3.connect(self.path)) as db:
            db.execute('DELETE FROM records WHERE ordinal=1');db.commit()
        with self.assertRaises(IntegrityError):self.ledger.read()
    def test_nonce_status_tampering_detection(self):
        self.do()
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("UPDATE challenges SET status='available' WHERE nonce='n1'");db.commit()
        with self.assertRaises(IntegrityError):self.ledger.read()
    def test_reject_preserves_nonce(self):
        self.do(authorized=False)
        self.assertEqual(self.do()[0],'ADMITTED')

if __name__=='__main__':unittest.main()
