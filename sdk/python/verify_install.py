from importlib.metadata import distribution
from pathlib import Path
from unittest.mock import Mock, patch

from obelisk import ObeliskClient, __version__
from obelisk.exceptions import ObeliskConnectionError, ObeliskTransactionError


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


def verify_rollback_requires_acknowledgement():
    client = ObeliskClient()
    client.execute_command = Mock(side_effect=["OK", "NOT ROLLED BACK", "OK"])
    transaction = client.transaction().begin()
    try:
        transaction.rollback()
    except ObeliskTransactionError as error:
        assert "NOT ROLLED BACK" in str(error)
    else:
        raise AssertionError("unexpected rollback response was treated as success")
    assert transaction.is_active and not transaction.rolled_back
    transaction.rollback()
    assert not transaction.is_active and transaction.rolled_back
    transaction.rollback()
    assert client.execute_command.call_count == 3


def verify_failed_connection_closes_socket():
    failed_socket = Mock()
    failed_socket.connect.side_effect = ConnectionRefusedError("refused")
    replacement = Mock()
    client = ObeliskClient()
    with patch("obelisk.client.socket.socket", side_effect=[failed_socket, replacement]):
        try:
            client.connect()
        except ObeliskConnectionError as exc:
            assert "refused" in str(exc)
        else:
            raise AssertionError("connection refusal was not reported")
        failed_socket.close.assert_called_once_with()
        assert client.connect() is client
        client.close()
        replacement.close.assert_called_once_with()


if __name__ == "__main__":
    main()
    verify_transaction_read_scope()
    verify_rollback_requires_acknowledgement()
    verify_failed_connection_closes_socket()
