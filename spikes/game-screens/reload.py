"""How long each small library takes to build again after an edit, and how big it is."""
import pathlib, statistics, subprocess, sys, time
here = pathlib.Path(__file__).parent
out = here / 'target'
out.mkdir(exist_ok=True)
print('library | first build s | after an edit s | MB')
for name in ['data', 'drawn']:
    lib, times = here / 'libs' / name, []
    source = lib / 'src/lib.ct'
    before = source.read_text(encoding='utf-8')
    try:
        for i in range(5):
            source.write_text(before + f'\npriv const EDIT: i32 = {i}\n', encoding='utf-8', newline='\n')
            start = time.perf_counter()
            subprocess.run(['carrot', 'build', str(lib), '-o', str(out / f'{name}.dll')], check=True, capture_output=True)
            times.append(time.perf_counter() - start)
    finally:
        source.write_text(before, encoding='utf-8', newline='\n')
    size = (out / f'{name}.dll').stat().st_size / 1e6
    print(f'{name} | {times[0]:.1f} | {statistics.median(times[1:]):.1f} | {size:.1f}')
