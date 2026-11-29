import os, sys, importlib.util
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = "/tmp/rt/home"; os.makedirs("/tmp/rt/home/Documents", exist_ok=True)
def load(path="/home/claude/rubenium/Rubenium.py"):
    spec = importlib.util.spec_from_file_location("rbapp", path)
    m = importlib.util.module_from_spec(spec)
    sys.modules["rbapp"] = m
    spec.loader.exec_module(m)
    return m
