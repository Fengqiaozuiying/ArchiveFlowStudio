import sys

sys.path.insert(0, 'src')

from src.core import LogArchiveManager, AppConfig, CCTasks, convert_image
from src.core.core_Modules import ModuleRegistry
from src.utils.animate import animate
import inspect

sig = inspect.signature(LogArchiveManager.__init__)
params = list(sig.parameters.keys())
print(f'[OK] LogArchiveManager.__init__ params: {params}')
assert 'config_path' not in params
assert 'argv' not in params
assert 'config' in params

r = ModuleRegistry()
mods = r.discover()
print(f'[OK] Discovered {len(mods)} modules:')
for m in mods:
    print(f'     - {m.name} (order={m.order})')

ic = r.get('image_conversion')
print(f'[OK] image_conversion.settings: {[s.key for s in ic.settings]}')

a = animate([chr(0x25B6), chr(0x25C0), chr(0x25B2), chr(0x25BC)])
print(f'[OK] animate next2: {a.next2()}')

src = open('src/core/core_Modules/file_CDC.py', encoding='utf-8').read()
assert "'cv'" in src
assert 'convert_image' in src
print('[OK] file_CDC has cv action + convert_image import')

print('\n===== ALL CHECKS PASSED =====')
