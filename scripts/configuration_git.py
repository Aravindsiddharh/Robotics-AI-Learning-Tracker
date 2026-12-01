#!/usr/bin/env python3

"""
Git and GitHub integration for learning configuration persistence.

This module provides authenticated repository inspection, remote
configuration retrieval, isolated commit preparation and explicitly
authorized GitHub submission and recovery.
"""

import base64
import binascii
import json
import re
import subprocess

from pathlib import Path
import tempfile

from contextlib import contextmanager

import copy
import os
import uuid

from datetime import datetime, timezone



if __package__:

    from .configuration import (
        ConfigurationError,
        ConfigurationConflictError,
        CONFIGURATION_TARGET,
        canonical_stringify,
        reject_duplicate_keys,
        reject_invalid_constant,
        configuration_fingerprint,
        inspect_submission,
        load_configuration,
        serialize_configuration,
        verify_submission_against_base
    )

    from .tracks import validate_config

    from .configuration_identity import (
        create_submission_identity,
        create_deterministic_submission_branch,
        is_deterministic_submission_branch
    )

    from .configuration_lock import submission_lock
else:

    from configuration import (
        ConfigurationError,
        ConfigurationConflictError,
        CONFIGURATION_TARGET,
        canonical_stringify,
        reject_duplicate_keys,
        reject_invalid_constant,
        configuration_fingerprint,
        inspect_submission,
        load_configuration,
        serialize_configuration,
        verify_submission_against_base
    )

    from tracks import validate_config

    from configuration_identity import (
        create_submission_identity,
        create_deterministic_submission_branch,
        is_deterministic_submission_branch
    )

    from configuration_lock import submission_lock



# ==========================================================
# Constants
# ==========================================================

ROOT = Path(__file__).resolve().parents[1]

EXPECTED_REPOSITORY = (
    "Aravindsiddharh/Robotics-AI-Learning-Tracker"
)

DEFAULT_BRANCH = "main"

COMMAND_TIMEOUT = 60

COMMIT_PATTERN = re.compile(
    r"[a-f0-9]{40}"
)


# ==========================================================
# Git integration errors
# ==========================================================

class GitIntegrationError(ConfigurationError):
    """Raised when Git or GitHub operations fail."""


class RepositoryMismatchError(GitIntegrationError):
    """Raised when an unexpected repository is detected."""


class GitHubAuthenticationError(GitIntegrationError):
    """Raised when GitHub authentication is unavailable."""


# ==========================================================
# Subprocess command execution
# ==========================================================


def run_command(
    arguments,
    cwd=ROOT,
    timeout=COMMAND_TIMEOUT
):

    if not isinstance(arguments, (list, tuple)):

        raise GitIntegrationError(
            "Command arguments must be a list or tuple"
        )

    if not arguments:

        raise GitIntegrationError(
            "Command arguments cannot be empty"
        )

    if arguments[0] not in ("git", "gh"):

        raise GitIntegrationError(
            "Unsupported command executable"
        )

    if any(
        not isinstance(argument, str)
        or "\0" in argument
        for argument in arguments
    ):

        raise GitIntegrationError(
            "Invalid command argument"
        )

    if (
        type(timeout) not in (int, float)
        or not 0 < timeout <= 600
    ):

        raise GitIntegrationError(
            "Invalid command timeout"
        )

    environment = os.environ.copy()

    # Prevent interactive authentication prompts.

    environment["GIT_TERMINAL_PROMPT"] = "0"

    environment["GH_PROMPT_DISABLED"] = "1"

    environment["GCM_INTERACTIVE"] = "Never"

    try:

        result = subprocess.run(

            list(arguments),

            cwd=str(cwd),

            stdin=subprocess.DEVNULL,

            capture_output=True,

            text=True,

            encoding="utf-8",

            errors="strict",

            env=environment,

            timeout=timeout,

            shell=False,

            check=False
        )

    except FileNotFoundError as exc:

        raise GitIntegrationError(
            f"Executable unavailable: {arguments[0]}"
        ) from exc

    except subprocess.TimeoutExpired as exc:

        raise GitIntegrationError(
            f"Command timed out: {arguments[0]}"
        ) from exc

    except UnicodeError as exc:

        raise GitIntegrationError(
            "Invalid command output encoding"
        ) from exc

    except OSError as exc:

        raise GitIntegrationError(
            f"Unable to execute: {arguments[0]}"
        ) from exc

    if result.returncode != 0:

        raise GitIntegrationError(
            f"{arguments[0]} command failed "
            f"(exit code {result.returncode})"
        )

    return result.stdout



# ==========================================================
# Parse strict JSON command output
# ==========================================================

def parse_json_output(text):

    try:

        result = json.loads(
            text,
            object_pairs_hook=reject_duplicate_keys,
            parse_constant=reject_invalid_constant
        )

    except (ValueError, RecursionError) as exc:

        raise GitIntegrationError(
            "Invalid JSON command output"
        ) from exc

    canonical_stringify(result)

    return result


# ==========================================================
# Git repository root
# ==========================================================

def get_repository_root(cwd=ROOT):

    output = run_command(
        [
            "git",
            "rev-parse",
            "--show-toplevel"
        ],
        cwd=cwd
    )

    return Path(output.strip()).resolve()


# ==========================================================
# Shared Git repository directory
# ==========================================================

