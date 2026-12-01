
"""
Persistence utilities for prepared configuration submissions.

A receipt records an existing local configuration commit so
that interrupted submissions can be inspected and resumed
without generating another branch.
"""

import json
import os
import re
import tempfile

from pathlib import Path


if __package__:

    from .configuration import (
        ConfigurationError,
        CONFIGURATION_TARGET,
        reject_duplicate_keys,
        reject_invalid_constant
    )

else:

    from configuration import (
        ConfigurationError,
        CONFIGURATION_TARGET,
        reject_duplicate_keys,
        reject_invalid_constant
    )


RECEIPT_SCHEMA_VERSION = 1

REQUIRED_FIELDS = {
    "repository",
    "base_branch",
    "base_commit",
    "submission_branch",
    "commit",
    "base_fingerprint",
    "proposed_fingerprint",
    "changed_files"
}

OPTIONAL_FIELDS = {
    "pushed",
    "pull_request_created",
    "local_commit_created",
    "submission_branch_created",
    "reused_existing_commit",
}

COMMIT_PATTERN = re.compile(r"[a-f0-9]{40}")

FINGERPRINT_PATTERN = re.compile(r"[a-f0-9]{64}")

BRANCH_PATTERN = re.compile(
    r"configuration/(?:"
    r"update-[0-9]{8}-[0-9]{6}-[a-f0-9]{12}"
    r"|"
    r"submission-[a-f0-9]{64}"
    r")"
)


class ConfigurationReceiptError(ConfigurationError):

    """Raised when a submission receipt is invalid."""


def validate_prepared_receipt(prepared):

    if not isinstance(prepared, dict):

        raise ConfigurationReceiptError(
            "Prepared submission must be an object"
        )

    missing = REQUIRED_FIELDS - prepared.keys()

    if missing:

        raise ConfigurationReceiptError(
            "Missing prepared submission fields: "
            + ", ".join(sorted(missing))
        )

    unexpected = (
        prepared.keys()
        - REQUIRED_FIELDS
        - OPTIONAL_FIELDS
    )

    if unexpected:

        raise ConfigurationReceiptError(
            "Unexpected prepared submission fields: "
            + ", ".join(sorted(unexpected))
        )

    repository = prepared["repository"]

    if (
        not isinstance(repository, str)
        or not repository.strip()
    ):

        raise ConfigurationReceiptError(
            "Invalid prepared repository"
        )

    if prepared["base_branch"] != "main":

        raise ConfigurationReceiptError(
            "Invalid prepared base branch"
        )

    for field in ("base_commit", "commit"):

        value = prepared[field]

        if (
            not isinstance(value, str)
            or COMMIT_PATTERN.fullmatch(value) is None
        ):

            raise ConfigurationReceiptError(
                f"Invalid commit identifier: {field}"
            )

    if prepared["commit"] == prepared["base_commit"]:

        raise ConfigurationReceiptError(
            "Submission commit matches base commit"
        )

    branch = prepared["submission_branch"]

    if (
        not isinstance(branch, str)
        or BRANCH_PATTERN.fullmatch(branch) is None
    ):

        raise ConfigurationReceiptError(
            "Invalid submission branch"
        )

    for field in (
        "base_fingerprint",
        "proposed_fingerprint"
    ):

        value = prepared[field]

        if (
            not isinstance(value, str)
            or FINGERPRINT_PATTERN.fullmatch(value) is None
        ):

            raise ConfigurationReceiptError(
                f"Invalid fingerprint: {field}"
            )

    if (
        prepared["base_fingerprint"]
        == prepared["proposed_fingerprint"]
    ):

        raise ConfigurationReceiptError(
            "Submission fingerprints must differ"
        )

    if prepared["changed_files"] != [
        CONFIGURATION_TARGET
    ]:

        raise ConfigurationReceiptError(
            "Invalid prepared configuration file paths"
        )

    for field in OPTIONAL_FIELDS:

        if (
            field in prepared
            and type(prepared[field]) is not bool
        ):

            raise ConfigurationReceiptError(
                f"Invalid boolean field: {field}"
            )

    return True


def create_receipt(prepared):

    validate_prepared_receipt(prepared)

    return {

        "receipt_schema_version":
            RECEIPT_SCHEMA_VERSION,

        "prepared": {

            field: (
                list(prepared[field])
                if field == "changed_files"
                else prepared[field]
            )

            for field in sorted(REQUIRED_FIELDS)
        }
    }


def validate_receipt(receipt):

    if not isinstance(receipt, dict):

        raise ConfigurationReceiptError(
            "Submission receipt must be an object"
        )

    if set(receipt) != {
        "receipt_schema_version",
        "prepared"
    }:

        raise ConfigurationReceiptError(
            "Invalid submission receipt fields"
        )

    version = receipt["receipt_schema_version"]

    if (
        type(version) is not int
        or version != RECEIPT_SCHEMA_VERSION
    ):

        raise ConfigurationReceiptError(
            "Unsupported receipt schema version"
        )

    validate_prepared_receipt(
        receipt["prepared"]
    )

    return True



def save_receipt(prepared, path):

    receipt = create_receipt(prepared)

    destination = Path(path).expanduser()

    text = json.dumps(
        receipt,
        indent=2,
        ensure_ascii=True,
        allow_nan=False
    ) + "\n"

    # Reject existing receipts, including dangling symlinks.

    if os.path.lexists(destination):

        raise FileExistsError(
            f"Receipt already exists: {destination}"
        )

    temporary_path = None

    try:

        # Write the complete receipt into a private temporary
        # file in the same filesystem as its destination.

        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=destination.parent,
            prefix=".configuration-receipt-",
            suffix=".tmp",
            delete=False
        ) as stream:

            temporary_path = Path(stream.name)

            stream.write(text)

            stream.flush()

            os.fsync(stream.fileno())

        # Publish the completed receipt atomically.
        # Hard-link creation fails if the destination
        # already exists and never overwrites it.

        os.link(
            temporary_path,
            destination
        )

        # Remove the temporary filename. The completed
        # receipt remains accessible through its final name.

        temporary_path.unlink()

        temporary_path = None

        # Synchronize the containing directory so that
        # the new receipt entry is durably recorded.

        directory_descriptor = os.open(
            destination.parent,
            os.O_RDONLY | os.O_DIRECTORY
        )

        try:

            os.fsync(directory_descriptor)

        finally:

            os.close(directory_descriptor)

    finally:

        if temporary_path is not None:

            temporary_path.unlink(
                missing_ok=True
            )

    return destination



def load_receipt(path):

    source = Path(path).expanduser()

    try:

        receipt = json.loads(

            source.read_text(
                encoding="utf-8"
            ),

            object_pairs_hook=
                reject_duplicate_keys,

            parse_constant=
                reject_invalid_constant
        )

    except (
        OSError,
        UnicodeError,
        ValueError
    ) as exc:

        raise ConfigurationReceiptError(
            "Unable to load submission receipt"
        ) from exc

    validate_receipt(receipt)

    return receipt["prepared"]
