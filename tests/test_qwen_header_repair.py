#!/usr/bin/env python3
"""Exercise exact-checksum header recovery and refusal to alter other damage."""
import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

SCRIPT=Path(__file__).resolve().parents[1]/'scripts/repair-qwen-header.py'

class HeaderRepairTests(unittest.TestCase):
    def fixture(self, directory, body_damage=False):
        root=Path(directory);(root/'scripts').mkdir();(root/'config').mkdir()
        shutil.copy2(SCRIPT,root/'scripts/repair-qwen-header.py')
        model=root/'.oracle/models/tenet-v3/model.gguf';model.parent.mkdir(parents=True)
        header=b'GGUF'+struct.pack('<IQQ',3,912,76)+bytes(40)
        original=header+b'original pinned weights'*100
        damaged=b'Qwen 256K   '+original[12:]
        if body_damage:damaged=damaged[:-1]+b'!'
        model.write_bytes(damaged)
        cache=root/'.oracle/downloads';cache.mkdir(parents=True);(cache/'tenet-v3-original-header.bin').write_bytes(header)
        lock={'id':'tenet-v3','artifacts':[{'role':'weights','filename':'model.gguf','bytes':len(original),'sha256':hashlib.sha256(original).hexdigest(),'revision':'0'*40}]}
        (root/'config/qwen4.lock.json').write_text(json.dumps(lock))
        return root,model,original

    def run_repair(self,root):
        return subprocess.run([sys.executable,str(root/'scripts/repair-qwen-header.py')],capture_output=True,text=True)

    def test_exact_repair_and_readonly_idempotence(self):
        with tempfile.TemporaryDirectory() as directory:
            root,model,original=self.fixture(directory)
            self.assertNotEqual(model.read_bytes()[:4],b'GGUF')
            result=self.run_repair(root);self.assertEqual(result.returncode,0,result.stderr)
            self.assertEqual(model.read_bytes(),original)
            backups=list((root/'.oracle/backups/gguf-header').glob('*/original-header.bin'))
            self.assertEqual(len(backups),1);self.assertTrue(backups[0].read_bytes().startswith(b'Qwen 256K'))
            model.chmod(0o444)
            self.assertEqual(self.run_repair(root).returncode,0)

    def test_body_damage_is_not_patched_or_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            root,model,_=self.fixture(directory,body_damage=True);before=model.read_bytes()
            result=self.run_repair(root);self.assertNotEqual(result.returncode,0)
            self.assertEqual(model.read_bytes(),before)
            self.assertFalse((root/'.oracle/backups/gguf-header').exists())

    def test_mismatching_source_header_preserves_original(self):
        with tempfile.TemporaryDirectory() as directory:
            root,model,_=self.fixture(directory);before=model.read_bytes();p=root/'.oracle/downloads/tenet-v3-original-header.bin'
            header=bytearray(p.read_bytes());header[8]=0;p.write_bytes(header)
            self.assertNotEqual(self.run_repair(root).returncode,0)
            self.assertEqual(model.read_bytes(),before)

if __name__=='__main__':unittest.main()