def get_git_common_directory(cwd=ROOT):

    output = run_command(
        ["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
        cwd=cwd
    ).strip()

    if not output:
        raise GitIntegrationError(
            "Unable to determine Git common directory"
        )

    directory = Path(output)

    if not directory.is_absolute():
        raise GitIntegrationError(
            "Git common directory must be absolute"
        )

    if not directory.is_dir():
        raise GitIntegrationError(
            "Git common directory does not exist"
        )

    return directory.resolve()


# ==========================================================
# Submission-specific repository lock
# ==========================================================

def configuration_operation_lock(submission, cwd=ROOT):

    identity = create_submission_identity(
        submission,
        EXPECTED_REPOSITORY
    )

    common_directory = get_git_common_directory(cwd=cwd)

    return submission_lock(common_directory, identity)


# ==========================================================
# Current Git branch
# ==========================================================

def get_current_branch(cwd=ROOT):

    output = run_command(
        [
            "git",
            "branch",
            "--show-current"
        ],
        cwd=cwd
    )

    branch = output.strip()

    if not branch:

        raise GitIntegrationError(
            "Repository is in detached HEAD state"
        )

    return branch


# ==========================================================
# Working tree status
# ==========================================================

def get_working_tree_status(cwd=ROOT):

    return run_command(
        [
            "git",
            "status",
            "--porcelain=v1",
            "--untracked-files=all"
        ],
        cwd=cwd
    )


def is_working_tree_clean(cwd=ROOT):

    return not get_working_tree_status(
        cwd
    ).strip()


# ==========================================================
# GitHub authentication
# ==========================================================

def verify_github_authentication(cwd=ROOT):

    try:

        run_command(
            [
                "gh",
                "auth",
                "status",
                "--hostname",
                "github.com"
            ],
            cwd=cwd
        )

        output = run_command(
            [
                "gh",
                "api",
                "--hostname",
                "github.com",
                "user",
                "--jq",
                ".login"
            ],
            cwd=cwd
        )

    except GitIntegrationError as exc:

        raise GitHubAuthenticationError(
            "GitHub authentication verification failed"
        ) from exc


    username = output.strip()

    if not username:

        raise GitHubAuthenticationError(
            "Unable to determine GitHub account"
        )

    return username


# ==========================================================
# Normalize supported GitHub remote URLs
# ==========================================================

def normalize_github_remote(url):

    if not isinstance(url, str):

        raise RepositoryMismatchError(
            "Invalid repository remote URL"
        )

    value = url.strip()

    prefixes = (
        "https://github.com/",
        "git@github.com:",
        "ssh://git@github.com/"
    )

    repository = None

    for prefix in prefixes:

        if value.startswith(prefix):

            repository = value[len(prefix):]

            break

    if repository is None:

        raise RepositoryMismatchError(
            "Unsupported GitHub remote URL"
        )

    repository = repository.rstrip("/")

    if repository.endswith(".git"):

        repository = repository[:-4]

    if not re.fullmatch(
        r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+",
        repository
    ):

        raise RepositoryMismatchError(
            "Invalid GitHub repository name"
        )

    return repository


# ==========================================================
# Verify local repository identity
# ==========================================================

def verify_repository_identity(
    cwd=ROOT,
    expected_repository=EXPECTED_REPOSITORY
):

    remote = run_command(
        [
            "git",
            "remote",
            "get-url",
            "origin"
        ],
        cwd=cwd
    )

    repository = normalize_github_remote(remote)

    if repository.casefold() != (
        expected_repository.casefold()
    ):

        raise RepositoryMismatchError(
            "Unexpected origin repository"
        )

    return repository


# ==========================================================
# Retrieve GitHub repository metadata
# ==========================================================

def get_repository_metadata(cwd=ROOT):

    output = run_command(
        [
            "gh",
            "repo",
            "view",
            EXPECTED_REPOSITORY,
            "--json",
            (
                "nameWithOwner,"
                "visibility,"
                "defaultBranchRef,"
                "viewerPermission,"
                "url"
            )
        ],
        cwd=cwd
    )

    metadata = parse_json_output(output)

    if not isinstance(metadata, dict):

        raise GitIntegrationError(
            "Invalid repository metadata"
        )

    repository = metadata.get("nameWithOwner")

    if (
        not isinstance(repository, str)
        or repository.casefold()
        != EXPECTED_REPOSITORY.casefold()
    ):

        raise RepositoryMismatchError(
            "Unexpected GitHub repository"
        )

    branch_info = metadata.get(
        "defaultBranchRef"
    )

    if (
        not isinstance(branch_info, dict)
        or branch_info.get("name")
        != DEFAULT_BRANCH
    ):

        raise GitIntegrationError(
            "Unexpected default branch"
        )

    return metadata


# ==========================================================
# Retrieve immutable remote commit
# ==========================================================

def get_remote_main_commit(cwd=ROOT):

    endpoint = (
        f"repos/{EXPECTED_REPOSITORY}"
        f"/branches/{DEFAULT_BRANCH}"
    )

    output = run_command(
        [
            "gh",
            "api",
            "--hostname",
            "github.com",
            endpoint,
            "--jq",
            ".commit.sha"
        ],
        cwd=cwd
    )

    commit = output.strip()

    if COMMIT_PATTERN.fullmatch(commit) is None:

        raise GitIntegrationError(
            "Invalid remote commit identifier"
        )

    return commit


# ==========================================================
# Retrieve configuration at an exact remote commit
# ==========================================================

def get_remote_configuration(
    commit,
    cwd=ROOT
):

    if (
        not isinstance(commit, str)
        or COMMIT_PATTERN.fullmatch(commit) is None
    ):

        raise GitIntegrationError(
            "Invalid configuration commit identifier"
        )

    endpoint = (
        f"repos/{EXPECTED_REPOSITORY}"
        f"/contents/{CONFIGURATION_TARGET}"
        f"?ref={commit}"
    )

    output = run_command(
        [
            "gh",
            "api",
            "--hostname",
            "github.com",
            endpoint
        ],
        cwd=cwd
    )

    response = parse_json_output(output)

    if (
        not isinstance(response, dict)
        or response.get("type") != "file"
        or response.get("path") != CONFIGURATION_TARGET
        or response.get("encoding") != "base64"
    ):

        raise GitIntegrationError(
            "Unexpected remote configuration response"
        )

    content = response.get("content")

    if not isinstance(content, str):

        raise GitIntegrationError(
            "Remote configuration content unavailable"
        )

    try:

        encoded = "".join(content.split())

        decoded = base64.b64decode(
            encoded,
            validate=True
        ).decode("utf-8")

    except (
        ValueError,
        UnicodeError,
        binascii.Error
    ) as exc:

        raise GitIntegrationError(
            "Invalid remote configuration encoding"
        ) from exc

    config = parse_json_output(decoded)

    validate_config(config)

    return config


# ==========================================================
# Retrieve a consistent remote configuration snapshot
# ==========================================================

def get_remote_configuration_snapshot(cwd=ROOT):

    verify_repository_identity(cwd)

    commit = get_remote_main_commit(cwd)

    config = get_remote_configuration(
        commit,
        cwd=cwd
    )

    return {
        "repository": EXPECTED_REPOSITORY,
        "branch": DEFAULT_BRANCH,
        "commit": commit,
        "fingerprint": configuration_fingerprint(
            config
        ),
        "configuration": config
    }


# ==========================================================
# Inspect authenticated repository access
# ==========================================================

def inspect_repository_access(cwd=ROOT):

    repository = verify_repository_identity(cwd)

    username = verify_github_authentication(cwd)

    metadata = get_repository_metadata(cwd)

    root = get_repository_root(cwd)

    branch = get_current_branch(cwd)

    clean = is_working_tree_clean(cwd)

    permission = metadata.get(
        "viewerPermission"
    )

    return {
        "repository": repository,
        "username": username,
        "root": str(root),
        "current_branch": branch,
        "default_branch": DEFAULT_BRANCH,
        "visibility": metadata.get(
            "visibility"
        ),
        "viewer_permission": permission,
        "can_write": permission in (
            "ADMIN",
            "MAINTAIN",
            "WRITE"
        ),
        "working_tree_clean": clean
    }


# ==========================================================
# Verify submission against remote configuration
# ==========================================================

def inspect_remote_submission(
    submission,
    cwd=ROOT
):

    snapshot = get_remote_configuration_snapshot(
        cwd
    )

    inspection = inspect_submission(
        submission,
        snapshot["configuration"]
    )

    return {
        "repository": snapshot["repository"],
        "branch": snapshot["branch"],
        "base_commit": snapshot["commit"],
        "remote_fingerprint": snapshot["fingerprint"],
        "inspection": inspection
    }


# ==========================================================
# Isolated worktree management
# ==========================================================

class WorktreeError(GitIntegrationError):
    """Raised when isolated worktree management fails."""


# ==========================================================
# Validate a Git commit identifier
# ==========================================================

def validate_commit_identifier(commit):

    if (
        not isinstance(commit, str)
        or COMMIT_PATTERN.fullmatch(commit) is None
    ):

        raise WorktreeError(
            "Invalid Git commit identifier"
        )

    return commit


# ==========================================================
# Verify that a commit exists locally
# ==========================================================

def verify_local_commit(commit, cwd=ROOT):

    validate_commit_identifier(commit)

    try:

        resolved = run_command(
            [
                "git",
                "rev-parse",
                "--verify",
                f"{commit}^{{commit}}"
            ],
            cwd=cwd
        ).strip()

    except GitIntegrationError as exc:

        raise WorktreeError(
            "Required Git commit is unavailable locally"
        ) from exc

    if resolved != commit:

        raise WorktreeError(
            "Resolved Git commit does not match"
        )

    return resolved


# ==========================================================
# Fetch remote main without switching branches
# ==========================================================

def fetch_remote_main(cwd=ROOT):

    verify_repository_identity(cwd)

    run_command(
        [
            "git",
            "fetch",
            "--no-tags",
            "origin",
            (
                f"refs/heads/{DEFAULT_BRANCH}:"
                f"refs/remotes/origin/{DEFAULT_BRANCH}"
            )
        ],
        cwd=cwd
    )

    commit = run_command(
        [
            "git",
            "rev-parse",
            "--verify",
            f"refs/remotes/origin/{DEFAULT_BRANCH}"
        ],
        cwd=cwd
    ).strip()

    validate_commit_identifier(commit)

    return verify_local_commit(
        commit,
        cwd=cwd
    )


# ==========================================================
# Validate isolated worktree location
# ==========================================================

def validate_worktree_path(path, cwd=ROOT):

    root = get_repository_root(cwd)

    candidate = Path(path)

    if candidate.is_symlink():

        raise WorktreeError(
            "Worktree path cannot be a symbolic link"
        )

    candidate = candidate.resolve()

    if (
        candidate == root
        or root in candidate.parents
        or candidate in root.parents
    ):

        raise WorktreeError(
            "Worktree must be outside the active repository"
        )

    if candidate.exists():

        raise WorktreeError(
            "Worktree destination already exists"
        )

    return candidate


# ==========================================================
# Read worktree HEAD commit
# ==========================================================

def get_worktree_commit(path):

    commit = run_command(
        [
            "git",
            "rev-parse",
            "--verify",
            "HEAD"
        ],
        cwd=path
    ).strip()

    return validate_commit_identifier(commit)


# ==========================================================
# Create an isolated detached worktree
# ==========================================================

def create_isolated_worktree(
    commit,
    path,
    cwd=ROOT
):

    validate_commit_identifier(commit)

    verify_local_commit(
        commit,
        cwd=cwd
    )

    destination = validate_worktree_path(
        path,
        cwd=cwd
    )

    try:

        run_command(
            [
                "git",
                "worktree",
                "add",
                "--detach",
                str(destination),
                commit
            ],
            cwd=cwd
        )

    except GitIntegrationError as exc:

        raise WorktreeError(
            "Unable to create isolated Git worktree"
        ) from exc

    if get_worktree_commit(destination) != commit:

        raise WorktreeError(
            "Worktree checked out an unexpected commit"
        )

    if not is_working_tree_clean(destination):

        raise WorktreeError(
            "New worktree is not clean"
        )

    return destination


# ==========================================================
# Retrieve repository worktree registrations
# ==========================================================

def list_worktree_paths(cwd=ROOT):

    output = run_command(
        [
            "git",
            "worktree",
            "list",
            "--porcelain",
            "-z"
        ],
        cwd=cwd
    )

    return [

        Path(entry[len("worktree "):]).resolve()

        for entry in output.split("\0")

        if entry.startswith("worktree ")
    ]


# ==========================================================
# Safely remove an isolated worktree
# ==========================================================

def remove_isolated_worktree(path, cwd=ROOT):

    root = get_repository_root(cwd)

    candidate = Path(path).resolve()

    if (
        candidate == root
        or root in candidate.parents
        or candidate in root.parents
    ):

        raise WorktreeError(
            "Refusing to remove active repository"
        )

    if candidate not in list_worktree_paths(cwd):

        raise WorktreeError(
            "Path is not a registered repository worktree"
        )

    if not is_working_tree_clean(candidate):

        raise WorktreeError(
            "Worktree contains uncommitted changes; "
            "preserved for recovery"
        )

    try:

        run_command(
            [
                "git",
                "worktree",
                "remove",
                str(candidate)
            ],
            cwd=cwd
        )

    except GitIntegrationError as exc:

        raise WorktreeError(
            "Unable to remove isolated worktree"
        ) from exc

    return True


# ==========================================================
# Managed worktree lifecycle
# ==========================================================

@contextmanager
def isolated_worktree(commit, cwd=ROOT):

    validate_commit_identifier(commit)

    temporary_root = Path(
        tempfile.mkdtemp(
            prefix="learning-config-"
        )
    ).resolve()

    destination = temporary_root / "worktree"

    created = False

    try:

        path = create_isolated_worktree(
            commit,
            destination,
            cwd=cwd
        )

        created = True

        yield path

    finally:

        if (
            created
            or destination in list_worktree_paths(cwd)
        ):

            remove_isolated_worktree(
                destination,
                cwd=cwd
            )

        if temporary_root.exists():

            if not any(temporary_root.iterdir()):

                temporary_root.rmdir()



# ==========================================================
# Configuration branch and commit management
# ==========================================================

SUBMISSION_BRANCH_PREFIX = "configuration/update-"

SUBMISSION_BRANCH_PATTERN = re.compile(
    r"configuration/(?:"
    r"update-[0-9]{8}-[0-9]{6}-[a-f0-9]{12}"
    r"|"
    r"submission-[a-f0-9]{64}"
    r")"
)


class ConfigurationCommitError(GitIntegrationError):
    """Raised when configuration commit preparation fails."""


# ==========================================================
# Generate a unique submission branch
# ==========================================================

def generate_submission_branch():

    timestamp = datetime.now(timezone.utc).strftime(
        "%Y%m%d-%H%M%S"
    )

    unique_id = uuid.uuid4().hex[:12]

    return (
        f"{SUBMISSION_BRANCH_PREFIX}"
        f"{timestamp}-{unique_id}"
    )


# ==========================================================
# Validate submission branch name
# ==========================================================

def validate_submission_branch(branch):

    if (
        not isinstance(branch, str)
        or SUBMISSION_BRANCH_PATTERN.fullmatch(branch) is None
    ):

        raise ConfigurationCommitError(
            "Invalid configuration submission branch"
        )

    return branch


# ==========================================================
# Verify managed temporary worktree
# ==========================================================

def verify_managed_worktree(path, cwd=ROOT):

    root = get_repository_root(cwd)

    candidate = Path(path).resolve()

    temporary_directory = Path(
        tempfile.gettempdir()
    ).resolve()

    if (
        candidate == root
        or root in candidate.parents
        or candidate in root.parents
    ):

        raise ConfigurationCommitError(
            "Active repository cannot be used for submission"
        )

    if (
        candidate.name != "worktree"
        or not candidate.parent.name.startswith(
            "learning-config-"
        )
        or candidate.parent.parent != temporary_directory
    ):

        raise ConfigurationCommitError(
            "Invalid managed worktree location"
        )

    if candidate not in list_worktree_paths(cwd):

        raise ConfigurationCommitError(
            "Worktree is not registered"
        )

    if get_repository_root(candidate) != candidate:

        raise ConfigurationCommitError(
            "Unexpected worktree root"
        )

    return candidate


# ==========================================================
# Create configuration submission branch
# ==========================================================

def create_submission_branch(
    branch,
    path,
    cwd=ROOT
):

    validate_submission_branch(branch)

    worktree = verify_managed_worktree(
        path,
        cwd=cwd
    )

    if not is_working_tree_clean(worktree):

        raise ConfigurationCommitError(
            "Submission worktree must be clean"
        )

    current_branch = run_command(
        ["git", "branch", "--show-current"],
        cwd=worktree
    ).strip()

    if current_branch:

        raise ConfigurationCommitError(
            "Expected a detached worktree"
        )

    original_commit = get_worktree_commit(worktree)

    run_command(
        [
            "git",
            "switch",
            "-c",
            branch
        ],
        cwd=worktree
    )

    if get_current_branch(worktree) != branch:

        raise ConfigurationCommitError(
            "Unexpected configuration branch"
        )

    if get_worktree_commit(worktree) != original_commit:

        raise ConfigurationCommitError(
            "Base commit changed during branch creation"
        )

    return branch


# ==========================================================
# Verify active submission branch
# ==========================================================

def verify_submission_worktree(path, cwd=ROOT):

    worktree = verify_managed_worktree(
        path,
        cwd=cwd
    )

    branch = get_current_branch(worktree)

    validate_submission_branch(branch)

    return worktree


# ==========================================================
# Validate configuration destination
# ==========================================================

def get_submission_config_path(worktree):

    root = Path(worktree).resolve()

    directory = root / "config"

    target = root / CONFIGURATION_TARGET

    if directory.is_symlink() or target.is_symlink():

        raise ConfigurationCommitError(
            "Symbolic configuration paths are not allowed"
        )

    if not target.is_file():

        raise ConfigurationCommitError(
            "Configuration target does not exist"
        )

    if target.resolve() != target:

        raise ConfigurationCommitError(
            "Unsafe configuration target"
        )

    return target


# ==========================================================
# Apply validated configuration
# ==========================================================

def apply_submission_configuration(
    submission,
    path,
    cwd=ROOT
):

    worktree = verify_submission_worktree(
        path,
        cwd=cwd
    )

    if not is_working_tree_clean(worktree):

        raise ConfigurationCommitError(
            "Submission worktree is not clean"
        )

    package = copy.deepcopy(submission)

    target = get_submission_config_path(worktree)

    original = load_configuration(target)

    verify_submission_against_base(
        package,
        original
    )

    proposed = package["configuration"]

    content = serialize_configuration(
        proposed,
        pretty=True
    )

    temporary_path = None

    try:

        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=target.parent,
            prefix=".learning-",
            suffix=".tmp",
            delete=False
        ) as file:

            temporary_path = Path(file.name)

            file.write(content)

            file.flush()

            os.fsync(file.fileno())

        temporary_path.chmod(
            target.stat().st_mode & 0o777
        )

        os.replace(
            temporary_path,
            target
        )

    finally:

        if (
            temporary_path is not None
            and temporary_path.exists()
        ):

            temporary_path.unlink()

    actual = load_configuration(target)

    if configuration_fingerprint(actual) != (
        package["proposed_fingerprint"]
    ):

        raise ConfigurationCommitError(
            "Written configuration fingerprint mismatch"
        )

    return target


