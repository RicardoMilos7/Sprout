import hashlib
import json
import os
import platform
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import archives
import stage


class StageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.src = self.root / 'repo'; self.src.mkdir()
        self.out = self.root / 'out'; self.out.mkdir()
        self.git('init', '-q')

    def git(self, *args):
        return subprocess.check_output(['git', '-C', self.src, '-c', 'core.autocrlf=false',
                                        '-c', 'user.name=local', '-c', 'user.email=test@invalid', *args])

    def git_into(self, repo, *args):
        return subprocess.check_output(['git', '-C', str(repo), '-c', 'core.autocrlf=false',
                                        '-c', 'user.name=local', '-c', 'user.email=test@invalid', *args])

    def test_extract_committed_blobs_only(self):
        packages = self.src / 'packages'; packages.mkdir()
        (packages / 'fixture.ct').write_bytes(b'committed\x00bytes\n')
        self.git('add','packages'); self.git('commit','-qm','snapshot')
        (packages / 'fixture.ct').write_text('local edit')
        (packages / 'secret.txt').write_text('not tracked')
        stage.tracked(self.src, self.out, ['packages'], strip='packages')
        self.assertEqual(list(self.out.iterdir()), [self.out / 'fixture.ct'])
        self.assertEqual((self.out / 'fixture.ct').read_bytes(), b'committed\x00bytes\n')

    def test_pinned_committed_snapshot_does_not_move_with_branch(self):
        source=self.src/'README.md'
        source.write_text('snapshot')
        self.git('add','README.md'); self.git('commit','-qm','first')
        original=self.git('rev-parse','HEAD^{commit}').decode().strip()
        source.write_text('newer')
        self.git('add','README.md'); self.git('commit','-qm','next')
        stage.tracked(self.src,self.out,['README.md'],revision=original)
        self.assertEqual((self.out/'README.md').read_text(),'snapshot')

    @unittest.skipIf(os.name == 'nt', 'local Windows symlink creation may require privileges')
    def test_never_follows_a_tracked_symlink(self):
        (self.src / 'link').symlink_to('outside-repo')
        self.git('add','link'); self.git('commit','-qm','link')
        with self.assertRaisesRegex(ValueError, 'unsupported tracked'):
            stage.tracked(self.src, self.out, ['link'])
        self.assertFalse(any(self.out.iterdir()))

    def test_rejects_bad_versions(self):
        for v in ['v0.1.0','01.1.0','0.1','0.1.0/escape','0.1.0\n','0.１.0','latest','0.1.0-rc.01','0.1.0+build','0.1.0-rc..2','0.1.0-'+('a'*128)]:
            with self.subTest(v=v), self.assertRaises(ValueError):
                stage.version(v)
        self.assertEqual(stage.version('1.2.3-rc.1'), '1.2.3-rc.1')

    def test_rejects_mismatched_pin(self):
        pin={'version':'0.13.1','commit':'a'*40,'llvm_series':'23.1'}
        good='carrot 0.13.1\ncommit: aaaaaaaaaaaa\nllvm: 23.1.9\n'
        with patch.object(stage.sp,'check_output',return_value=good):
            self.assertEqual(stage.receipt('carrot',pin)['llvm'],'23.1.9')
        for bad in [good.replace('aaaa','bbbb'),good.replace('23.1.9','23.2.0'),good.replace('0.13.1','0.13.2')]:
            with patch.object(stage.sp,'check_output',return_value=bad), self.assertRaises(ValueError):
                stage.receipt('carrot',pin)

    def test_seeded_stage_includes_portable_engine_notices_checksums_and_archives(self):
        actual = platform.machine().lower()
        if actual == 'x86_64' and sys.platform == 'win32':
            actual = 'amd64'
        if actual == 'aarch64':
            actual = 'arm64'
        selected = next((key for key, (family, arch, _) in stage.PLATFORMS.items()
                         if family == sys.platform and arch == actual), None)
        if selected is None:
            self.skipTest('no Studio platform for this host')
        family, _, graphics_name = stage.PLATFORMS[selected]
        compiler_src = self.root / 'carrot'
        compiler_src.mkdir()
        self.git_into(compiler_src, 'init', '-q')
        files = {
            'LICENSE': b'Carrot MIT\n',
            'std/main.ct': b'// std\n',
            'packages/gpu/native/LICENSE.MIT': b'MIT\n',
            'packages/gpu/native/LICENSE.APACHE': b'Apache\n',
            'packages/gpu/native/LICENSE.webgpu': b'WebGPU\n',
            'packages/radish/native/LICENSE.accesskit': b'AccessKit\n',
            'packages/fonts/LICENSE-INTER.txt': b'Inter\n',
            'packages/fonts/LICENSE-DEJAVU.txt': b'DejaVu\n',
            'packages/unicode/LICENSE-UNICODE.txt': b'Unicode\n',
        }
        for name, data in files.items():
            path = compiler_src / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        self.git_into(compiler_src, 'add', '.')
        self.git_into(compiler_src, 'commit', '-qm', 'compiler pin')
        compiler_rev = self.git_into(compiler_src, 'rev-parse', 'HEAD^{commit}').decode().strip()
        engine_files = {
            'carrot.toml': b'[workspace]\n',
            'carrot.lock': b'version = 1\n',
            'toolchain/carrot.json': json.dumps({'commit': compiler_rev, 'version': '0.14.0',
                                                  'llvm_series': '23.1'}).encode(),
            'toolchain/accesskit.json': b'{}\n',
            'packages/game/carrot.toml': b'[package]\nname = "sprout_game"\nversion = "0.1.0"\n',
            'packages/physics/licenses/Jolt-MIT.txt': b'Jolt MIT\n',
            'packages/export/src/licenses/AccessKit-chromium.txt': b'Chromium\n',
            'cli/README.md': b'cli\n',
            'games/README.md': b'games\n',
            'editor/desktop/carrot.toml': b'[package]\nname = "sprout_studio"\nversion = "0.1.0"\n',
            'spikes/README.md': b'spikes\n',
            'cmake/README.md': b'cmake\n',
            'docs/README.md': b'docs\n',
            'skills/README.md': b'skills\n',
            'README.md': b'Sprout\n',
            'ENGINE.md': b'Engine\n',
            'LICENSE': b'Sprout MIT\n',
            'LICENSES/README.md': b'licenses\n',
            'NOTICE': b'notice\n',
            'packaging/studio/notices/README.md': b'notices\n',
        }
        for name, data in engine_files.items():
            path = self.src / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        self.git('add', '.')
        self.git('commit', '-qm', 'engine tree')
        artifacts = self.root / 'artifacts'
        artifacts.mkdir()
        paths = {}
        for name in ('studio', 'cli', 'launcher', 'compiler', 'LLVM-C.dll', stage.windows_runtime.NAME):
            paths[name] = artifacts / name
            paths[name].write_bytes(('binary ' + name).encode())
        paths['graphics'] = artifacts / graphics_name
        paths['graphics'].write_bytes(b'binary graphics')
        paths['reader'] = artifacts / stage.READERS[selected]
        paths['reader'].write_bytes(b'binary reader')
        physics = artifacts / 'physics'
        physics.mkdir()
        for name in (('sprout_physics2d.lib', 'Jolt.lib') if family == 'win32'
                     else ('libsprout_physics2d.a', 'libJolt.a')):
            (physics / name).write_bytes(b'native lib')
        out = self.root / 'sdk'
        events = []

        def fake_finalize(payload, native_env=None):
            events.append(('finalize', payload))
            self.assertTrue((payload / archives.PORTABLE_ENGINE / 'packages/game/carrot.toml').is_file())
            sources = json.loads((payload / 'licenses/sources.json').read_text(encoding='utf-8'))
            self.assertIn('sprout-engine', {row['component'] for row in sources})
            self.assertIn('carrot', {row['component'] for row in sources})
            for row in sources:
                data = (payload / row['file']).read_bytes()
                self.assertEqual(hashlib.sha256(data).hexdigest(), row['sha256'])
            libraries = payload / archives.STORE / 'libraries'
            libraries.mkdir(parents=True)
            (libraries / 'sprout_game-0123456789abcdef.ctlib').write_bytes(b'checked')
            (libraries / 'sprout_game-0123456789abcdef-12345678.a').write_bytes(b'native')
            marker = json.loads((payload / archives.INSTALL).read_text(encoding='utf-8'))
            marker.pop('seedEngineLibraryArchives', None)
            marker['engineLibraryArchives'] = True
            (payload / archives.INSTALL).write_text(json.dumps(marker), encoding='utf-8')

        args = SimpleNamespace(
            platform=selected, version='0.1.0', output=out, engine=self.src,
            carrot_source=compiler_src, studio=paths['studio'], cli=paths['cli'],
            launcher=paths['launcher'], compiler=paths['compiler'],
            graphics=paths['graphics'], reader=paths['reader'], physics=physics,
            llvm_dll=paths['LLVM-C.dll'] if family == 'win32' else None,
            runtime_dll=paths[stage.windows_runtime.NAME] if family == 'win32' else None,
            draco=None, dxc_redist=None, seed_libraries=True,
        )
        with patch.object(stage, 'receipt', return_value={'llvm': '23.1.9'}), \
                patch.object(stage, 'finalize', side_effect=fake_finalize), \
                patch.object(stage.windows_runtime, 'check', lambda payload: None):
            result = stage.stage(args)
        self.assertEqual(result, out)
        self.assertTrue((out / archives.PORTABLE_ENGINE / 'packages/game/carrot.toml').is_file())
        self.assertTrue((out / archives.PORTABLE_ENGINE / 'games/README.md').is_file())
        self.assertEqual((out / archives.PORTABLE_ENGINE / 'LICENSE').read_bytes(), b'Sprout MIT\n')
        sources = json.loads((out / 'licenses/sources.json').read_text(encoding='utf-8'))
        self.assertTrue(sources)
        for row in sources:
            self.assertEqual(hashlib.sha256((out / row['file']).read_bytes()).hexdigest(), row['sha256'])
        marker = json.loads((out / archives.INSTALL).read_text(encoding='utf-8'))
        self.assertEqual(marker['engineCommit'], self.git('rev-parse', 'HEAD^{commit}').decode().strip())
        self.assertEqual(marker['compilerCommit'], compiler_rev)
        self.assertEqual(marker['platform'], selected)
        if family == 'linux':
            self.assertEqual(len(events), 1)
            self.assertTrue(marker['engineLibraryArchives'])
            self.assertTrue((out / archives.STORE / 'libraries/sprout_game-0123456789abcdef.ctlib').is_file())
        else:
            self.assertEqual(events, [])
            self.assertTrue(marker['seedEngineLibraryArchives'])
            self.assertNotIn('engineLibraryArchives', marker)

    def test_existing_destination_is_never_overwritten(self):
        p=self.out/'already';p.write_text('original')
        with self.assertRaisesRegex(ValueError,'duplicate release'):
            stage.checked_copy(p,p)
        self.assertEqual(p.read_text(),'original')

if __name__ == '__main__':
    unittest.main()
