"""
Receipt-based configuration submission CLI operations.

Preparation creates an isolated local configuration commit.
Recovery is read-only unless explicit apply authorization
is provided.
"""

import os
import stat
from contextlib import contextmanager

try:
    import fcntl
except ImportError:
    fcntl = None

from pathlib import Path


if __package__:

    from .configuration import ConfigurationError

    from .configuration_git import (
        preview_configuration_submission,
        prepare_configuration_commit,
        inspect_submission_recovery,
        resume_configuration_submission
    )

    from .configuration_receipt import (
        save_receipt,
        load_receipt
    )

else:

    from configuration import ConfigurationError

    from configuration_git import (
        preview_configuration_submission,
        prepare_configuration_commit,
        inspect_submission_recovery,
        resume_configuration_submission
    )

    from configuration_receipt import (
        save_receipt,
        load_receipt
    )


ROOT = Path(__file__).resolve().parents[1]


class ConfigurationRecoveryCLIError(ConfigurationError):

    """Raised when a recovery CLI operation is unsafe."""


@contextmanager
def receipt_destination_lock(destination):
    """Reserve a receipt path without unlinking the shared lock inode."""
    if fcntl is None:
        raise ConfigurationRecoveryCLIError(
            "Receipt locking is not supported on this platform"
        )

    destination = Path(destination)
    lock_path = destination.with_name(destination.name + ".lock")
    flags = (os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW
             | os.O_CLOEXEC | os.O_NONBLOCK)
    try:
        descriptor = os.open(lock_path, flags, 0o600)
    except OSError as exc:
        raise ConfigurationRecoveryCLIError(
            "Unable to open receipt reservation lock"
        ) from exc

    try:
        try:
            metadata = os.fstat(descriptor)
            if not stat.S_ISREG(metadata.st_mode) or metadata.st_nlink != 1:
                raise ConfigurationRecoveryCLIError(
                    "Invalid receipt reservation lock file"
                )
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if os.fstat(descriptor).st_size != 0:
                raise ConfigurationRecoveryCLIError(
                    "Nonempty receipt reservation requires manual review"
                )
        except BlockingIOError as exc:
            raise ConfigurationRecoveryCLIError(
                "Receipt preparation is already in progress"
            ) from exc
        except OSError as exc:
            raise ConfigurationRecoveryCLIError(
                "Unable to acquire receipt reservation lock"
            ) from exc

        yield lock_path
    finally:
        # Closing releases flock even if preparation raises. Never unlink
        # the lock file: another process may already have opened its inode.
        os.close(descriptor)


# ==========================================================
# Prepare a local configuration submission
# ==========================================================

def prepare_submission_receipt(
    submission,
    receipt_path,
    cwd=ROOT
):

    destination = Path(
        receipt_path
    ).expanduser().absolute()

    if not destination.parent.is_dir():

        raise ConfigurationRecoveryCLIError(
            "Receipt parent directory does not exist"
        )

    # Hold the destination reservation through atomic publication.
    with receipt_destination_lock(destination):

        # lexists also detects dangling symbolic links.

        if os.path.lexists(destination):

            raise ConfigurationRecoveryCLIError(
                "Receipt already exists. "
                "Use recover or resume instead."
            )

        # Validate repository identity, write permission,
        # visibility and configuration freshness.

        preview_configuration_submission(
            submission,
            cwd=cwd
        )

        prepared = prepare_configuration_commit(
            submission,
            cwd=cwd
        )

        try:

            save_receipt(
                prepared,
                destination
            )

        except Exception as exc:

            raise ConfigurationRecoveryCLIError(
                "Prepared commit available but receipt saving failed. "
                f"Preserve submission branch "
                f"{prepared['submission_branch']} "
                f"and commit {prepared['commit']}. "
                "If a receipt exists, use recover; otherwise retry prepare "
                "after resolving the filesystem error. Do not delete the branch."
            ) from exc

        return {
            "operation": "prepare",
            "receipt": str(destination),
            "prepared": prepared,
            "local_commit_created":
                prepared["local_commit_created"],

            "submission_branch_created":
                prepared["submission_branch_created"],

            "reused_existing_commit":
                prepared["reused_existing_commit"],
            "pushed": False,
            "pull_request_created": False
        }



# ==========================================================
# Inspect an existing receipt
# ==========================================================

def recover_submission_receipt(
    submission,
    receipt_path,
    cwd=ROOT
):

    prepared = load_receipt(
        receipt_path
    )

    return inspect_submission_recovery(
        submission,
        prepared,
        cwd=cwd
    )


# ==========================================================
# Resume an existing receipt
# ==========================================================

def resume_submission_receipt(
    submission,
    receipt_path,
    cwd=ROOT,
    apply=False
):

    prepared = load_receipt(
        receipt_path
    )

    return resume_configuration_submission(
        submission,
        prepared,
        cwd=cwd,
        apply=apply is True
    )