# ==========================================================
# Read modified and staged file paths
# ==========================================================

def get_changed_paths(path, staged=False):

    arguments = ["git", "diff"]

    if staged:

        arguments.append("--cached")

    arguments.extend([
        "--name-only",
        "--no-renames",
        "-z"
    ])

    output = run_command(
        arguments,
        cwd=path
    )

    return {
        value
        for value in output.split("\0")
        if value
    }


# ==========================================================
# Stage only the configuration file
# ==========================================================

def stage_submission_configuration(
    path,
    cwd=ROOT
):

    worktree = verify_submission_worktree(
        path,
        cwd=cwd
    )

    expected_paths = {
        CONFIGURATION_TARGET
    }

    if get_changed_paths(worktree) != expected_paths:

        raise ConfigurationCommitError(
            "Unexpected modified files in worktree"
        )

    if get_changed_paths(worktree, staged=True):

        raise ConfigurationCommitError(
            "Unexpected existing staged changes"
        )

    untracked = run_command(
        [
            "git",
            "ls-files",
            "--others",
            "--exclude-standard",
            "-z"
        ],
        cwd=worktree
    )

    if untracked:

        raise ConfigurationCommitError(
            "Unexpected untracked files in worktree"
        )

    run_command(
        [
            "git",
            "add",
            "--",
            CONFIGURATION_TARGET
        ],
        cwd=worktree
    )

    if get_changed_paths(
        worktree,
        staged=True
    ) != expected_paths:

        raise ConfigurationCommitError(
            "Unexpected staged file paths"
        )

    if get_changed_paths(worktree):

        raise ConfigurationCommitError(
            "Unexpected unstaged changes"
        )

    run_command(
        [
            "git",
            "diff",
            "--cached",
            "--check"
        ],
        cwd=worktree
    )

    return True


