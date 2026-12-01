
import copy
import json
import tempfile
import unittest

from pathlib import Path

from scripts.configuration import (
    ConfigurationError,
    canonical_stringify,
    serialize_configuration,
    configuration_fingerprint,
    sha256,
    load_json,
    load_configuration
)


class TestConfigurationSerialization(unittest.TestCase):

    def setUp(self):

        self.config = {
            "start_date": "2026-12-01",
            "timezone": "Asia/Kolkata",
            "tracks": [
                {
                    "id": "ml",
                    "name": "Machine Learning",
                    "status": "active",
                    "minutes": 60
                },
                {
                    "id": "fleet",
                    "name": "Multi-robot fleet",
                    "status": "active",
                    "minutes": 90
                }
            ]
        }

        self.original = copy.deepcopy(
            self.config
        )


    # ======================================================
    # Canonical JSON serialization
    # ======================================================

    def test_object_properties_sorted(self):

        value = {
            "z": 1,
            "a": 2,
            "m": 3
        }

        self.assertEqual(
            canonical_stringify(value),
            '{"a":2,"m":3,"z":1}'
        )


    def test_nested_properties_sorted(self):

        value = {
            "z": {
                "b": 2,
                "a": 1
            },
            "a": 0
        }

        self.assertEqual(
            canonical_stringify(value),
            '{"a":0,"z":{"a":1,"b":2}}'
        )


    def test_array_order_preserved(self):

        self.assertEqual(
            canonical_stringify([3, 1, 2]),
            "[3,1,2]"
        )


    def test_empty_object(self):

        self.assertEqual(
            canonical_stringify({}),
            "{}"
        )


    def test_empty_array(self):

        self.assertEqual(
            canonical_stringify([]),
            "[]"
        )


    def test_boolean_and_null_serialization(self):

        self.assertEqual(
            canonical_stringify([
                True,
                False,
                None
            ]),
            "[true,false,null]"
        )


    def test_unicode_preserved(self):

        value = {
            "language": "தமிழ்",
            "robot": "ロボット"
        }

        result = canonical_stringify(value)

        self.assertIn("தமிழ்", result)

        self.assertIn("ロボット", result)

        self.assertEqual(
            json.loads(result),
            value
        )


    def test_utf16_property_ordering(self):

        value = {
            "\ue000": 1,
            "\U00010000": 2
        }

        expected = (
            '{"\U00010000":2,"\ue000":1}'
        )

        self.assertEqual(
            canonical_stringify(value),
            expected
        )


    def test_control_characters_escaped(self):

        value = {
            "message": "Line 1\nLine 2\t\"Robot\""
        }

        serialized = canonical_stringify(value)

        self.assertEqual(
            json.loads(serialized),
            value
        )

        self.assertIn("\\n", serialized)

        self.assertIn("\\t", serialized)

        self.assertIn('\\"', serialized)


    # ======================================================
    # Number and data validation
    # ======================================================

    def test_safe_integer_boundaries(self):

        maximum = 9007199254740991

        self.assertEqual(
            canonical_stringify(maximum),
            str(maximum)
        )

        self.assertEqual(
            canonical_stringify(-maximum),
            str(-maximum)
        )


    def test_unsafe_integers_rejected(self):

        for value in (
            9007199254740992,
            -9007199254740992
        ):

            with self.subTest(value=value):

                with self.assertRaises(
                    ConfigurationError
                ):

                    canonical_stringify(value)


    def test_floating_point_numbers_rejected(self):

        for value in (
            1.5,
            60.0,
            float("nan"),
            float("inf"),
            float("-inf")
        ):

            with self.subTest(value=value):

                with self.assertRaises(
                    ConfigurationError
                ):

                    canonical_stringify(value)


    def test_unsupported_data_types_rejected(self):

        for value in (
            {1, 2, 3},
            (1, 2),
            b"robot",
            object()
        ):

            with self.subTest(value=type(value)):

                with self.assertRaises(
                    ConfigurationError
                ):

                    canonical_stringify(value)


    def test_non_string_object_keys_rejected(self):

        with self.assertRaises(
            ConfigurationError
        ):

            canonical_stringify({
                1: "invalid"
            })


    def test_circular_list_rejected(self):

        value = []

        value.append(value)

        with self.assertRaises(
            ConfigurationError
        ):

            canonical_stringify(value)


    def test_circular_object_rejected(self):

        value = {}

        value["self"] = value

        with self.assertRaises(
            ConfigurationError
        ):

            canonical_stringify(value)


    def test_shared_non_circular_reference_allowed(self):

        shared = {
            "minutes": 60
        }

        value = [
            shared,
            shared
        ]

        self.assertEqual(
            canonical_stringify(value),
            '[{"minutes":60},{"minutes":60}]'
        )


    def test_invalid_unicode_rejected(self):

        for value in (
            "\ud800",
            "\udfff"
        ):

            with self.subTest(value=repr(value)):

                with self.assertRaises(
                    ConfigurationError
                ):

                    canonical_stringify(value)


    def test_invalid_unicode_key_rejected(self):

        with self.assertRaises(
            ConfigurationError
        ):

            canonical_stringify({
                "\ud800": 1
            })


    # ======================================================
    # Configuration serialization
    # ======================================================

    def test_pretty_configuration_round_trip(self):

        serialized = serialize_configuration(
            self.config,
            pretty=True
        )

        self.assertEqual(
            json.loads(serialized),
            self.config
        )


    def test_pretty_configuration_has_final_newline(self):

        serialized = serialize_configuration(
            self.config,
            pretty=True
        )

        self.assertTrue(
            serialized.endswith("\n")
        )


    def test_canonical_configuration_round_trip(self):

        serialized = serialize_configuration(
            self.config,
            pretty=False
        )

        self.assertEqual(
            json.loads(serialized),
            self.config
        )


    def test_canonical_configuration_has_no_final_newline(self):

        serialized = serialize_configuration(
            self.config,
            pretty=False
        )

        self.assertFalse(
            serialized.endswith("\n")
        )


    # ======================================================
    # SHA-256 and configuration fingerprints
    # ======================================================

    def test_sha256_known_reference(self):

        expected = (
            "ba7816bf8f01cfea414140de5dae2223"
            "b00361a396177a9cb410ff61f20015ad"
        )

        self.assertEqual(
            sha256("abc"),
            expected
        )


    def test_sha256_requires_string(self):

        with self.assertRaises(
            ConfigurationError
        ):

            sha256(b"abc")


    def test_fingerprint_hexadecimal_format(self):

        fingerprint = configuration_fingerprint(
            self.config
        )

        self.assertRegex(
            fingerprint,
            r"^[a-f0-9]{64}$"
        )


    def test_identical_configurations_match(self):

        first = configuration_fingerprint(
            self.config
        )

        second = configuration_fingerprint(
            copy.deepcopy(self.config)
        )

        self.assertEqual(first, second)


    def test_property_order_does_not_change_fingerprint(self):

        reordered = dict(
            reversed(
                list(self.config.items())
            )
        )

        reordered["tracks"] = [

            dict(reversed(list(track.items())))

            for track in self.config["tracks"]
        ]

        self.assertEqual(
            configuration_fingerprint(self.config),
            configuration_fingerprint(reordered)
        )


    def test_modified_duration_changes_fingerprint(self):

        modified = copy.deepcopy(
            self.config
        )

        modified["tracks"][0]["minutes"] = 90

        self.assertNotEqual(
            configuration_fingerprint(self.config),
            configuration_fingerprint(modified)
        )


    def test_track_order_changes_fingerprint(self):

        modified = copy.deepcopy(
            self.config
        )

        modified["tracks"].reverse()

        self.assertNotEqual(
            configuration_fingerprint(self.config),
            configuration_fingerprint(modified)
        )


    def test_fingerprint_matches_canonical_sha256(self):

        canonical = serialize_configuration(
            self.config,
            pretty=False
        )

        self.assertEqual(
            configuration_fingerprint(self.config),
            sha256(canonical)
        )


    def test_serialization_preserves_original(self):

        serialize_configuration(
            self.config
        )

        configuration_fingerprint(
            self.config
        )

        self.assertEqual(
            self.config,
            self.original
        )


    # ======================================================
    # JSON file loading
    # ======================================================

    def test_configuration_file_round_trip(self):

        with tempfile.TemporaryDirectory() as directory:

            path = Path(directory) / "learning.json"

            path.write_text(
                serialize_configuration(self.config),
                encoding="utf-8"
            )

            self.assertEqual(
                load_configuration(path),
                self.config
            )


    def test_duplicate_json_properties_rejected(self):

        with tempfile.TemporaryDirectory() as directory:

            path = Path(directory) / "duplicate.json"

            path.write_text(
                '{"minutes":60,"minutes":90}',
                encoding="utf-8"
            )

            with self.assertRaises(
                ConfigurationError
            ):

                load_json(path)


    def test_nonstandard_json_constants_rejected(self):

        with tempfile.TemporaryDirectory() as directory:

            path = Path(directory) / "invalid.json"

            for constant in (
                "NaN",
                "Infinity",
                "-Infinity"
            ):

                with self.subTest(constant=constant):

                    path.write_text(
                        '{"value":' + constant + '}',
                        encoding="utf-8"
                    )

                    with self.assertRaises(
                        ConfigurationError
                    ):

                        load_json(path)


    def test_invalid_json_syntax_rejected(self):

        with tempfile.TemporaryDirectory() as directory:

            path = Path(directory) / "invalid.json"

            path.write_text(
                '{"minutes":}',
                encoding="utf-8"
            )

            with self.assertRaises(ValueError):

                load_json(path)


if __name__ == "__main__":
    unittest.main()
