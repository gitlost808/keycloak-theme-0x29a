"""The Dockerfile's upstream Keycloak pin.

Dependabot updates the pin; it keeps the digest only if one is already there.
Upstream also tags image rebuilds of a release as X.Y.Z-N.
"""

from pathlib import Path
import re
import unittest

DOCKERFILE = Path(__file__).resolve().parents[1] / "Dockerfile"
PIN = re.compile(
    r"^FROM quay\.io/keycloak/keycloak:\d+\.\d+\.\d+(?:-\d+)?@sha256:[0-9a-f]{64}$",
    re.IGNORECASE | re.MULTILINE,
)


class DockerfileTests(unittest.TestCase):
    def test_keycloak_is_pinned_by_release_tag_and_digest(self):
        self.assertRegex(DOCKERFILE.read_text(), PIN)

    def test_accepted_tags(self):
        digest = "@sha256:" + "0" * 64
        for tag, accepted in (("26.8.4", True), ("26.8.4-2", True), ("26.8", False),
                              ("latest", False), ("nightly", False), ("26.8.4-rc1", False)):
            with self.subTest(tag=tag):
                line = f"FROM quay.io/keycloak/keycloak:{tag}"
                self.assertEqual(bool(PIN.search(line + digest)), accepted)
                self.assertIsNone(PIN.search(line))


if __name__ == "__main__":
    unittest.main()
