# Brisal 0.4 — limits and scope

These limits belong to Brisal, a fictional project. **They are not Docvernia's file,
context or question limits.** In Brisal 0.4 they are constants:
they are not changed from the TOML or environment variables.

## Input quotas

| Field/resource | Limit | Result when exceeded |
| --- | --- | --- |
| title | 1–120 Unicode characters after trim | 422 VALIDATION_ERROR |
| body | 0–4000 Unicode characters, no trim | 422 VALIDATION_ERROR |
| HTTP body | 16384 bytes (16 KiB), including JSON/whitespace | 413 PAYLOAD_TOO_LARGE |
| Stored notices | 500 between open and closed | 409 CAPACITY_REACHED when creating the 501st |
| page_size | 1–50; default 10 | 422 VALIDATION_ERROR |
| after | Integer >= 0; default 0 | 422 VALIDATION_ERROR |

A Unicode character here is a code point, not a byte nor a visual grapheme.
For example, a precomposed `é` takes one character and two UTF-8 bytes. The service does not
normalize Unicode. It does not silently truncate titles or bodies: it rejects them.

```text
"é" * 120  -> valid title (120 characters, 240 UTF-8 bytes)
"a" * 121  -> 422 VALIDATION_ERROR
page_size=51 -> 422 VALIDATION_ERROR
```

The 500 quota also counts closed notices. There is no deletion or automatic
cleanup; closing a notice does not recover capacity. The per-request maximum may
reject a body that is valid in characters if its JSON exceeds the byte limit.

## Supported scope

Brisal binds only to 127.0.0.1. It has no login or access-control layer: other
local processes can call it. Data at rest is plain SQLite text; it must not hold
secrets or personal data. There is no browser UI, CORS integration, attachment
upload, full-text search, reopening, deletion or cross-instance replication.

Manual backup of a stopped instance is documented in [operations](07-operations.md).
This is not a high-availability design or a claim of durability under every
hardware failure. No production performance measurements are provided.

## Deliberately unsupported topics

The corpus does not define prices or commercial licenses, SLAs, Kubernetes
deployment, SAML integration, migration between schemas or a requests-per-second
benchmark. A question that requires that data cannot be answered with these sources.
Mentioning a topic as absent does not document its implementation or its values.