# ==========================================================
# Verify configuration commit contents
# ==========================================================

def verify_configuration_commit(
    commit,
    base_commit,
    proposed_fingerprint,
    cwd=ROOT
):

    validate_commit_identifier(commit)

    validate_commit_identifier(base_commit)

    parent_information = run_command(
        [
            "git",
            "rev-list",
            "--parents",
            "-n",
            "1",
            commit
        ],
        cwd=cwd
    ).strip().split()

    if parent_information != [commit, base_commit]:

        raise ConfigurationCommitError(
            "Unexpected configuration commit parent"
        )

    changed = run_command(
        [
            "git",
            "diff-tree",
            "--no-commit-id",
            "--name-only",
            "--no-renames",
            "-r",
            "-z",
            commit
        ],
        cwd=cwd
    )

    changed_paths = {
        value
        for value in changed.split("\0")
        if value
    }

    if changed_paths != {CONFIGURATION_TARGET}:

        raise ConfigurationCommitError(
            "Configuration commit contains unexpected files"
        )

    content = run_command(
        [
            "git",
            "show",
            f"{commit}:{CONFIGURATION_TARGET}"
        ],
        cwd=cwd
    )

    config = parse_json_output(content)

    validate_config(config)

    actual_fingerprint = configuration_fingerprint(
        config
    )

    if actual_fingerprint != proposed_fingerprint:

        raise ConfigurationCommitError(
            "Committed configuration fingerprint mismatch"
        )

    return True


# ==========================================================
# Create a verified configuration commit
# ==========================================================

