# Provider URL provenance for owned originals

The optional `source.exact_url` records the provider reference supplied by the
owner. The upload remains an upload and its bytes are never fetched from that
URL. The reference appears in the owner receipt as
`source.location.exact_url` only when supplied. Existing receipts retain their
original shape. The same stored reference flows into scientific source records.

The API accepts HTTPS URLs without credentials, fragments, nonstandard ports,
whitespace or backslashes. The browser checks the same constraints before
submission. A reference does not establish permission to redistribute or
scientific validity. The independent rights declaration and private-storage
attestation remain mandatory.

Focused evidence: `tests/api/test_source_url.py` exercises invalid references,
authenticated upload, receipt retrieval and unchanged original bytes.
`frontend/src/test/upload-metadata.test.ts` checks declaration handling.
