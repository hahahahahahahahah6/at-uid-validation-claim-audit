import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from at_uid_validation_claim_audit.audit import audit, claims, evidence, prose


class AuditTests(unittest.TestCase):
    def test_claims(self):
        for subject in ('Austria UID', 'Austrian UID', 'Umsatzsteuer-Identifikationsnummer',
                        'Umsatzsteuer Identifikationsnummer', 'Austrian VAT number'):
            self.assertEqual(claims('We validate ' + subject + '.'), (True, False))
            self.assertEqual(claims(subject + ' verification works.'), (True, False))
            self.assertEqual(claims('We do not check ' + subject + '.'), (False, True))
        self.assertEqual(claims('No Austrian UID checking; verify Austrian VAT number.'), (True, True))
        self.assertEqual(claims(prose('```python\nvalidate Austrian UID\n```\n~~~\ncheck Austrian VAT number\n~~~')), (False, False))
        self.assertEqual(claims('Check the uid.'), (False, False))
        self.assertEqual(claims('We validate UID.'), (False, False))

    def test_evidence(self):
        for source in ('import stdnum.at.uid\nstdnum.at.uid.validate(x)',
                       'import stdnum.at.uid as p\np.is_valid(x)',
                       'from stdnum.at import uid as p\np.is_valid(x)',
                       'from stdnum.at.uid import validate as check\ncheck(x)',
                       'from custom import is_valid_uid\nis_valid_uid(x)',
                       'obj.check_uid(x)', 'verify_uid(x)', 'validate_at_uid(x)',
                       'validate_austrian_uid(x)',
                       'validate_umsatzsteuer_identifikationsnummer(x)'):
            self.assertTrue(evidence(source), source)
        for source in ('from stdnum.at.uid import validate\nvalidate = other\nvalidate(x)',
                       'from stdnum.at import uid\nuid: object = other\nuid.validate(x)',
                       'from stdnum.at.uid import validate as validate_uid\nvalidate_uid = other\nvalidate_uid(x)',
                       'def validate(x): pass\nvalidate(x)',
                       'import stdnum.de.uid\nstdnum.de.uid.validate(x)',
                       'from stdnum.de.uid import validate_uid\nvalidate_uid(x)',
                       'import stdnum.de.uid as p\np.check_uid(x)', 'broken !'):
            self.assertFalse(evidence(source), source)

    def test_findings_and_cli(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'README.md').write_text('We validate Austrian UID.\n')
            self.assertEqual(audit(root)['findings'][0]['severity'], 'HIGH')
            (root / 'tests').mkdir()
            (root / 'tests/test_sample.py').write_text('from stdnum.at.uid import validate\nvalidate(x)\n')
            self.assertEqual(audit(root)['findings'][0]['severity'], 'MEDIUM')
            cmd = [sys.executable, '-m', 'at_uid_validation_claim_audit', 'audit', temp]
            env = dict(os.environ, PYTHONPATH=str(ROOT / 'src'))
            def run(*args):
                return subprocess.run(cmd + list(args), env=env, text=True, capture_output=True)
            finding = 'documented-at-uid-validation-claim-false'
            self.assertEqual(run().returncode, 2)
            self.assertEqual(run('--fail-on', finding).returncode, 1)
            self.assertEqual(run('--ignore', finding).returncode, 0)
            self.assertEqual(json.loads(run('--json', '--verbose').stdout)['findings'][0]['id'], finding)
            (root / 'app.py').write_text('from stdnum.at.uid import is_valid\nis_valid(x)\n')
            (root / 'README.md').write_text('It does not validate Austrian UID.\n')
            self.assertEqual(audit(root)['findings'][0]['id'], 'documented-no-at-uid-validation-claim-false')
            self.assertEqual(audit(root)['findings'][0]['severity'], 'HIGH')
            self.assertEqual(run().returncode, 2)
            self.assertEqual(run('--bad').returncode, 1)
            self.assertEqual(subprocess.run([sys.executable, '-m', 'at_uid_validation_claim_audit', 'audit', str(root / 'missing')], env=env, capture_output=True).returncode, 1)

    def test_self_audit(self):
        self.assertFalse(audit(ROOT)['findings'])
        self.assertEqual(claims(prose((ROOT / 'README.md').read_text())), (False, False))

    def test_version(self):
        env = dict(os.environ, PYTHONPATH=str(ROOT / 'src'))
        result = subprocess.run([sys.executable, '-m', 'at_uid_validation_claim_audit', '--version'], env=env, text=True, capture_output=True)
        self.assertEqual((result.returncode, result.stdout.strip()), (0, '0.1.0'))


@unittest.skipUnless(importlib.util.find_spec('stdnum'), 'python-stdnum not installed')
class LiveFacts(unittest.TestCase):
    def test_uid(self):
        from stdnum.at import uid
        from stdnum.exceptions import InvalidFormat, InvalidLength, InvalidChecksum
        for name in ('validate', 'is_valid', 'compact', 'clean', 'calc_check_digit'):
            self.assertTrue(callable(getattr(uid, name)))
        for name in ('format', 'info', 'split', 'mask', 'checksum', 'calc_check_digits', 'get_type'):
            self.assertFalse(hasattr(uid, name))
        for value in ('ATU12345675', 'U12345675', 'AT U12345675', 'ATU 12345675',
                      'atu12345675', 'ATU-12345675', 'ATU.12345675', 'ATU/12345675',
                      ' ATU12345675 ', 'ATU1234567５', 'AT U13585627'):
            expected = 'U13585627' if '13585627' in value else 'U12345675'
            with self.subTest(value=value):
                self.assertEqual(uid.compact(value), expected)
                self.assertEqual(uid.validate(value), expected)
                self.assertTrue(uid.is_valid(value))
        for exc, values in ((InvalidFormat, ('', 'ATU', '12345675', 'ATX12345675', 'ATU1234567A',
                                             'U12345A', 'ATATU12345675', 'ＡＴＵ１２３４５６７５')),
                            (InvalidLength, ('U123', 'ATU1234567', 'ATU123456750')),
                            (InvalidChecksum, ('ATU12345678', 'ATU00000000', 'ATU99999999', 'U13585626'))):
            for value in values:
                with self.subTest(value=value):
                    with self.assertRaises(exc):
                        uid.validate(value)
                    self.assertFalse(uid.is_valid(value))
        for value, expected in (('U1234567', '5'), ('U1358562', '7'), ('U0000000', '6'),
                                ('1234567', '6'), ('', '6'), ('U', '6')):
            self.assertEqual(uid.calc_check_digit(value), expected)
        with self.assertRaises(ValueError):
            uid.calc_check_digit('Ux')


if __name__ == '__main__':
    unittest.main()
