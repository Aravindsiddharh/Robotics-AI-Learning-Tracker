
"""
Repository-level coordination for configuration submissions.

Uses operating-system advisory file locks to coordinate
processes sharing the same Git common directory.
"""

import os
import re

from pathlib import Path
from contextlib import contextmanager

try:

    import fcntl

except ImportError:

    fcntl = None


if __package__:

    from .configuration import ConfigurationError

else:

    from configuration import ConfigurationError


IDENTITY_PATTERN = re.compile(
    r"[a-f0-9]{64}"
)


class ConfigurationLockError(ConfigurationError):

    """Raised when submission locking fails."""


@contextmanager
def submission_lock(
    git_common_directory,
    identity
):

    if fcntl is None:

        raise ConfigurationLockError(
            "Repository submission locking is not "
            "supported on this platform"
        )

    if (
        not isinstance(identity, str)
        or IDENTITY_PATTERN.fullmatch(identity) is None
    ):

        raise ConfigurationLockError(
            "Invalid submission lock identity"
        )

    common_directory = Path(
        git_common_directory
    ).resolve()

    if not common_directory.is_dir():

        raise ConfigurationLockError(
            "Git common directory does not exist"
        )

    lock_directory = (
        common_directory / "configuration-locks"
    )

    lock_directory.mkdir(
        mode=0o700,
        exist_ok=True
    )

    if (
        lock_directory.is_symlink()
        or not lock_directory.is_dir()
    ):

        raise ConfigurationLockError(
            "Invalid submission lock directory"
        )

    lock_path = (
        lock_directory / f"{identity}.lock"
    )

    flags = (
        os.O_RDWR
        | os.O_CREAT
        | os.O_NOFOLLOW
        | os.O_CLOEXEC
    )

    try:

        descriptor = os.open(
            lock_path,
            flags,
            0o600
        )

    except OSError as exc:

        raise ConfigurationLockError(
            "Unable to open submission lock"
        ) from exc

    acquired = False

    try:

        try:

            fcntl.flock(
                descriptor,
                fcntl.LOCK_EX | fcntl.LOCK_NB
            )

            acquired = True

        except BlockingIOError as exc:

            raise ConfigurationLockError(
                "Another operation is processing "
                "this configuration submission"
            ) from exc

        except OSError as exc:

            raise ConfigurationLockError(
                "Unable to acquire submission lock"
            ) from exc

        yield lock_path

    finally:

        try:

            if acquired:

                fcntl.flock(
                    descriptor,
                    fcntl.LOCK_UN
                )

        finally:

            os.close(descriptor)