def commit_submission_configuration(
    submission,
    base_commit,
    path,
    cwd=ROOT
):

    worktree = verify_submission_worktree(
        path,
        cwd=cwd
    )

    if get_worktree_commit(worktree) != base_commit:

        raise ConfigurationCommitError(
            "Unexpected submission base commit"
        )

    if get_changed_paths(
        worktree,
        staged=True
    ) != {CONFIGURATION_TARGET}:

        raise ConfigurationCommitError(
            "Only the learning configuration may be committed"
        )

    if get_changed_paths(worktree):

        raise ConfigurationCommitError(
            "Unexpected unstaged changes"
        )

    # Validate the exact staged configuration.

    staged_content = run_command(
        [
            "git",
            "show",
            f":{CONFIGURATION_TARGET}"
        ],
        cwd=worktree
    )

    staged_config = parse_json_output(staged_content)

    if configuration_fingerprint(staged_config) != (
        submission["proposed_fingerprint"]
    ):

        raise ConfigurationCommitError(
            "Staged configuration fingerprint mismatch"
        )

    run_command(
        [
            "git",
            "commit",
            "-m",
            "chore: update learning configuration"
        ],
        cwd=worktree
    )

    commit = get_worktree_commit(worktree)

    verify_configuration_commit(
        commit,
        base_commit,
        submission["proposed_fingerprint"],
        cwd=worktree
    )

    if not is_working_tree_clean(worktree):

        raise ConfigurationCommitError(
            "Worktree is not clean after commit"
        )

    return commit


# ==========================================================
# Inspect an existing local submission branch
# ==========================================================

def find_local_submission_commit(branch, cwd=ROOT):

    validate_submission_branch(branch)

    reference = f"refs/heads/{branch}"

    output = run_command(
        [
            "git",
            "for-each-ref",
            "--format=%(refname) %(objectname)",
            reference
        ],
        cwd=cwd
    )

    matches = []

    for line in output.splitlines():

        fields = line.strip().split()

        if len(fields) != 2:

            raise ConfigurationCommitError(
                "Invalid local branch inspection output"
            )

        ref, commit = fields

        if ref == reference:

            matches.append(
                validate_commit_identifier(commit)
            )

    if not matches:

        return None

    if len(matches) != 1:

        raise ConfigurationCommitError(
            "Multiple matching submission references"
        )

    return matches[0]



# ==========================================================
# Reuse an existing deterministic submission commit
# ==========================================================

def reuse_existing_submission(
    submission,
    branch,
    commit,
    cwd=ROOT
):

    package = copy.deepcopy(submission)

    validate_submission_branch(branch)

    validate_commit_identifier(commit)

    expected_branch = (
        create_deterministic_submission_branch(
            package,
            EXPECTED_REPOSITORY
        )
    )

    if branch != expected_branch:

        raise ConfigurationCommitError(
            "Existing submission branch identity mismatch"
        )

    parents = run_command(
        [
            "git",
            "rev-list",
            "--parents",
            "-n",
            "1",
            commit
        ],
        cwd=cwd
    ).strip().split()

    if (
        len(parents) != 2
        or parents[0] != commit
    ):

        raise ConfigurationCommitError(
            "Existing submission commit must have "
            "exactly one parent"
        )

    base_commit = validate_commit_identifier(
        parents[1]
    )

    prepared = {

        "repository": EXPECTED_REPOSITORY,

        "base_branch": DEFAULT_BRANCH,

        "base_commit": base_commit,

        "submission_branch": branch,

        "commit": commit,

        "base_fingerprint":
            package["base_fingerprint"],

        "proposed_fingerprint":
            package["proposed_fingerprint"],

        "changed_files": [
            CONFIGURATION_TARGET
        ],

        "pushed": False,

        "pull_request_created": False
    }

    # Revalidate the original configuration, proposed
    # configuration, branch identity and commit contents.

    verify_prepared_submission(
        package,
        prepared,
        cwd=cwd
    )

    prepared.update({
        "local_commit_created": False,
        "submission_branch_created": False,
        "reused_existing_commit": True
    })

    return prepared


# ==========================================================
# Prepare a local configuration commit
# ==========================================================

def prepare_configuration_commit(
    submission,
    cwd=ROOT
):

    package = copy.deepcopy(submission)

    with configuration_operation_lock(package, cwd=cwd):

        return _prepare_configuration_commit(package, cwd=cwd)


def _prepare_configuration_commit(
    submission,
    cwd=ROOT
):

    package = copy.deepcopy(submission)

    access = inspect_repository_access(cwd)

    if not access["can_write"]:

        raise ConfigurationCommitError(
            "Repository write permission unavailable"
        )

    fetch_remote_main(cwd)

    snapshot = get_remote_configuration_snapshot(cwd)

    base_commit = snapshot["commit"]

    verify_submission_against_base(
        package,
        snapshot["configuration"]
    )

    verify_local_commit(
        base_commit,
        cwd=cwd
    )

    branch = create_deterministic_submission_branch(
        package,
        EXPECTED_REPOSITORY
    )

    existing_commit = find_local_submission_commit(
        branch,
        cwd=cwd
    )

    if existing_commit is not None:

        return reuse_existing_submission(
            package,
            branch,
            existing_commit,
            cwd=cwd
        )

    with isolated_worktree(
        base_commit,
        cwd=cwd
    ) as worktree:

        create_submission_branch(
            branch,
            worktree,
            cwd=cwd
        )

        apply_submission_configuration(
            package,
            worktree,
            cwd=cwd
        )

        stage_submission_configuration(
            worktree,
            cwd=cwd
        )

        commit = commit_submission_configuration(
            package,
            base_commit,
            worktree,
            cwd=cwd
        )

    return {
        "repository": EXPECTED_REPOSITORY,
        "base_branch": DEFAULT_BRANCH,
        "base_commit": base_commit,
        "submission_branch": branch,
        "commit": commit,
        "base_fingerprint": package["base_fingerprint"],
        "proposed_fingerprint": package["proposed_fingerprint"],
        "changed_files": [CONFIGURATION_TARGET],
        "pushed": False,
        "pull_request_created": False,
        "local_commit_created": True,
        "submission_branch_created": True,
        "reused_existing_commit": False,
    }


# ==========================================================
# GitHub submission transport
# ==========================================================

GITHUB_REPOSITORY_URL = (
    f"https://github.com/{EXPECTED_REPOSITORY}.git"
)


class ConfigurationTransportError(GitIntegrationError):
    """Raised when remote configuration transport fails."""


# ==========================================================
# Verify repository push destination
# ==========================================================

def verify_push_destination(cwd=ROOT):

    verify_repository_identity(cwd)

    output = run_command(
        [
            "git",
            "remote",
            "get-url",
            "--push",
            "--all",
            "origin"
        ],
        cwd=cwd
    )

    destinations = [
        line.strip()
        for line in output.splitlines()
        if line.strip()
    ]

    if len(destinations) != 1:
        raise ConfigurationTransportError(
            "Exactly one push destination is required"
        )

    repository = normalize_github_remote(
        destinations[0]
    )

    if repository.casefold() != (
        EXPECTED_REPOSITORY.casefold()
    ):
        raise ConfigurationTransportError(
            "Unexpected repository push destination"
        )

    return repository


# ==========================================================
# Resolve local submission branch
# ==========================================================

def get_local_submission_commit(branch, cwd=ROOT):

    validate_submission_branch(branch)

    commit = run_command(
        [
            "git",
            "rev-parse",
            "--verify",
            f"refs/heads/{branch}"
        ],
        cwd=cwd
    ).strip()

    return validate_commit_identifier(commit)


# ==========================================================
# Validate prepared submission before transport
# ==========================================================

