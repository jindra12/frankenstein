import hashlib
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'oracle'))
from artifacts import matches


class ArtifactChecks(unittest.TestCase):
    def test_digest_size_and_symlink_checks(self):
        with tempfile.TemporaryDirectory() as temporary:
            path=Path(temporary)/'model'
            path.write_bytes(b'correct checkpoint')
            item={'bytes':18,'sha256':hashlib.sha256(b'correct checkpoint').hexdigest()}
            self.assertTrue(matches(path,item))
            path.write_bytes(b'corrupt checkpoint')
            self.assertFalse(matches(path,item))
            path.write_bytes(b'correct checkpoint')
            item['bytes']=17
            self.assertFalse(matches(path,item))
            item['bytes']=18
            link=Path(temporary)/'link'
            link.symlink_to(path)
            self.assertFalse(matches(link,item))


if __name__=='__main__':unittest.main()
