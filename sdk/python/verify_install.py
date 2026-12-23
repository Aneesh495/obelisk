from importlib.metadata import distribution
from pathlib import Path
from unittest.mock import Mock, patch

from obelisk import ObeliskClient, __version__
from obelisk.exceptions import ObeliskConnectionError, ObeliskTransactionError


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def main():
    dist = distribution("obelisk-db")
    require(__version__ == dist.version, "SDK import version does not match wheel metadata")
    require(dist.metadata["Description-Content-Type"] == "text/markdown", "wheel description must be Markdown")
    require((dist.metadata["Description"] or "").startswith("# Obelisk Python SDK\n"), "wheel description is missing the SDK README")
    notices = [
        dist.locate_file(path) for path in dist.files or []
        if path.as_posix().endswith(".dist-info/licenses/LICENSE")
    ]
    require(len(notices) == 1, "wheel must contain exactly one license notice")
    require(notices[0].read_bytes() == (Path(__file__).resolve().parent / "LICENSE").read_bytes(), "installed license differs from source")
    sdk = ObeliskClient(timeout=2.0)
    require((sdk.host, sdk.port, sdk.timeout) == ("127.0.0.1", 7379, 2.0), "installed client defaults changed")


def verify_transaction_read_scope():
    client = ObeliskClient()
    client.get = Mock(return_value="value")
    client.execute_command = Mock(return_value="OK")
    for finish in ("commit", "rollback"):
        transaction = client.transaction()
        for should_be_active in (False, True, False):
            if should_be_active:
                transaction.begin()
                require(transaction.get("key") == "value", "active transaction did not return the stored value")
                getattr(transaction, finish)()
                continue
            reads = client.get.call_count
            try:
                transaction.get("key")
            except ObeliskTransactionError:
                pass
            else:
                raise AssertionError("inactive transaction sent a read")
            require(client.get.call_count == reads, "inactive transaction sent a read")


def verify_rollback_requires_acknowledgement():
    client = ObeliskClient()
    client.execute_command = Mock(side_effect=["OK", "NOT ROLLED BACK", "OK"])
    transaction = client.transaction().begin()
    try:
        transaction.rollback()
    except ObeliskTransactionError as error:
        require("NOT ROLLED BACK" in str(error), "rollback error omitted the server response")
    else:
        raise AssertionError("unexpected rollback response was treated as success")
    require(transaction.is_active and not transaction.rolled_back, "rejected rollback changed the transaction state")
    transaction.rollback()
    require(not transaction.is_active and transaction.rolled_back, "acknowledged rollback did not finish the transaction")
    transaction.rollback()
    require(client.execute_command.call_count == 3, "finished rollback sent another command")


def verify_failed_connection_closes_socket():
    failed_socket = Mock()
    failed_socket.connect.side_effect = ConnectionRefusedError("refused")
    replacement = Mock()
    client = ObeliskClient()
    with patch("obelisk.client.socket.socket", side_effect=[failed_socket, replacement]):
        try:
            client.connect()
        except ObeliskConnectionError as exc:
            require("refused" in str(exc), "connection error omitted the reason")
        else:
            raise AssertionError("connection refusal was not reported")
        failed_socket.close.assert_called_once_with()
        require(client.connect() is client, "retry did not connect the original client")
        client.close()
        replacement.close.assert_called_once_with()


def verify_response_boundaries():
    import socket
    from obelisk.protocol import ProtocolCodec
    from obelisk.exceptions import ObeliskProtocolError

    def read(frame):
        reader, writer = socket.socketpair()
        with reader, writer:
            writer.sendall(frame)
            writer.shutdown(socket.SHUT_WR)
            return ProtocolCodec.read_response(reader)

    for frame, expected in ((b"+OK\r\n", "OK"), (b"$0\r\n\r\n", ""),
                            (b"$-1\r\n", None), (b"*-1\r\n", None),
                            (b"*2\r\n:2\r\n+yes\r\n", [2, "yes"])):
        require(read(frame) == expected, "valid server reply changed")
    for frame in (b"+OK", b":123", b"$-2\r\n\r\n", b"*-2\r\n",
                  b"*2\r\n+OK\r\n+partial", b"$3\r\nxy"):
        try:
            read(frame)
        except ObeliskProtocolError:
            continue
        raise AssertionError(f"accepted malformed reply {frame!r}")



if __name__ == "__main__":
    main()
    verify_transaction_read_scope()
    verify_rollback_requires_acknowledgement()
    verify_failed_connection_closes_socket()
    verify_response_boundaries()
