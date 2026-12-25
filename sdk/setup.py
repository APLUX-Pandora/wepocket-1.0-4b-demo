from pathlib import Path
import shutil
from setuptools import Distribution, find_packages, setup
from setuptools.command.build_py import build_py
from wheel.bdist_wheel import bdist_wheel

ROOT = Path(__file__).parent


class Build(build_py):
    def run(self):
        assets = ROOT / "lib" if (ROOT / "lib/libwepocket_4b.so").is_file() else ROOT
        library = assets / "libwepocket_4b.so"
        if not library.is_file():
            raise RuntimeError("Missing sdk/lib/libwepocket_4b.so")
        with library.open("rb") as stream:
            header = stream.read(20)
        if header[:6] != b"\x7fELF\x02\x01" or int.from_bytes(header[18:20], "little") != 183:
            raise RuntimeError("libwepocket_4b.so must be a 64-bit little-endian AArch64 ELF")
        super().run()
        dst = Path(self.build_lib) / "_wepocket_4b_native"
        if dst.exists():
            shutil.rmtree(dst)
        dst.mkdir()
        (dst / "__init__.py").write_text('"""Native WePocketModel1.0-4B PNPU runtime assets."""\n')
        shutil.copy2(library, dst / library.name)
        for sub in ("pnpu", "ffmpeg"):
            sdir = assets / sub
            if sdir.is_dir() and not sdir.is_symlink():
                shutil.copytree(sdir, dst / sub, dirs_exist_ok=True, symlinks=True)


class Binary(Distribution):
    def has_ext_modules(self):
        return True


class Wheel(bdist_wheel):
    def get_tag(self):
        return ("py3", "none", "linux_aarch64")


setup(
    packages=find_packages("python"),
    package_dir={"": "python"},
    cmdclass={"build_py": Build, "bdist_wheel": Wheel},
    distclass=Binary,
)
