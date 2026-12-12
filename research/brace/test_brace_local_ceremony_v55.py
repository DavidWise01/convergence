import json,sqlite3,subprocess,sys,tempfile,unittest
from pathlib import Path
WORKER=Path(__file__).with_name('sqlite_durable_v51.py')
CEREMONY=Path(__file__).with_name('brace_local_ceremony_v55.py')
A='a'*64
NONCE='preconsumed-v55-local-ceremony-nonce-0001'
def run(script,mode,path=None,q=None):
    command=[sys.executable,str(script),mode]+([str(path)] if path is not None else [])
    return subprocess.run(command,input=json.dumps(q or {}),text=True,capture_output=True,timeout=20)
class Ceremony(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.src=str(Path(self.temp.name)/'source.sqlite')
        self.back=str(Path(self.temp.name)/'backup.sqlite')
        self.restore=str(Path(self.temp.name)/'restored.sqlite')
        p=run(WORKER,'init',self.src)
        self.assertEqual(p.returncode,0,p.stderr)
        p=run(WORKER,'consume',self.src,{'pin':None,'nonce':NONCE,'registryTip':A})
        self.assertEqual(p.returncode,0,p.stderr)
        self.tip=json.loads(p.stdout)['tip']
    def tearDown(self):self.temp.cleanup()
    def backup(self,q=None,ok=True):
        p=run(CEREMONY,'backup',q=q or {'source':self.src,'backup':self.back,'tip':self.tip,'count':1})
        self.assertEqual(p.returncode,0,p.stderr) if ok else self.assertNotEqual(p.returncode,0)
        return json.loads(p.stdout) if ok else p.stderr
    def restoreIt(self,q=None,ok=True):
        p=run(CEREMONY,'restore',q=q or {'backup':self.back,'restored':self.restore,
          'backupSha256':self.backsha,'tip':self.tip,'count':1,
          'consumedNonce':NONCE,'registryTip':A})
        self.assertEqual(p.returncode,0,p.stderr) if ok else self.assertNotEqual(p.returncode,0)
        return json.loads(p.stdout) if ok else p.stderr
    def prepared(self): self.backsha=self.backup()['backupSha256']
    def test_backup_then_separate_process_restore_rejects_replay(self):
        self.prepared();r=self.restoreIt()
        self.assertTrue(r['replayRejected']);self.assertFalse(r['physicalPowerCycleProven'])
        self.assertEqual(r['restoredSha256'],self.backsha)
    def test_backup_wrong_caller_highwater_refused(self):
        self.assertIn('readback',self.backup({'source':self.src,'backup':self.back,'tip':'f'*64,'count':1},False))
    def test_backup_wrong_count_refused(self):
        self.assertIn('readback',self.backup({'source':self.src,'backup':self.back,'tip':self.tip,'count':2},False))
    def test_backup_twice_refused_to_overwrite(self):
        self.prepared();self.assertIn('destination exists',self.backup(ok=False))
    def test_restore_wrong_sha_refused(self):
        self.prepared();q={'backup':self.back,'restored':self.restore,'backupSha256':'0'*64,
             'tip':self.tip,'count':1,'consumedNonce':NONCE,'registryTip':A}
        self.assertIn('SHA mismatch',self.restoreIt(q,False))
    def test_restore_wrong_nonce_refused(self):
        self.prepared();q={'backup':self.back,'restored':self.restore,'backupSha256':self.backsha,
             'tip':self.tip,'count':1,'consumedNonce':'not-yet-consumed-v55-challenge-0002','registryTip':A}
        self.assertIn('replay was not explicitly rejected',self.restoreIt(q,False))
    def test_restore_wrong_trusted_tip_refused(self):
        self.prepared();q={'backup':self.back,'restored':self.restore,'backupSha256':self.backsha,
             'tip':'f'*64,'count':1,'consumedNonce':NONCE,'registryTip':A}
        self.assertIn('readback',self.restoreIt(q,False))
    def test_restore_twice_cannot_overwrite(self):
        self.prepared();self.restoreIt();self.assertIn('destination exists',self.restoreIt(ok=False))
    def test_source_backup_same_path_refused(self):
        self.assertIn('must differ',self.backup({'source':self.src,'backup':self.src,'tip':self.tip,'count':1},False))
    def test_backup_mutation_refused_before_restore(self):
        self.prepared();db=sqlite3.connect(self.back)
        db.execute("UPDATE receipts SET nonce='tampered-v55-nonce'");db.commit();db.close()
        q={'backup':self.back,'restored':self.restore,'backupSha256':self.backsha,
             'tip':self.tip,'count':1,'consumedNonce':NONCE,'registryTip':A}
        self.assertIn('SHA mismatch',self.restoreIt(q,False))
    def test_invalid_extra_fields_refused(self):
        self.assertIn('unexpected ceremony fields',self.backup(
            {'source':self.src,'backup':self.back,'tip':self.tip,'count':1,'extra':True},False))
    def test_missing_source_refused(self):
        self.assertIn('readback',self.backup(
            {'source':str(Path(self.temp.name)/'missing.sqlite'),'backup':self.back,
             'tip':self.tip,'count':1},False))
if __name__=='__main__':unittest.main()
