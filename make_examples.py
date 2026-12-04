"""Regenerate examples/good-site and examples/broken-site from the test fixtures."""
import os, shutil, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tests.test_shipgates import make_site  # noqa: E402
here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "examples")
for name, good in (("good-site", True), ("broken-site", False)):
    dst = os.path.join(here, name)
    shutil.rmtree(dst, ignore_errors=True)
    shutil.copytree(make_site(good), dst)
    if not good:
        open(os.path.join(dst, ".env"), "w").write("DEBUG=true\n")
print("examples regenerated")
