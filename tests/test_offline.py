import socket

from aerotwin.config import load
from aerotwin.orchestrator import run
from aerotwin.recording import AIR, stream
from aerotwin.scenarios import generate


def test_offline_seeds(monkeypatch, tmp_path):
    def no_network(*args):
        raise AssertionError("network disabled")

    monkeypatch.setattr(socket.socket, "connect", no_network)
    monkeypatch.setattr(socket, "getaddrinfo", no_network)
    base = load("configs/batch.yaml")
    base.camera = base.proxies = None

    def once(name, seed):
        base.seed = seed
        path = tmp_path / name
        case = generate(base, 1, "public")[0]
        run(case, path)
        return [r["fz_mps2"] for r in stream(path, AIR)]

    assert once("a", 1) == once("b", 1) != once("c", 2)
    assert once("c2", 2) != once("d", 3)
