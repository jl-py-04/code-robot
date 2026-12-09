"""Define shared limits for source checks and file uploads."""

MAX_SOURCE_CHARACTERS = 100_000
MAX_UPLOAD_BYTES = 1_000_000
MAX_UPLOAD_REQUEST_BYTES = MAX_UPLOAD_BYTES + 16_384

# A Unicode character can require two escaped UTF-16 code units in JSON.
MAX_JSON_REQUEST_BYTES = MAX_SOURCE_CHARACTERS * 12 + 16_384