import importlib.util
from pathlib import Path
import subprocess
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('pages_build', Path(__file__).resolve().parents[1] / 'scripts/build_pages.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class PagesBuildTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / 'repo'
        self.root.mkdir()
        self.out = Path(self.tmp.name) / 'site'
        subprocess.run(['git', 'init', '-q', str(self.root)], check=True)
        for name in ['web/index.html', 'web/js/app.js', 'data/progress.json', 'config/tracks.json', 'tests/analytics.json', '.env', 'README.md']:
            p = self.root / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(name)
        for required in module.REQUIRED_DATA:
            path = self.root / required
            path.parent.mkdir(parents=True, exist_ok=True)
            if not path.exists():
                path.write_text('{}')

        subprocess.run(['git', '-C', str(self.root), 'add', '.'], check=True)

    def test_layout(self):
        module.build(self.root, self.out)
        for path in ['index.html', 'web/index.html', 'web/js/app.js', 'data/progress.json', 'config/tracks.json', '.nojekyll']:
            self.assertTrue((self.out / path).is_file(), path)
        self.assertIn('url=web/', (self.out / 'index.html').read_text())

    def test_exclusions(self):
        (self.root / 'web/js/untracked.js').write_text('untracked')
        module.build(self.root, self.out)
        for path in ['.env', 'README.md', 'tests/analytics.json', 'web/js/untracked.js']:
            self.assertFalse((self.out / path).exists(), path)

    def test_existing_output(self):
        self.out.mkdir()
        with self.assertRaises(ValueError):
            module.build(self.root, self.out)

    def test_missing_entry(self):
        (self.root / 'web/index.html').unlink()
        with self.assertRaises(ValueError):
            module.build(self.root, self.out)

    def test_symlink_rejected(self):
        p = self.root / 'web/js/app.js'
        p.unlink()
        p.symlink_to(self.root / '.env')
        with self.assertRaises(ValueError):
            module.build(self.root, self.out)


    def test_all_required_dashboard_data(self):
        module.build(self.root, self.out)

        required = (
            'data/analytics.json',
            'data/progress.json',
            'data/commits.json',
            'config/learning.json',
            'config/repositories.json',
        )

        for name in required:
            with self.subTest(path=name):
                self.assertTrue(
                    (self.out / name).is_file()
                )

    def test_missing_required_dashboard_data(self):
        for required in module.REQUIRED_DATA:
            with self.subTest(path=str(required)):
                path = self.root / required
                subprocess.run(
                    ['git', '-C', str(self.root),
                     'rm', '--cached', str(required)],
                    check=True,
                    stdout=subprocess.DEVNULL
                )

                with self.assertRaisesRegex(
                    ValueError,
                    'Missing required dashboard data'
                ):
                    module.build(self.root, self.out)

                subprocess.run(
                    ['git', '-C', str(self.root),
                     'add', str(path)],
                    check=True
                )
