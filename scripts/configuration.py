
#!/usr/bin/env python3

"""
Learning configuration persistence.

Provides deterministic JSON serialization and SHA-256
fingerprinting compatible with the JavaScript configuration
export module.

Repository write operations are not enabled at this stage.
"""

import argparse
import copy
import hashlib
import hmac
import json
import re
import sys

from pathlib import Path


# ==========================================================
# Reuse existing learning configuration validation
# ==========================================================

if __package__:

    from .tracks import (
        validate_config,
        TrackValidationError
    )

else:

    from tracks import (
        validate_config,
        TrackValidationError
    )


# ==========================================================
# Configuration constants
# ==========================================================

ROOT = Path(__file__).resolve().parents[1]

CONFIG_PATH = ROOT / "config" / "learning.json"

CONFIGURATION_SCHEMA_VERSION = 1

CONFIGURATION_TARGET = "config/learning.json"

CONFIGURATION_FILENAME = "learning.json"

SUBMISSION_FILENAME = (
    "learning-configuration-submission.json"
)

MAX_SAFE_INTEGER = 9007199254740991


# ==========================================================
# Configuration persistence errors
# ==========================================================

class ConfigurationError(ValueError):
    """Raised when configuration persistence validation fails."""


# ==========================================================
# Unicode validation
# ==========================================================

def validate_unicode(value):

    try:

        value.encode("utf-8")

    except UnicodeEncodeError as exc:

        raise ConfigurationError(
            "Invalid Unicode surrogate pair"
        ) from exc


# ==========================================================
# JavaScript-compatible object key ordering
# ==========================================================

def utf16_sort_key(value):

    validate_unicode(value)

    return value.encode("utf-16-be")


# ==========================================================
# Deterministic JSON serialization
# ==========================================================

def _serialize_value(value, ancestors):

    # JSON null.

    if value is None:

        return "null"


    # JSON strings.

    if isinstance(value, str):

        validate_unicode(value)

        return json.dumps(
            value,
            ensure_ascii=False
        )


    # JSON booleans.

    if type(value) is bool:

        return "true" if value else "false"


    # JSON numbers.
    # Match the JavaScript safe integer restriction.

    if type(value) is int:

        if abs(value) > MAX_SAFE_INTEGER:

            raise ConfigurationError(
                "Configuration numbers must be safe integers"
            )

        return str(value)


    if type(value) is float:

        raise ConfigurationError(
            "Configuration numbers must be safe integers"
        )


    # Accept JSON-compatible containers only.

    if not isinstance(value, (list, dict)):

        raise ConfigurationError(
            f"Unsupported JSON value: {type(value).__name__}"
        )


    # Detect circular references.

    identifier = id(value)

    if identifier in ancestors:

        raise ConfigurationError(
            "Circular JSON references are not supported"
        )

    ancestors.add(identifier)

    try:

        # Preserve array ordering.

        if isinstance(value, list):

            items = [

                _serialize_value(
                    item,
                    ancestors
                )

                for item in value
            ]

            return "[" + ",".join(items) + "]"


        # JSON object property names must be strings.

        for key in value:

            if not isinstance(key, str):

                raise ConfigurationError(
                    "JSON object keys must be strings"
                )

            validate_unicode(key)


        # Match JavaScript UTF-16 key ordering.

        keys = sorted(
            value.keys(),
            key=utf16_sort_key
        )

        properties = []

        for key in keys:

            serialized_key = json.dumps(
                key,
                ensure_ascii=False
            )

            serialized_value = _serialize_value(
                value[key],
                ancestors
            )

            properties.append(
                serialized_key + ":" + serialized_value
            )


        return "{" + ",".join(properties) + "}"


    finally:

        ancestors.remove(identifier)


# ==========================================================
# Public canonical serialization
# ==========================================================

def canonical_stringify(value):

    return _serialize_value(
        value,
        set()
    )


# ==========================================================
# Serialize a learning configuration
# ==========================================================

def serialize_configuration(config, pretty=True):

    validate_config(config)

    canonical = canonical_stringify(config)

    if not pretty:

        return canonical

    return json.dumps(
        config,
        indent=2,
        ensure_ascii=False,
        allow_nan=False
    ) + "\n"


