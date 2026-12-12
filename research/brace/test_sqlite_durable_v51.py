import json,os,sqlite3,subprocess,sys,tempfile,unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
SCRIPT=Path(__file__).with_name('sqlite_durable_v51.py')
A='a'*64
class Durable(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.path=str(Path(self.temp.name)/'state.sqlite')
    def tearDown(self):self.temp.cleanup()
    def call(self,cmd,request,ok=True):
        r=subprocess.run([sys.executable,str(SCRIPT),cmd,self.path],input=json.dumps(request),text=True,capture_output=True,timeout=12)
        if ok:
            self.assertEqual(r.returncode,0,r.stderr);return json.loads(r.stdout)
        self.assertNotEqual(r.returncode,0);return r.stderr
    def init(self):self.call('init',{})
    def consume(self,nonce='fresh-custody-challenge-v51-0001',pin=None):
        return self.call('consume',{'pin':pin,'nonce':nonce,'registryTip':A})
    def test_fresh_process_readback(self):
        self.init();r=self.consume();check=self.call('read',{'pin':r['tip']})
        self.assertEqual(check['tip'],r['tip']);self.assertEqual(check['count'],1)
        self.assertEqual(check['externalFinality'],'HOLD')
    def test_exact_replay_rejected(self):
        self.init();r=self.consume();self.assertIn('duplicate',self.call('consume',{'pin':r['tip'],'nonce':'fresh-custody-challenge-v51-0001','registryTip':A},False))
    def test_stale_caller_pin_rejected(self):
        self.init();self.consume();self.assertIn('mismatch',self.call('read',{'pin':None},False))
    def test_modified_receipt_rejected(self):
        self.init();r=self.consume();db=sqlite3.connect(self.path);db.execute("UPDATE receipts SET nonce='tampered-consumption-record'");db.commit();db.close()
        self.assertIn('mismatch',self.call('read',{'pin':r['tip']},False))
    def test_removed_record_rejected(self):
        self.init();r=self.consume();db=sqlite3.connect(self.path);db.execute('DELETE FROM receipts');db.commit();db.close()
        self.assertIn('mismatch',self.call('read',{'pin':r['tip']},False))
    def test_second_valid_increment(self):
        self.init();r=self.consume();s=self.consume('fresh-custody-challenge-v51-0002',r['tip'])
        self.assertEqual(self.call('read',{'pin':s['tip']})['count'],2)
    def test_concurrent_duplicate_only_one_commits(self):
        self.init()
        request={'pin':None,'nonce':'simultaneous-duplicate-consumption','registryTip':A}
        with ThreadPoolExecutor(max_workers=2) as pool:
            def attempt(_):return subprocess.run([sys.executable,str(SCRIPT),'consume',self.path],input=json.dumps(request),capture_output=True,text=True)
            outcomes=list(pool.map(attempt,range(2)))
        self.assertEqual(sorted(x.returncode for x in outcomes),[0,1])
    def test_missing_database_rejected(self):
        self.assertIn('existing registry',self.call('read',{'pin':A},False))
    def test_overwrite_refused(self):
        self.init();self.assertIn('existing database',self.call('init',{},False))
    def test_bad_nonce_rejected(self):
        self.init();self.assertIn('invalid nonce',self.call('consume',{'pin':None,'nonce':'short','registryTip':A},False))
    def test_bad_registry_tip_rejected(self):
        self.init();self.assertIn('missing highwater',self.call('consume',{'pin':None,'nonce':'valid-custody-challenge-0001','registryTip':'bad'},False))
    def test_unknown_operation_rejected(self):
        self.init();self.assertIn('unknown operation',self.call('unknown',{},False))
if __name__=='__main__':unittest.main()
