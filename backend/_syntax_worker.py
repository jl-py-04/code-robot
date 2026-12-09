"""Compile submitted source without executing it inside this worker."""

import json
import sys

MAX_SOURCE_CHARACTERS = 100_000
MAX_SOURCE_BYTES = MAX_SOURCE_CHARACTERS * 4
MAX_MESSAGE_CHARACTERS = 1_000
MAX_MEMORY_BYTES = 128 * 1024 * 1024


def _apply_resource_limits() -> None:
    """Lower CPU, memory and core-dump limits on Linux."""
    if sys.platform != "linux":
        return

    import resource

    limits = (
        (resource.RLIMIT_AS, MAX_MEMORY_BYTES, MAX_MEMORY_BYTES),
        (resource.RLIMIT_CPU, 2, 3),
        (resource.RLIMIT_CORE, 0, 0),
    )

    for resource_id, soft_limit, hard_limit in limits:
        current_soft, current_hard = resource.getrlimit(resource_id)

        if current_hard != resource.RLIM_INFINITY:
            hard_limit = min(hard_limit, current_hard)

        soft_limit = min(soft_limit, hard_limit)

        if current_soft != resource.RLIM_INFINITY:
            soft_limit = min(soft_limit, current_soft)

        resource.setrlimit(resource_id, (soft_limit, hard_limit))


def main() -> int:
    """Read bounded input and return one JSON syntax result."""
    try:
        _apply_resource_limits()

        if len(sys.argv) != 2:
            return 2

        data = sys.stdin.buffer.read(MAX_SOURCE_BYTES + 1)

        if len(data) > MAX_SOURCE_BYTES:
            return 2

        source = data.decode("utf-8")

        if len(source) > MAX_SOURCE_CHARACTERS:
            return 2

        try:
            compile(
                source,
                sys.argv[1],
                mode="exec",
                dont_inherit=True,
                optimize=0,
            )

        except SyntaxError as error:
            result = {
                "is_valid": False,
                "message": error.msg[:MAX_MESSAGE_CHARACTERS],
                "line": error.lineno,
            }

        else:
            result = {
                "is_valid": True,
                "message": "No syntax errors found.",
                "line": None,
            }

        sys.stdout.write(
            json.dumps(result, ensure_ascii=True, allow_nan=False)
        )

        return 0

    except Exception:
        # The parent returns a controlled error without exposing source or paths.
        return 2


if __name__ == "__main__":
    raise SystemExit(main())