# ==========================================================
# SHA-256 hashing
# ==========================================================

def sha256(text):

    if not isinstance(text, str):

        raise ConfigurationError(
            "SHA-256 input must be a string"
        )

    validate_unicode(text)

    return hashlib.sha256(
        text.encode("utf-8")
    ).hexdigest()


# ==========================================================
# Configuration fingerprint
# ==========================================================

def configuration_fingerprint(config):

    serialized = serialize_configuration(
        config,
        pretty=False
    )

    return sha256(serialized)


# ==========================================================
# Strict JSON loading
# ==========================================================

def reject_duplicate_keys(pairs):

    result = {}

    for key, value in pairs:

        if key in result:

            raise ConfigurationError(
                f"Duplicate JSON property: {key}"
            )

        result[key] = value

    return result


def reject_invalid_constant(value):

    raise ConfigurationError(
        f"Unsupported JSON constant: {value}"
    )


def load_json(path):

    path = Path(path)

    with path.open(
        encoding="utf-8"
    ) as file:

        result = json.load(
            file,
            object_pairs_hook=reject_duplicate_keys,
            parse_constant=reject_invalid_constant
        )

    # Validate the complete supported JSON structure.

    canonical_stringify(result)

    return result


# ==========================================================
# Load a persistence-compatible configuration
# ==========================================================

def load_configuration(path=CONFIG_PATH):

    config = load_json(path)

    return validate_config(config)


# ==========================================================
# Submission package constants
# ==========================================================

FINGERPRINT_PATTERN = re.compile(
    r"[a-f0-9]{64}"
)

SUBMISSION_FIELDS = frozenset({

    "schema_version",

    "target",

    "base_fingerprint",

    "proposed_fingerprint",

    "configuration"
})


# ==========================================================
# Submission-specific errors
# ==========================================================

class SubmissionValidationError(ConfigurationError):
    """Raised when a submission package is invalid."""


class ConfigurationConflictError(ConfigurationError):
    """Raised when the original configuration has changed."""


# ==========================================================
# Fingerprint validation
# ==========================================================

def validate_fingerprint(value, field):

    if (
        not isinstance(value, str)
        or FINGERPRINT_PATTERN.fullmatch(value) is None
    ):

        raise SubmissionValidationError(
            f"{field} must be a valid SHA-256 fingerprint"
        )

    return value


# ==========================================================
# Configuration transition validation
# ==========================================================

def validate_configuration_transition(
    original,
    proposed
):

    validate_config(original)

    validate_config(proposed)

    canonical_stringify(original)

    canonical_stringify(proposed)


    # Protect global learning start date.

    if original["start_date"] != proposed["start_date"]:

        raise SubmissionValidationError(
            "Global learning start date cannot be modified"
        )


    # Protect global timezone.

    if original["timezone"] != proposed["timezone"]:

        raise SubmissionValidationError(
            "Global learning timezone cannot be modified"
        )


    # Preserve all existing permanent track identifiers.

    proposed_ids = {

        track["id"]

        for track in proposed["tracks"]
    }


    for track in original["tracks"]:

        if track["id"] not in proposed_ids:

            raise SubmissionValidationError(

                "Permanent track ID cannot be removed: "
                f"{track['id']}"
            )


    # Protect all unrelated global configuration fields.

    original_settings = {

        key: value

        for key, value in original.items()

        if key != "tracks"
    }


    proposed_settings = {

        key: value

        for key, value in proposed.items()

        if key != "tracks"
    }


    if (

        canonical_stringify(original_settings)

        != canonical_stringify(proposed_settings)

    ):

        raise SubmissionValidationError(
            "Global configuration fields cannot be modified"
        )


    return True


# ==========================================================
# Create a configuration submission package
# ==========================================================

