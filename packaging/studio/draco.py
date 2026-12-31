"""Stage and validate the native Draco provider built from the Carrot pin.

Only an explicitly supplied same-host build is staged. Source notices come
from the same immutable compiler revision, never an inferred license.
"""
import ctypes
from pathlib import Path

NAMES = {"linux-x64": "libcarrot_draco.so", "macos-arm64": "libcarrot_draco.dylib", "windows-x64": "carrot_draco.dll"}
NOTICES = {"LICENSE-DRACO": "LICENSE-DRACO", "NOTICE-DRACO.md": "NOTICE.md"}
SYMBOLS = ("carrot_draco_decode_v1",)  # allocation helpers are browser-only


def verify(provider):
    provider = Path(provider)
    if not provider.is_file() or provider.is_symlink() or not 0 < provider.stat().st_size <= 64 * 1024 * 1024:
        raise ValueError(f"not a bounded regular Draco provider: {provider}")
    try:
        lib = ctypes.CDLL(str(provider.resolve(strict=True)))
        for name in SYMBOLS:
            getattr(lib, name)
    except (OSError, AttributeError) as error:
        raise ValueError(f"Draco provider lacks target native ABI: {provider.name}") from error
    return provider


def stage(provider, platform, compiler, revision, output, tracked, checked_copy):
    """The provider and its original notices are one optional component."""
    name = NAMES[platform]
    if Path(provider).name != name:
        raise ValueError(f"expected {name}")
    provider = verify(provider)
    target = output / "toolchain/lib"
    checked_copy(provider, target / name)
    for shipped, source in NOTICES.items():
        # tracked() returns the exact pinned blob under the requested path.
        original = f"crates/carrot_draco_provider/{source}"
        dest = target / shipped
        data_dir = output / ".stage-draco-notice"
        tracked(compiler, data_dir, [original], strip="crates/carrot_draco_provider", revision=revision)
        checked_copy(data_dir / source, dest)
        (data_dir / source).unlink()
        data_dir.rmdir()
    return target / name
