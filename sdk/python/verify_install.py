from importlib.metadata import distribution
from pathlib import Path

from obelisk import ObeliskClient, __version__


def main():
    dist = distribution("obelisk-db")
    assert __version__ == dist.version
    assert dist.metadata["Description-Content-Type"] == "text/markdown"
    assert dist.metadata["Description"].startswith("# Obelisk Python SDK\n")
    notices = [
        dist.locate_file(path) for path in dist.files or []
        if path.as_posix().endswith(".dist-info/licenses/LICENSE")
    ]
    assert len(notices) == 1
    assert notices[0].read_bytes() == (Path(__file__).resolve().parent / "LICENSE").read_bytes()
    sdk = ObeliskClient(timeout=2.0)
    assert (sdk.host, sdk.port, sdk.timeout) == ("127.0.0.1", 7379, 2.0)


if __name__ == "__main__":
    main()