def create_submission_package(
    original,
    proposed
):

    original_snapshot = copy.deepcopy(original)

    proposed_snapshot = copy.deepcopy(proposed)


    validate_configuration_transition(

        original_snapshot,

        proposed_snapshot
    )


    base_fingerprint = configuration_fingerprint(

        original_snapshot
    )


    proposed_fingerprint = configuration_fingerprint(

        proposed_snapshot
    )


    if hmac.compare_digest(

        base_fingerprint,

        proposed_fingerprint

    ):

        raise SubmissionValidationError(

            "No configuration changes to submit"
        )


    return {

        "schema_version":
            CONFIGURATION_SCHEMA_VERSION,

        "target":
            CONFIGURATION_TARGET,

        "base_fingerprint":
            base_fingerprint,

        "proposed_fingerprint":
            proposed_fingerprint,

        "configuration":
            proposed_snapshot
    }


# ==========================================================
# Validate submission package structure
# ==========================================================

def validate_submission_package(submission):

    if not isinstance(submission, dict):

        raise SubmissionValidationError(
            "Submission package must be an object"
        )


    canonical_stringify(submission)


    supplied_fields = set(submission)


    missing_fields = (

        SUBMISSION_FIELDS - supplied_fields
    )


    if missing_fields:

        raise SubmissionValidationError(

            "Missing submission fields: "

            + ", ".join(sorted(missing_fields))
        )


    unexpected_fields = (

        supplied_fields - SUBMISSION_FIELDS
    )


    if unexpected_fields:

        raise SubmissionValidationError(

            "Unsupported submission fields: "

            + ", ".join(sorted(unexpected_fields))
        )


    # Reject boolean values as schema versions.
    # Python otherwise treats True as equal to 1.

    if (

        type(submission["schema_version"]) is not int

        or submission["schema_version"]
            != CONFIGURATION_SCHEMA_VERSION

    ):

        raise SubmissionValidationError(
            "Unsupported submission schema version"
        )


    if submission["target"] != CONFIGURATION_TARGET:

        raise SubmissionValidationError(
            "Invalid configuration submission target"
        )


    validate_fingerprint(

        submission["base_fingerprint"],

        "base_fingerprint"
    )


    validate_fingerprint(

        submission["proposed_fingerprint"],

        "proposed_fingerprint"
    )


    if hmac.compare_digest(

        submission["base_fingerprint"],

        submission["proposed_fingerprint"]

    ):

        raise SubmissionValidationError(

            "Submission contains no configuration changes"
        )


    validate_config(
        submission["configuration"]
    )


    return submission


# ==========================================================
# Verify proposed configuration integrity
# ==========================================================

def verify_submission_integrity(submission):

    validate_submission_package(submission)


    actual_fingerprint = configuration_fingerprint(

        submission["configuration"]
    )


    if not hmac.compare_digest(

        actual_fingerprint,

        submission["proposed_fingerprint"]

    ):

        raise SubmissionValidationError(

            "Proposed configuration fingerprint mismatch"
        )


    return True


# ==========================================================
# Verify submission against current configuration
# ==========================================================

def verify_submission_against_base(
    submission,
    current_config
):

    submission_snapshot = copy.deepcopy(

        submission
    )


    current_snapshot = copy.deepcopy(

        current_config
    )


    verify_submission_integrity(

        submission_snapshot
    )


    current_fingerprint = configuration_fingerprint(

        current_snapshot
    )


    if not hmac.compare_digest(

        current_fingerprint,

        submission_snapshot["base_fingerprint"]

    ):

        raise ConfigurationConflictError(

            "Configuration conflict: "
            "the original configuration has changed"
        )


    validate_configuration_transition(

        current_snapshot,

        submission_snapshot["configuration"]
    )


    return True


# ==========================================================
# Serialize a validated submission package
# ==========================================================

def serialize_submission_package(
    submission,
    pretty=True
):

    snapshot = copy.deepcopy(submission)


    verify_submission_integrity(snapshot)


    if not pretty:

        return canonical_stringify(snapshot)


    return json.dumps(

        snapshot,

        indent=2,

        ensure_ascii=False,

        allow_nan=False

    ) + "\n"


# ==========================================================
# Load a submission package from disk
# ==========================================================

def load_submission(path):

    submission = load_json(path)


    verify_submission_integrity(submission)


    return submission


# ==========================================================
# Configuration change inspection
# ==========================================================

