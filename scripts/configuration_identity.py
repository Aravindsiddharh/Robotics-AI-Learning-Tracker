
"""
Deterministic identity for learning configuration submissions.

Identical configuration proposals for the same repository
and target produce the same submission identity.
"""

import hashlib
import re

if __package__:

    from .configuration import (
        ConfigurationError,
        CONFIGURATION_TARGET,
        canonical_stringify
    )

else:

    from configuration import (
        ConfigurationError,
        CONFIGURATION_TARGET,
        canonical_stringify
    )


IDENTITY_SCHEMA_VERSION = 1

FINGERPRINT_PATTERN = re.compile(
    r"[a-f0-9]{64}"
)

REPOSITORY_PATTERN = re.compile(
    r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+"
)

DETERMINISTIC_BRANCH_PREFIX = (
    "configuration/submission-"
)

DETERMINISTIC_BRANCH_PATTERN = re.compile(
    r"configuration/submission-[a-f0-9]{64}"
)


class ConfigurationIdentityError(ConfigurationError):

    """Raised when submission identity is invalid."""


def create_submission_identity(
    submission,
    repository
):

    if not isinstance(submission, dict):

        raise ConfigurationIdentityError(
            "Submission must be an object"
        )

    if (
        not isinstance(repository, str)
        or REPOSITORY_PATTERN.fullmatch(
            repository
        ) is None
    ):

        raise ConfigurationIdentityError(
            "Invalid repository identity"
        )

    if submission.get("target") != (
        CONFIGURATION_TARGET
    ):

        raise ConfigurationIdentityError(
            "Invalid submission target"
        )

    for field in (
        "base_fingerprint",
        "proposed_fingerprint"
    ):

        value = submission.get(field)

        if (
            not isinstance(value, str)
            or FINGERPRINT_PATTERN.fullmatch(
                value
            ) is None
        ):

            raise ConfigurationIdentityError(
                f"Invalid fingerprint: {field}"
            )

    if (
        submission["base_fingerprint"]
        == submission["proposed_fingerprint"]
    ):

        raise ConfigurationIdentityError(
            "Submission fingerprints must differ"
        )

    payload = {

        "identity_schema_version":
            IDENTITY_SCHEMA_VERSION,

        "repository":
            repository.casefold(),

        "target":
            CONFIGURATION_TARGET,

        "base_fingerprint":
            submission["base_fingerprint"],

        "proposed_fingerprint":
            submission["proposed_fingerprint"]
    }

    canonical = canonical_stringify(payload)

    return hashlib.sha256(
        canonical.encode("utf-8")
    ).hexdigest()


def create_deterministic_submission_branch(
    submission,
    repository
):

    identity = create_submission_identity(
        submission,
        repository
    )

    return (
        DETERMINISTIC_BRANCH_PREFIX
        + identity
    )


def is_deterministic_submission_branch(branch):

    return (
        isinstance(branch, str)

        and DETERMINISTIC_BRANCH_PATTERN.fullmatch(
            branch
        ) is not None
    )
