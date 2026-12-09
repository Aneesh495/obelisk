# Obelisk Python SDK

This package is a standard-library TCP client for a running Obelisk server. It
does not include or start the server. Python 3.8 or newer is required.

From this directory, install the SDK with `python -m pip install .`. The server
defaults are host `127.0.0.1` and port `7379`; configure these when constructing
the client if your server uses a different address.

```python
from obelisk import ObeliskClient

client = ObeliskClient(timeout=2.0)
print(client.host, client.port)
```

Instantiating the client does not open a connection. Call `connect()` when your
server is ready, and `close()` when finished.