def inspect_configuration_changes(
    original,
    proposed
):

    validate_configuration_transition(
        original,
        proposed
    )

    original_tracks = {
        track["id"]: track
        for track in original["tracks"]
    }

    proposed_tracks = {
        track["id"]: track
        for track in proposed["tracks"]
    }

    added = []

    modified = []

    unchanged = []


    for track in proposed["tracks"]:

        track_id = track["id"]


        # --------------------------------------------------
        # Newly added track
        # --------------------------------------------------

        if track_id not in original_tracks:

            added.append(
                copy.deepcopy(track)
            )

            continue


        # --------------------------------------------------
        # Compare existing track fields
        # --------------------------------------------------

        before = original_tracks[track_id]

        after = proposed_tracks[track_id]

        changes = []

        fields = sorted(
            set(before) | set(after),
            key=utf16_sort_key
        )


        for field in fields:

            before_present = field in before

            after_present = field in after


            # Newly introduced field.

            if not before_present:

                changes.append({
                    "field": field,
                    "operation": "added",
                    "before": None,
                    "after": copy.deepcopy(after[field])
                })

                continue


            # Removed optional field.

            if not after_present:

                changes.append({
                    "field": field,
                    "operation": "removed",
                    "before": copy.deepcopy(before[field]),
                    "after": None
                })

                continue


            # Changed existing field.

            if (

                canonical_stringify(before[field])

                != canonical_stringify(after[field])

            ):

                changes.append({
                    "field": field,
                    "operation": "modified",
                    "before": copy.deepcopy(before[field]),
                    "after": copy.deepcopy(after[field])
                })


        # --------------------------------------------------
        # Classify the existing track
        # --------------------------------------------------

        if changes:

            modified.append({
                "id": track_id,
                "name": after["name"],
                "changes": changes
            })

        else:

            unchanged.append(track_id)


    # ------------------------------------------------------
    # Detect changes to the relative order of existing tracks
    # ------------------------------------------------------

    original_order = [
        track["id"]
        for track in original["tracks"]
    ]

    proposed_order = [
        track["id"]
        for track in proposed["tracks"]
    ]

    existing_proposed_order = [

        track_id

        for track_id in proposed_order

        if track_id in original_tracks
    ]

    order_changed = (
        original_order != existing_proposed_order
    )


    # ------------------------------------------------------
    # Build structured inspection result
    # ------------------------------------------------------

    return {

        "summary": {

            "original_tracks":
                len(original_tracks),

            "proposed_tracks":
                len(proposed_tracks),

            "added":
                len(added),

            "modified":
                len(modified),

            "unchanged":
                len(unchanged),

            "changed_fields":
                sum(
                    len(track["changes"])
                    for track in modified
                ),

            "order_changed":
                order_changed
        },

        "added": added,

        "modified": modified,

        "unchanged": unchanged,

        "ordering": {

            "changed": order_changed,

            "before": original_order,

            "after": proposed_order
        }
    }


# ==========================================================
# Inspect validated submission
# ==========================================================

def inspect_submission(
    submission,
    current_config
):

    submission_snapshot = copy.deepcopy(
        submission
    )

    current_snapshot = copy.deepcopy(
        current_config
    )

    verify_submission_against_base(

        submission_snapshot,

        current_snapshot
    )

    result = inspect_configuration_changes(

        current_snapshot,

        submission_snapshot["configuration"]
    )

    result["schema_version"] = (
        submission_snapshot["schema_version"]
    )

    result["target"] = (
        submission_snapshot["target"]
    )

    result["base_fingerprint"] = (
        submission_snapshot["base_fingerprint"]
    )

    result["proposed_fingerprint"] = (
        submission_snapshot["proposed_fingerprint"]
    )

    return result


# ==========================================================
# Safe terminal value formatting
# ==========================================================

def format_preview_value(value):

    # ASCII JSON prevents terminal control characters
    # from being interpreted as terminal instructions.

    return json.dumps(

        value,

        ensure_ascii=True,

        allow_nan=False,

        sort_keys=True
    )


# ==========================================================
# Human-readable submission preview
# ==========================================================

