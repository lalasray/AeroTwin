from aerotwin.cli import doctor


def test_install():
    info = doctor()
    assert info["free_bytes"] > 0
    assert all(info["packages"][k] for k in ("aerotwin", "numpy", "pydantic", "pyyaml"))
