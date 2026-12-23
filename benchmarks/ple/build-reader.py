"""Cross-build the native Windows probe from an existing Strata source checkout under WSL."""
import argparse
from pathlib import Path
import subprocess
import tempfile

ap = argparse.ArgumentParser()
ap.add_argument('source', type=Path, help='Strata repository root')
ap.add_argument('output', type=Path)
ap.add_argument('--compiler', default='x86_64-w64-mingw32-g++-posix')
a = ap.parse_args()
engine = a.source.resolve() / 'engine'
src = engine / 'src'
files = [src / (p + '.cpp') for p in ['kernels/ngram', 'ngram/ple_reader', 'platform/direct_file',
                                     'platform/memory', 'artifact/dequant']]
with tempfile.TemporaryDirectory() as temp:
    geometry = Path(temp) / 'strata/core/geometry_selected.hpp'
    geometry.parent.mkdir(parents=True)
    geometry.write_text('#include "strata/core/geometries/q4_lite.hpp"\n')
    subprocess.run([a.compiler, '-std=c++17', '-O2', '-mavx2', '-mfma', '-static',
                    '-ffunction-sections', '-fdata-sections', '-DNOMINMAX', '-I' + temp,
                    '-I' + str(engine / 'include'), '-I' + str(src),
                    Path(__file__).resolve().with_name('reader.cpp'), *files, '-Wl,--gc-sections',
                    '-o', a.output, '-lpsapi', '-ladvapi32'], check=True)