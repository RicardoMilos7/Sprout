import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from unsafe_inventory import inspect


class UnsafeInventory(unittest.TestCase):
    def test_scans_real_blocks_only(self):
        text = '''// unsafe {
r##" a fake unsafe { quote " and newline
unsafe {"##
"unsafe {{"
/* unsafe { */ 'outer: for _ in 0..1 {
    let l = '{'
    // SAFETY: local value stays live.
    unsafe /* between tokens */ { read() }
}'''
        self.assertEqual(inspect(text), (1, []))

    def test_interpolation_is_code_and_reports_right_line(self):
        text = '''fn f() {
    println("literal {{ then {if yes { unsafe { x() } } else { 0 }}")
}'''
        self.assertEqual(inspect(text), (1, [2]))

    def test_inside_comment_and_multiple_sites(self):
        self.assertEqual(inspect("unsafe { // SAFETY: abc\n f()\n}\nunsafe\n{\n // SAFETY: xyz\n}\nunsafe { f() }"), (3, [8]))
        self.assertEqual(inspect("unsafe fn f() {}\nunsafe impl X {}\n// SAFETY:\nunsafe {}"), (1, [4]))


if __name__ == "__main__":
    unittest.main()
