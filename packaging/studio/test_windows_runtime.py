import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

import windows_runtime


@unittest.skipUnless(sys.platform=='win32','reads the libraries of Windows itself')
class WindowsRuntimeTests(unittest.TestCase):
    system=Path(os.environ.get('SystemRoot','C:/Windows'))/'System32'

    def test_reads_what_a_library_loads(self):
        names=[n.lower() for n in windows_runtime.imports(self.system/'vcruntime140_1.dll')]
        self.assertIn('vcruntime140.dll',names)

    def test_a_package_without_the_runtime_is_refused(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);(root/'lib').mkdir()
            shutil.copyfile(self.system/'vcruntime140_1.dll',root/'lib/some.dll')
            # Elsewhere in the package does not help: Windows looks beside the program.
            shutil.copyfile(self.system/'vcruntime140.dll',root/'vcruntime140.dll')
            with self.assertRaisesRegex(ValueError,r'lib/some.dll needs VCRUNTIME140.dll'): windows_runtime.check(root)
            shutil.copyfile(self.system/'vcruntime140.dll',root/'lib/vcruntime140.dll')
            windows_runtime.check(root)

    def test_the_copy_to_pass_on_is_microsofts(self):
        try: found=windows_runtime.find()
        except ValueError: self.skipTest('no Visual C++ build tools here')
        self.assertIn('Redist',found.parts)


if __name__=='__main__': unittest.main()