def verify_prepared_submission(
    submission,
    prepared,
    cwd=ROOT
):

    package = copy.deepcopy(submission)

    result = copy.deepcopy(prepared)

    if result.get("repository") != EXPECTED_REPOSITORY:
        raise ConfigurationTransportError(
            "Unexpected prepared repository"
        )

    if result.get("base_branch") != DEFAULT_BRANCH:
        raise ConfigurationTransportError(
            "Unexpected prepared base branch"
        )

    branch = validate_submission_branch(
        result["submission_branch"]
    )


    # A deterministic branch must belong to the exact
    # configuration proposal being submitted.

    if is_deterministic_submission_branch(branch):

        expected_branch = (
            create_deterministic_submission_branch(
                package,
                EXPECTED_REPOSITORY
            )
        )

        if branch != expected_branch:

            raise ConfigurationTransportError(
                "Prepared submission branch identity mismatch"
            )

    commit = validate_commit_identifier(
        result["commit"]
    )

    base_commit = validate_commit_identifier(
        result["base_commit"]
    )

    if result["base_fingerprint"] != (
        package["base_fingerprint"]
    ):
        raise ConfigurationTransportError(
            "Prepared base fingerprint mismatch"
        )

    if result["proposed_fingerprint"] != (
        package["proposed_fingerprint"]
    ):
        raise ConfigurationTransportError(
            "Prepared proposed fingerprint mismatch"
        )

    if result["changed_files"] != [
        CONFIGURATION_TARGET
    ]:
        raise ConfigurationTransportError(
            "Unexpected prepared file paths"
        )

    if get_local_submission_commit(
        branch,
        cwd=cwd
    ) != commit:
        raise ConfigurationTransportError(
            "Local submission branch has changed"
        )

    # Verify the complete submission against the
    # configuration contained in its original Git commit.

    base_content = run_command(
        [
            "git",
            "show",
            f"{base_commit}:{CONFIGURATION_TARGET}"
        ],
        cwd=cwd
    )

    base_config = parse_json_output(
        base_content
    )

    verify_submission_against_base(
        package,
        base_config
    )

    verify_configuration_commit(
        commit,
        base_commit,
        package["proposed_fingerprint"],
        cwd=cwd
    )

    return True


# ==========================================================
# Check remote configuration freshness
# ==========================================================

def verify_remote_configuration_freshness(
    submission,
    cwd=ROOT
):

    snapshot = get_remote_configuration_snapshot(
        cwd
    )

    verify_submission_against_base(
        submission,
        snapshot["configuration"]
    )

    return snapshot


# ==========================================================
# Inspect remote submission branch
# ==========================================================

def get_remote_submission_commit(
    branch,
    cwd=ROOT
):

    validate_submission_branch(branch)

    reference = f"refs/heads/{branch}"

    output = run_command(
        [
            "git",
            "ls-remote",
            "--heads",
            "origin",
            reference
        ],
        cwd=cwd
    ).strip()

    if not output:
        return None

    records = output.splitlines()

    if len(records) != 1:
        raise ConfigurationTransportError(
            "Unexpected remote branch response"
        )

    fields = records[0].split()

    if (
        len(fields) != 2
        or fields[1] != reference
    ):
        raise ConfigurationTransportError(
            "Invalid remote branch reference"
        )

    return validate_commit_identifier(
        fields[0]
    )


# ==========================================================
# Build GitHub transport preview
# ==========================================================

def preview_configuration_transport(
    submission,
    prepared,
    cwd=ROOT
):

    access = inspect_repository_access(cwd)

    if not access["can_write"]:
        raise ConfigurationTransportError(
            "GitHub write permission unavailable"
        )

    if access["visibility"] != "PRIVATE":
        raise ConfigurationTransportError(
            "Unexpected repository visibility"
        )

    verify_push_destination(cwd)

    verify_prepared_submission(
        submission,
        prepared,
        cwd=cwd
    )

    snapshot = verify_remote_configuration_freshness(
        submission,
        cwd=cwd
    )

    branch = prepared["submission_branch"]

    remote_commit = get_remote_submission_commit(
        branch,
        cwd=cwd
    )

    if (
        remote_commit is not None
        and remote_commit != prepared["commit"]
    ):
        raise ConfigurationTransportError(
            "Remote submission branch already exists "
            "with different contents"
        )

    return {
        "repository": EXPECTED_REPOSITORY,
        "username": access["username"],
        "base_branch": DEFAULT_BRANCH,
        "base_commit": prepared["base_commit"],
        "latest_remote_commit": snapshot["commit"],
        "submission_branch": branch,
        "submission_commit": prepared["commit"],
        "remote_configuration_fingerprint":
            snapshot["fingerprint"],
        "proposed_fingerprint":
            submission["proposed_fingerprint"],
        "changed_files": [CONFIGURATION_TARGET],
        "remote_branch_exists":
            remote_commit is not None,
        "preview": True,
        "pushed": False,
        "pull_request_created": False
    }


# ==========================================================
# Push verified submission branch
# ==========================================================

def push_configuration_branch(
    submission,
    prepared,
    cwd=ROOT,
    apply=False
):

    if apply is not True:
        raise ConfigurationTransportError(
            "Explicit apply=True is required to push"
        )

    preview_configuration_transport(
        submission,
        prepared,
        cwd=cwd
    )

    branch = prepared["submission_branch"]

    commit = prepared["commit"]

    remote_commit = get_remote_submission_commit(
        branch,
        cwd=cwd
    )

    if remote_commit == commit:
        return commit

    if remote_commit is not None:
        raise ConfigurationTransportError(
            "Remote submission branch conflict"
        )

    verify_remote_configuration_freshness(
        submission,
        cwd=cwd
    )

    verify_push_destination(cwd)

    reference = f"refs/heads/{branch}"

    # The empty expected value means the remote branch
    # must not already exist. This prevents replacing
    # a branch created concurrently.
    #
    # The source is an exact verified commit SHA,
    # not the currently checked-out local branch.


    run_command(
        [
            "git",

            "-c",
            "remote.origin.mirror=false",

            "-c",
            "push.followTags=false",

            "-c",
            "push.recurseSubmodules=no",

            "-c",
            "core.hooksPath=/dev/null",

            "push",

            "--no-follow-tags",

            f"--force-with-lease={reference}:",

            "origin",

            f"{commit}:{reference}"
        ],
        cwd=cwd
    )


    actual = get_remote_submission_commit(
        branch,
        cwd=cwd
    )

    if actual != commit:
        raise ConfigurationTransportError(
            "Pushed commit verification failed"
        )

    return actual


# ==========================================================
# Find existing configuration pull request
# ==========================================================

def find_configuration_pull_request(
    branch,
    cwd=ROOT
):

    validate_submission_branch(branch)

    output = run_command(
        [
            "gh",
            "pr",
            "list",
            "--repo",
            EXPECTED_REPOSITORY,
            "--head",
            branch,
            "--base",
            DEFAULT_BRANCH,
            "--state",
            "all",
            "--json",
            (
                "number,url,state,isDraft,"
                "headRefName,headRefOid,baseRefName,"
                "isCrossRepository"
            )
        ],
        cwd=cwd
    )

    results = parse_json_output(output)

    if not isinstance(results, list):
        raise ConfigurationTransportError(
            "Invalid pull request response"
        )

    if len(results) > 1:
        raise ConfigurationTransportError(
            "Multiple matching pull requests found"
        )

    if not results:
        return None

    result = results[0]

    if (
        result.get("headRefName") != branch
        or result.get("baseRefName") != DEFAULT_BRANCH
        or result.get("isCrossRepository") is not False
    ):
        raise ConfigurationTransportError(
            "Unexpected pull request repository or branches"
        )

    return result


