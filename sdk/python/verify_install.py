from importlib.metadata import distribution
from pathlib import Path
from unittest.mock import Mock

from obelisk import ObeliskClient, __version__
from obelisk.exceptions import ObeliskTransactionError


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


def verify_transaction_read_scope():
    client = ObeliskClient()
    client.get = Mock(return_value="value")
    client.execute_command = Mock(return_value="OK")
    for finish in ("commit", "rollback"):
        transaction = client.transaction()
        for should_be_active in (False, True, False):
            if should_be_active:
                transaction.begin()
                assert transaction.get("key") == "value"
                getattr(transaction, finish)()
                continue
            reads = client.get.call_count
            try:
                transaction.get("key")
            except ObeliskTransactionError:
                pass
            else:
                raise AssertionError("inactive transaction sent a read")
            assert client.get.call_count == reads


if __name__ == "__main__":
    main()
    verify_transaction_read_scope()