def format_submission_preview(result):

    summary = result["summary"]

    lines = [

        "Configuration submission preview",

        "=" * 60,

        "Submission validation: PASSED",

        "",

        f"Schema version: {result['schema_version']}",

        f"Target: {result['target']}",

        f"Base fingerprint: {result['base_fingerprint']}",

        f"Proposed fingerprint: {result['proposed_fingerprint']}",

        "",

        "Configuration summary",

        "-" * 60,

        f"Original tracks: {summary['original_tracks']}",

        f"Proposed tracks: {summary['proposed_tracks']}",

        f"Added tracks: {summary['added']}",

        f"Modified tracks: {summary['modified']}",

        f"Unchanged tracks: {summary['unchanged']}",

        f"Modified fields: {summary['changed_fields']}",

        "Track order changed: "
        + ("Yes" if summary["order_changed"] else "No")
    ]


    # ------------------------------------------------------
    # Display newly added tracks
    # ------------------------------------------------------

    if result["added"]:

        lines.extend([
            "",
            "Added learning tracks",
            "-" * 60
        ])


        for track in result["added"]:

            lines.append(

                f"+ {track['id']}: "

                f"{format_preview_value(track['name'])}"
            )


            for field in sorted(
                track,
                key=utf16_sort_key
            ):

                if field in ("id", "name"):

                    continue

                lines.append(

                    f"    {format_preview_value(field)}: "

                    f"{format_preview_value(track[field])}"
                )


    # ------------------------------------------------------
    # Display modifications to existing tracks
    # ------------------------------------------------------

    if result["modified"]:

        lines.extend([
            "",
            "Modified learning tracks",
            "-" * 60
        ])


        for track in result["modified"]:

            lines.append(

                f"~ {track['id']}: "

                f"{format_preview_value(track['name'])}"
            )


            for change in track["changes"]:

                field = format_preview_value(
                    change["field"]
                )

                operation = change["operation"]


                if operation == "added":

                    lines.append(

                        f"    + {field}: "

                        f"{format_preview_value(change['after'])}"
                    )


                elif operation == "removed":

                    lines.append(

                        f"    - {field}: "

                        f"{format_preview_value(change['before'])}"
                    )


                else:

                    lines.append(

                        f"    ~ {field}: "

                        f"{format_preview_value(change['before'])}"

                        " -> "

                        f"{format_preview_value(change['after'])}"
                    )


    # ------------------------------------------------------
    # Display ordering changes
    # ------------------------------------------------------

    if result["ordering"]["changed"]:

        lines.extend([
            "",
            "Learning track ordering",
            "-" * 60,

            "Before: "

            + format_preview_value(
                result["ordering"]["before"]
            ),

            "After: "

            + format_preview_value(
                result["ordering"]["after"]
            )
        ])


    # ------------------------------------------------------
    # Final safety message
    # ------------------------------------------------------

    lines.extend([
        "",
        "=" * 60,
        "Preview mode: Read-only",
        "Repository changes: None"
    ])

    return "\n".join(lines)

# ==========================================================
# CLI argument parser
# ==========================================================