# ==========================================================
# Build pull request description
# ==========================================================

def build_configuration_pr_body(
    submission,
    prepared
):

    return "\n".join([
        "## Learning configuration update",
        "",
        "Generated by the Robotics AI Learning Tracker.",
        "",
        "### Validation",
        "",
        "- [x] Submission schema validated",
        "- [x] Configuration integrity verified",
        "- [x] Original configuration fingerprint verified",
        "- [x] Permanent track identifiers preserved",
        "- [x] Configuration commit verified",
        "",
        "### Submission metadata",
        "",
        f"- Base commit: `{prepared['base_commit']}`",
        f"- Submission commit: `{prepared['commit']}`",
        f"- Base fingerprint: `{submission['base_fingerprint']}`",
        f"- Proposed fingerprint: `{submission['proposed_fingerprint']}`",
        "",
        "### Changed files",
        "",
        "- `config/learning.json`",
        "",
        "### Merge requirements",
        "",
        "- [ ] Review proposed learning configuration",
        "- [ ] Automated tests pass",
        "- [ ] Revalidate the latest base configuration",
        "",
        "This pull request must not be merged automatically."
    ])


# ==========================================================
# Create verified draft pull request
# ==========================================================

def create_configuration_pull_request(
    submission,
    prepared,
    cwd=ROOT,
    apply=False
):

    if apply is not True:
        raise ConfigurationTransportError(
            "Explicit apply=True is required to create a PR"
        )

    preview_configuration_transport(
        submission,
        prepared,
        cwd=cwd
    )

    branch = prepared["submission_branch"]

    commit = prepared["commit"]

    if get_remote_submission_commit(
        branch,
        cwd=cwd
    ) != commit:
        raise ConfigurationTransportError(
            "Verified remote submission branch unavailable"
        )

    existing = find_configuration_pull_request(
        branch,
        cwd=cwd
    )

    if existing is not None:

        if (
            existing.get("state") != "OPEN"
            or existing.get("isDraft") is not True
            or existing.get("headRefOid") != commit
        ):
            raise ConfigurationTransportError(
                "Existing pull request requires manual review"
            )

        return existing

    verify_remote_configuration_freshness(
        submission,
        cwd=cwd
    )

    run_command(
        [
            "gh",
            "pr",
            "create",
            "--repo",
            EXPECTED_REPOSITORY,
            "--base",
            DEFAULT_BRANCH,
            "--head",
            branch,
            "--draft",
            "--title",
            "chore: update learning configuration",
            "--body",
            build_configuration_pr_body(
                submission,
                prepared
            )
        ],
        cwd=cwd
    )

    result = find_configuration_pull_request(
        branch,
        cwd=cwd
    )

    if (
        result is None
        or result.get("state") != "OPEN"
        or result.get("isDraft") is not True
        or result.get("headRefOid") != commit
    ):
        raise ConfigurationTransportError(
            "Created pull request verification failed"
        )

    return result


# ==========================================================
# Complete configuration transport
# ==========================================================

def submit_prepared_configuration(
    submission,
    prepared,
    cwd=ROOT,
    apply=False
):

    package = copy.deepcopy(submission)

    preparation = copy.deepcopy(prepared)

    # Preview operations do not acquire write locks.
    if apply is not True:

        return _submit_prepared_configuration(
            package,
            preparation,
            cwd=cwd,
            apply=False
        )

    # Hold the lock across validation and any resulting writes.
    with configuration_operation_lock(package, cwd=cwd):

        return _submit_prepared_configuration(
            package,
            preparation,
            cwd=cwd,
            apply=True
        )


def _submit_prepared_configuration(
    submission,
    prepared,
    cwd=ROOT,
    apply=False
):

    package = copy.deepcopy(submission)

    preparation = copy.deepcopy(prepared)

    result = preview_configuration_transport(
        package,
        preparation,
        cwd=cwd
    )

    # Preview is the default behaviour.

    if apply is not True:
        return result

    pushed_commit = push_configuration_branch(
        package,
        preparation,
        cwd=cwd,
        apply=True
    )

    pull_request = create_configuration_pull_request(
        package,
        preparation,
        cwd=cwd,
        apply=True
    )

    result.update({
        "preview": False,
        "pushed": True,
        "pushed_commit": pushed_commit,
        "pull_request_created": True,
        "pull_request": pull_request
    })

    return result


# ==========================================================
# High-level configuration submission workflow
# ==========================================================

def preview_configuration_submission(
    submission,
    cwd=ROOT
):

    package = copy.deepcopy(submission)

    access = inspect_repository_access(cwd)

    if not access["can_write"]:

        raise ConfigurationTransportError(
            "GitHub write permission unavailable"
        )

    if access["visibility"] != "PRIVATE":

        raise ConfigurationTransportError(
            "Unexpected repository visibility"
        )

    verify_push_destination(cwd)

    result = inspect_remote_submission(
        package,
        cwd=cwd
    )

    return {

        "repository": EXPECTED_REPOSITORY,

        "username": access["username"],

        "base_branch": DEFAULT_BRANCH,

        "base_commit": result["base_commit"],

        "base_fingerprint":
            package["base_fingerprint"],

        "proposed_fingerprint":
            package["proposed_fingerprint"],

        "inspection": result["inspection"],

        "preview": True,

        "local_commit_created": False,

        "submission_branch_created": False,

        "pushed": False,

        "pull_request_created": False
    }


# ==========================================================
# Complete submission workflow
# ==========================================================

def submit_configuration(
    submission,
    cwd=ROOT,
    apply=False
):

    package = copy.deepcopy(submission)

    preview = preview_configuration_submission(
        package,
        cwd=cwd
    )

    # Default preview mode performs no repository writes.

    if apply is not True:

        return preview

    # Prepare an isolated configuration commit.

    prepared = prepare_configuration_commit(
        package,
        cwd=cwd
    )

    # Submit the verified configuration commit.

    transport = submit_prepared_configuration(

        package,

        prepared,

        cwd=cwd,

        apply=True
    )

    preview.update({

        "preview": False,

        "local_commit_created":
            prepared["local_commit_created"],

        "submission_branch_created":
            prepared["submission_branch_created"],

        "reused_existing_commit":
            prepared["reused_existing_commit"],

        "base_commit": prepared["base_commit"],

        "submission_branch":
            prepared["submission_branch"],

        "submission_commit":
            prepared["commit"],

        "pushed": transport["pushed"],

        "pull_request_created":
            transport["pull_request_created"],

        "pull_request": transport["pull_request"]
    })

    return preview


# ==========================================================
# Format submission workflow result
# ==========================================================

