"""Include the authoritative policy files in wheels deployed with a vendor directory."""
from pathlib import Path

from setuptools import setup
from setuptools.command.build_py import build_py


class BuildWithPolicies(build_py):
    def run(self):
        super().run()
        for folder, files in self.distribution.data_files or ():
            target = Path(self.build_lib) / "finrisk" / folder
            target.mkdir(parents=True, exist_ok=True)
            for source in files:
                self.copy_file(source, str(target / Path(source).name))


setup(cmdclass={"build_py": BuildWithPolicies})