def create_parser():

    parser = argparse.ArgumentParser(
        description=(
            "Learning configuration persistence tools"
        )
    )

    subparsers = parser.add_subparsers(
        dest="command",
        required=True
    )

    fingerprint_parser = subparsers.add_parser(
        "fingerprint",
        help="Calculate configuration SHA-256 fingerprint"
    )

    fingerprint_parser.add_argument(
        "path",
        nargs="?",
        type=Path,
        default=CONFIG_PATH,
        help="Learning configuration JSON file"
    )

    canonical_parser = subparsers.add_parser(
        "canonical",
        help="Display deterministic configuration JSON"
    )

    canonical_parser.add_argument(
        "path",
        nargs="?",
        type=Path,
        default=CONFIG_PATH,
        help="Learning configuration JSON file"
    )

    validate_parser = subparsers.add_parser(

        "validate",

        help="Validate a configuration submission package"
    )

    validate_parser.add_argument(

        "submission",

        type=Path,

        help="Configuration submission JSON file"
    )

    validate_parser.add_argument(

        "--base",

        type=Path,

        default=CONFIG_PATH,

        help="Original learning configuration JSON file"
    )
    inspect_parser = subparsers.add_parser(

        "inspect",

        help="Preview proposed learning configuration changes"
    )

    inspect_parser.add_argument(

        "submission",

        type=Path,

        help="Configuration submission JSON file"
    )

    inspect_parser.add_argument(

        "--base",

        type=Path,

        default=CONFIG_PATH,

        help="Original learning configuration JSON file"
    )

    inspect_parser.add_argument(

        "--json",

        action="store_true",

        help="Display inspection result as JSON"
    )

    # ======================================================
    # Remote configuration inspection
    # ======================================================

    remote_inspect_parser = subparsers.add_parser(

        "remote-inspect",

        help="Inspect proposed changes against GitHub"
    )

    remote_inspect_parser.add_argument(

        "submission",

        type=Path,

        help="Configuration submission JSON file"
    )

    remote_inspect_parser.add_argument(

        "--json",

        action="store_true",

        help="Display remote inspection as JSON"
    )


    # ======================================================
    # Configuration submission
    # ======================================================

    submit_parser = subparsers.add_parser(

        "submit",

        help="Preview configuration changes against GitHub"
    )

    submit_parser.add_argument(

        "submission",

        type=Path,

        help="Configuration submission JSON file"
    )

    submit_parser.add_argument(

        "--apply",

        action="store_true",

        help="Create and push a configuration branch and draft PR"
    )

    submit_parser.add_argument(

        "--json",

        action="store_true",

        help="Display submission result as JSON"
    )


    # ======================================================
    # Prepare configuration submission
    # ======================================================

    prepare_parser = subparsers.add_parser(
        "prepare",
        help="Prepare a local submission commit and receipt"
    )

    prepare_parser.add_argument(
        "submission",
        help="Path to the configuration submission package"
    )

    prepare_parser.add_argument(
        "--receipt",
        required=True,
        help="Destination for the recovery receipt"
    )

    prepare_parser.add_argument(
        "--json",
        action="store_true",
        help="Print structured JSON output"
    )

    # ======================================================
    # Inspect configuration submission recovery
    # ======================================================

    recover_parser = subparsers.add_parser(
        "recover",
        help="Inspect an existing prepared submission"
    )

    recover_parser.add_argument(
        "submission",
        help="Path to the configuration submission package"
    )

    recover_parser.add_argument(
        "--receipt",
        required=True,
        help="Path to the existing recovery receipt"
    )

    recover_parser.add_argument(
        "--json",
        action="store_true",
        help="Print structured JSON output"
    )

    # ======================================================
    # Resume configuration submission
    # ======================================================

    resume_parser = subparsers.add_parser(
        "resume",
        help="Resume an existing prepared submission"
    )

    resume_parser.add_argument(
        "submission",
        help="Path to the configuration submission package"
    )

    resume_parser.add_argument(
        "--receipt",
        required=True,
        help="Path to the existing recovery receipt"
    )

    resume_parser.add_argument(
        "--apply",
        action="store_true",
        help="Authorize remote branch and draft PR creation"
    )

    resume_parser.add_argument(
        "--json",
        action="store_true",
        help="Print structured JSON output"
    )


    return parser


# ==========================================================
# CLI entry point
# ==========================================================


