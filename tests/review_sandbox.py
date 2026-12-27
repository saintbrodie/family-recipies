"""Exercise review writes without changing the archive."""
from pathlib import Path
import sys, tempfile, os
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from server import *
with tempfile.TemporaryDirectory() as tmp:
    os.chdir(tmp)
    for p in ['benchmarks','review','cache','archive']:
        Path(p).symlink_to(ROOT/p,target_is_directory=True)
    server=ThreadingHTTPServer(('127.0.0.1',8794),Review)
    server.timeout=90
    while not history('0399'):server.handle_request()
    print('Sandbox committed',latest('0399')['revision'],flush=True)
    for n in range(6):
        server.timeout=5
        server.handle_request()
    os.chdir(ROOT)
