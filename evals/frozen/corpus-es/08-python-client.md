# Brisal 0.4 — Python client example

This example targets the [fictional Brisal HTTP API](03-http-api.md), not
Docvernia. It uses Python 3.12's standard library, makes no provider calls and
needs no API key. It cannot work until a server implementing that contract exists.
Do not execute it as part of the corpus verification.

## Create one notice

```python
import json
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener

BASE_URL = "http://127.0.0.1:7310"
opener = build_opener(ProxyHandler({}))  # Do not use ambient proxies.
payload = {"title": "Comprobar ventilación", "body": "Aviso ficticio de prueba"}
request = Request(
    f"{BASE_URL}/v1/notices",
    data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
    headers={"Content-Type": "application/json"},
    method="POST",
)

try:
    with opener.open(request, timeout=5) as response:
        notice = json.load(response)
        print(notice["id"], notice["state"])
except HTTPError as error:
    print(error.code, error.read().decode("utf-8"))
except URLError:
    # A POST might have committed before a connection failed. Inspect, don't retry.
    print("Connection failed; inspect the notice list before repeating POST.")
```

The five-second timeout is a client socket timeout, not a documented server
processing-time guarantee. The API returns 201 and a notice in state `open`.
This client does not automatically retry creation.

## Read the next page

```python
from urllib.parse import urlencode

# Continue using opener and BASE_URL from the previous example.
query = urlencode({"after": 18, "page_size": 10, "state": "open"})
with opener.open(f"{BASE_URL}/v1/notices?{query}", timeout=5) as response:
    page = json.load(response)
print(page["items"], page["next_after"])
```

The `after=18` cursor is illustrative: only IDs strictly greater than 18 can appear.
An empty items list ends pagination, even when the previous page had a non-null
next_after. There is no snapshot guarantee across requests. To close notice 18,
use POST `/v1/notices/18/close` with an empty body. No token header is required.

For valid field sizes and byte quotas see [limits](06-limits.md). For status codes
such as 409 and 422 see [errors](05-errors.md).