def main(argv=None):

    parser = create_parser()

    args = parser.parse_args(argv)

    try:

        # ==================================================
        # Configuration fingerprint
        # ==================================================

        if args.command == "fingerprint":

            config = load_configuration(
                args.path
            )

            print(
                configuration_fingerprint(config)
            )


        # ==================================================
        # Canonical configuration serialization
        # ==================================================

        elif args.command == "canonical":

            config = load_configuration(
                args.path
            )

            print(
                serialize_configuration(
                    config,
                    pretty=False
                )
            )


        # ==================================================
        # Submission validation
        # ==================================================

        elif args.command == "validate":

            submission = load_submission(
                args.submission
            )

            current_config = load_configuration(
                args.base
            )

            verify_submission_against_base(
                submission,
                current_config
            )

            print("Submission validation: PASSED")

            print(
                f"Schema version: "
                f"{submission['schema_version']}"
            )

            print(
                f"Target: "
                f"{submission['target']}"
            )

            print(
                f"Base fingerprint: "
                f"{submission['base_fingerprint']}"
            )

            print(
                f"Proposed fingerprint: "
                f"{submission['proposed_fingerprint']}"
            )

            print(
                f"Proposed tracks: "
                f"{len(submission['configuration']['tracks'])}"
            )

            print("Repository changes: None")


        # ==================================================
        # Local submission inspection
        # ==================================================

        elif args.command == "inspect":

            submission = load_submission(
                args.submission
            )

            current_config = load_configuration(
                args.base
            )

            result = inspect_submission(
                submission,
                current_config
            )

            if args.json:

                print(
                    json.dumps(
                        result,
                        indent=2,
                        ensure_ascii=True,
                        allow_nan=False
                    )
                )

            else:

                print(
                    format_submission_preview(result)
                )


        # ==================================================
        # Remote submission inspection
        # ==================================================

        elif args.command == "remote-inspect":

            if __package__:

                from .configuration_git import (
                    inspect_remote_submission
                )

            else:

                from configuration_git import (
                    inspect_remote_submission
                )

            submission = load_submission(
                args.submission
            )

            result = inspect_remote_submission(
                submission
            )

            if args.json:

                print(
                    json.dumps(
                        result,
                        indent=2,
                        ensure_ascii=True,
                        allow_nan=False
                    )
                )

            else:

                print(
                    f"Remote repository: "
                    f"{result['repository']}"
                )

                print(
                    f"Remote branch: "
                    f"{result['branch']}"
                )

                print(
                    f"Remote commit: "
                    f"{result['base_commit']}"
                )

                print()

                print(
                    format_submission_preview(
                        result["inspection"]
                    )
                )


        # ==================================================
        # Configuration submission
        # ==================================================

        elif args.command == "submit":

            if args.apply:

                raise ConfigurationError(
                    "Direct submit --apply is disabled. "
                    "Use prepare --receipt RECEIPT followed by "
                    "resume --receipt RECEIPT --apply."
                )


            if __package__:

                from .configuration_git import (
                    submit_configuration,
                    format_configuration_submission_result
                )

            else:

                from configuration_git import (
                    submit_configuration,
                    format_configuration_submission_result
                )

            submission = load_submission(
                args.submission
            )

            result = submit_configuration(
                submission,
                apply=False
            )

            if args.json:

                print(
                    json.dumps(
                        result,
                        indent=2,
                        ensure_ascii=True,
                        allow_nan=False
                    )
                )

            else:

                print(
                    format_configuration_submission_result(
                        result
                    )
                )


        # ==================================================
        # Receipt-based configuration submission
        # ==================================================

        elif args.command in (
            "prepare",
            "recover",
            "resume"
        ):

            if __package__:

                from .configuration_recovery_cli import (
                    prepare_submission_receipt,
                    recover_submission_receipt,
                    resume_submission_receipt
                )

            else:

                from configuration_recovery_cli import (
                    prepare_submission_receipt,
                    recover_submission_receipt,
                    resume_submission_receipt
                )

            submission = load_submission(
                args.submission
            )

            if args.command == "prepare":

                result = prepare_submission_receipt(
                    submission,
                    args.receipt
                )

            elif args.command == "recover":

                result = recover_submission_receipt(
                    submission,
                    args.receipt
                )

            else:

                result = resume_submission_receipt(
                    submission,
                    args.receipt,
                    apply=args.apply
                )

            if not args.json:

                print(
                    "Configuration operation: "
                    + args.command
                )

                print("=" * 60)

            print(
                json.dumps(
                    result,
                    indent=2,
                    ensure_ascii=True,
                    allow_nan=False
                )
            )

        return 0


    except (

        ConfigurationError,

        TrackValidationError,

        OSError,

        ValueError,

        RecursionError

    ) as exc:

        print(

            f"Configuration error: {exc}",

            file=sys.stderr
        )

        return 1


if __name__ == "__main__":

    if __package__:
        sys.modules[
            f"{__package__}.configuration"
        ] = sys.modules[__name__]

    else:
        sys.modules["configuration"] = (
            sys.modules[__name__]
        )

    sys.exit(main())