"""The Dockerfile's upstream Keycloak pin.

Dependabot updates the pin; it keeps the digest only if one is already there.
"""

from pathlib import Path
import re
import unittest

DOCKERFILE = Path(__file__).resolve().parents[1] / "Dockerfile"
PIN = re.compile(
    r"^FROM quay\.io/keycloak/keycloak:\d+\.\d+\.\d+@sha256:[0-9a-f]{64}$",
    re.IGNORECASE | re.MULTILINE,
)


class DockerfileTests(unittest.TestCase):
    def test_keycloak_is_pinned_by_release_tag_and_digest(self):
        self.assertRegex(DOCKERFILE.read_text(), PIN)


if __name__ == "__main__":
    unittest.main()