def format_configuration_submission_result(result):

    lines = [

        "Learning configuration submission",

        "=" * 60,

        f"Repository: {result['repository']}",

        f"Authenticated account: {result['username']}",

        f"Base branch: {result['base_branch']}",

        f"Base commit: {result['base_commit']}",

        f"Base fingerprint: {result['base_fingerprint']}",

        f"Proposed fingerprint: {result['proposed_fingerprint']}",

        ""
    ]

    summary = result["inspection"]["summary"]

    lines.extend([

        "Configuration change summary",

        "-" * 60,

        f"Added tracks: {summary['added']}",

        f"Modified tracks: {summary['modified']}",

        f"Unchanged tracks: {summary['unchanged']}",

        f"Modified fields: {summary['changed_fields']}",

        "Track order changed: "
        + ("Yes" if summary["order_changed"] else "No"),

        ""
    ])

    for track in result["inspection"]["added"]:

        lines.append(
            f"+ {track['id']}: "
            f"{json.dumps(track['name'], ensure_ascii=True)}"
        )

        for field in sorted(track):

            if field in ("id", "name"):

                continue

            lines.append(
                f"    {json.dumps(field, ensure_ascii=True)}: "
                f"{json.dumps(track[field], ensure_ascii=True)}"
            )

    for track in result["inspection"]["modified"]:

        lines.append(

            f"~ {track['id']}: "

            f"{json.dumps(track['name'], ensure_ascii=True)}"
        )

        for change in track["changes"]:

            field = json.dumps(
                change["field"],
                ensure_ascii=True
            )

            before = json.dumps(
                change["before"],
                ensure_ascii=True
            )

            after = json.dumps(
                change["after"],
                ensure_ascii=True
            )

            operation = change["operation"]

            if operation == "added":

                lines.append(
                    f"    + {field}: {after}"
                )

            elif operation == "removed":

                lines.append(
                    f"    - {field}: {before}"
                )

            else:

                lines.append(
                    f"    ~ {field}: {before} -> {after}"
                )

    ordering = result["inspection"]["ordering"]

    if ordering["changed"]:

        lines.extend([

            "",

            "Track ordering:",

            "Before: " + json.dumps(ordering["before"]),

            "After: " + json.dumps(ordering["after"])
        ])

    lines.extend([

        "",

        "=" * 60
    ])

    if result["preview"]:

        lines.extend([

            "Submission mode: PREVIEW",

            "Local commit created: No",

            "Submission branch created: No",

            "GitHub push: No",

            "Pull request created: No",

            "Repository changes: None",

            "",

            "No configuration changes have been applied."
        ])

    else:

        lines.extend([

            "Submission mode: APPLIED",

            f"Submission branch: "
            f"{result['submission_branch']}",

            f"Submission commit: "
            f"{result['submission_commit']}",

            "GitHub push: Yes",

            "Draft pull request created: Yes",

            f"Pull request: "
            f"{result['pull_request']['url']}",

            "",

            "The main branch has not been modified.",

            "Review and merge the pull request separately."
        ])

    return "\n".join(lines)


# ==========================================================
# Configuration submission recovery
# ==========================================================

RECOVERY_STATES = frozenset({
    "local_only",
    "pushed",
    "draft_pr_created",
    "stale_configuration",
    "remote_conflict",
    "manual_review"
})


class ConfigurationRecoveryError(GitIntegrationError):
    """Raised when a submission cannot be recovered safely."""


# ==========================================================
# Inspect existing submission state
# ==========================================================

def inspect_submission_recovery(
    submission,
    prepared,
    cwd=ROOT
):

    package = copy.deepcopy(submission)

    preparation = copy.deepcopy(prepared)

    # Verify repository identity and existing authentication.

    access = inspect_repository_access(cwd)

    if not access["can_write"]:
        raise ConfigurationRecoveryError(
            "Repository write permission unavailable"
        )

    if access["visibility"] != "PRIVATE":
        raise ConfigurationRecoveryError(
            "Unexpected repository visibility"
        )

    verify_push_destination(cwd)

    # Verify the exact local submission commit.

    verify_prepared_submission(
        package,
        preparation,
        cwd=cwd
    )

    branch = preparation["submission_branch"]

    commit = preparation["commit"]

    result = {
        "repository": EXPECTED_REPOSITORY,
        "submission_branch": branch,
        "submission_commit": commit,
        "remote_commit": None,
        "pull_request": None,
        "state": None,
        "can_resume": False,
        "configuration_fresh": False,
        "repository_changes": False
    }

    # Inspect remote branch.

    remote_commit = get_remote_submission_commit(
        branch,
        cwd=cwd
    )

    result["remote_commit"] = remote_commit

    # Inspect existing pull request.

    pull_request = find_configuration_pull_request(
        branch,
        cwd=cwd
    )

    result["pull_request"] = pull_request

    # Reject a conflicting remote branch.

    if (
        remote_commit is not None
        and remote_commit != commit
    ):

        result["state"] = "remote_conflict"

        return result

    # An existing PR must match the prepared commit.

    if pull_request is not None:

        if (
            pull_request.get("state") != "OPEN"
            or pull_request.get("isDraft") is not True
            or pull_request.get("headRefOid") != commit
            or remote_commit != commit
        ):

            result["state"] = "manual_review"

            return result

    # Verify latest production configuration.

    try:

        verify_remote_configuration_freshness(
            package,
            cwd=cwd
        )

    except ConfigurationError as exc:

        if isinstance(exc, ConfigurationConflictError):

            result["state"] = "stale_configuration"

            return result

        raise

    result["configuration_fresh"] = True

    # Determine recovery state.

    if pull_request is not None:

        result["state"] = "draft_pr_created"

    elif remote_commit == commit:

        result["state"] = "pushed"

        result["can_resume"] = True

    else:

        result["state"] = "local_only"

        result["can_resume"] = True

    return result


# ==========================================================
# Resume an existing configuration submission
# ==========================================================

def resume_configuration_submission(
    submission,
    prepared,
    cwd=ROOT,
    apply=False
):

    package = copy.deepcopy(submission)

    preparation = copy.deepcopy(prepared)

    # Preview operations do not acquire write locks.
    if apply is not True:

        return _resume_configuration_submission(
            package,
            preparation,
            cwd=cwd,
            apply=False
        )

    # Hold the lock across validation and any resulting writes.
    with configuration_operation_lock(package, cwd=cwd):

        return _resume_configuration_submission(
            package,
            preparation,
            cwd=cwd,
            apply=True
        )


def _resume_configuration_submission(
    submission,
    prepared,
    cwd=ROOT,
    apply=False
):

    package = copy.deepcopy(submission)

    preparation = copy.deepcopy(prepared)

    recovery = inspect_submission_recovery(
        package,
        preparation,
        cwd=cwd
    )

    result = {
        "preview": apply is not True,
        "recovery": recovery,
        "resumed": False,
        "pushed": False,
        "pull_request_created": False
    }

    # Recovery preview is the default.

    if apply is not True:

        return result

    # Existing valid draft PR requires no additional writes.

    if recovery["state"] == "draft_pr_created":

        result["existing_pull_request"] = (
            recovery["pull_request"]
        )

        return result

    # Reject unsafe recovery states.

    if not recovery["can_resume"]:

        raise ConfigurationRecoveryError(
            "Submission recovery requires manual review: "
            + recovery["state"]
        )

    # Reuse the verified prepared submission.
    # Do not generate a new branch or local commit.

    transport = _submit_prepared_configuration(
        package,
        preparation,
        cwd=cwd,
        apply=True
    )

    result.update({
        "resumed": True,
        "pushed": transport["pushed"],
        "pull_request_created":
            transport["pull_request_created"],
        "pull_request": transport["pull_request"]
    })

    return result
