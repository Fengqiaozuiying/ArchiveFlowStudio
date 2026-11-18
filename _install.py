import sys

sys.path.insert(0, 'src')

from src.core.core_Modules import ModuleRegistry

ModuleRegistry.invalidate_cache()

r = ModuleRegistry()

for pkg in [
        r"dist\test_module.ygtpkg",
        r"dist\image_compressor.ygtpkg",
]:
    if input(
            f"{pkg} contains executable Python code. Only continue if trusted. Install? [y/N] "
    ).strip().lower() not in ("y", "yes"):
        continue

    ok, msg, name = r.install_module(pkg, trusted=True)
    print(f"{'✅' if ok else '❌'} {pkg.split(chr(92))[-1]}")
    print(f"   {msg}")
    print()

ModuleRegistry.invalidate_cache()
r2 = ModuleRegistry()
mods = r2.discover()
print("=== 安装后 ===")
for m in mods:
    print(f"  {m.name} ({m.source})")
