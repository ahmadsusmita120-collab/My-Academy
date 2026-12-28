"""Offline guardrails for the public release."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from tools import compliance as c


class ReleaseNotices(TestCase):
    def test_pdfium_binary_and_notices(self):
        import pypdfium2_raw
        from importlib.metadata import distribution
        c.check_digest(Path(pypdfium2_raw.__file__).with_name('pdfium.dll'),c.PDFIUM_DLL)
        dep=distribution('pypdfium2')
        self.assertIn('pypdfium2=='+dep.version,(c.ROOT/'requirements.txt').read_text())
        self.assertIn('pypdfium2 '+dep.version,(c.ROOT/'THIRD_PARTY.md').read_text(encoding='utf8'))
        self.assertTrue(any(f.name=='pdfium.txt' for f in dep.files))

    def test_scope(self):
        mit = (c.ROOT / 'LICENSE').read_text(encoding='utf8')
        self.assertIn('MIT License', mit)
        self.assertIn('Copyright (c) 2026 FARZIFY', mit)
        self.assertIn('ASSETS.md', (c.ROOT / 'README.md').read_text(encoding='utf8'))
        self.assertIn('FARZIFY', (c.ROOT / 'ASSETS.md').read_text(encoding='utf8'))

    def test_versioned_sources(self):
        req = (c.ROOT / 'requirements.txt').read_text()
        notices = (c.ROOT / 'THIRD_PARTY.md').read_text(encoding='utf8')
        for dep in ('PySide6_Essentials', 'shiboken6'):
            self.assertIn(f'{dep}=={c.QT}', req)
        self.assertEqual(len(c.pins()), 5)
        for name, digest in c.pins().items():
            self.assertRegex(digest, r'^[a-f0-9]{64}$')
            self.assertIn(c.source_url(name), notices)
        with self.assertRaises(ValueError):
            c.source_url('../extra.tar.xz')

    def test_bad_cache_fails_closed(self):
        with TemporaryDirectory() as directory, patch.object(c, 'CACHE', Path(directory)):
            name, digest = next(iter(c.pins().items()))
            (c.CACHE / name).write_bytes(b'incomplete')
            with self.assertRaises(ValueError):
                c.obtain(name, digest)

    def test_offline_guide_and_runtime(self):
        guide = (c.ROOT / 'docs' / 'START-FA.html').read_text(encoding='utf8')
        self.assertIn('Copyright (c) 2026 FARZIFY', guide)
        self.assertIn('MSVCP140', guide)
        self.assertIn('VCRUNTIME140', guide)
        quick = (c.ROOT / 'docs' / 'QUICKSTART_FA.txt').read_text(encoding='utf8')
        self.assertIn('https://aka.ms/vc14/vc_redist.x64.exe', quick)
