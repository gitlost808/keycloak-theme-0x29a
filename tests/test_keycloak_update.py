"""Selecting and applying the newest upstream Keycloak pin."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import keycloak_update  # noqa: E402

OLD = "sha256:" + "1" * 64
NEW = "sha256:" + "2" * 64


def tag(name, digest=NEW):
    return {"name": name, "manifest_digest": digest}


class KeycloakUpdateTests(unittest.TestCase):
    def test_picks_highest_release_by_version_not_listing_order(self):
        tags = [tag("nightly"), tag("latest"), tag("26.10"), tag("26.9.1"), tag("26.10.0-1"),
                tag("26.10.0", OLD), tag("25.0.12")]
        self.assertEqual(keycloak_update.latest_release(tags), ("26.10.0", OLD))

    def test_no_release_tags_is_an_error(self):
        with self.assertRaises(SystemExit):
            keycloak_update.latest_release([tag("nightly")])

    def test_reads_and_rewrites_only_the_pin(self):
        dockerfile = f"FROM quay.io/keycloak/keycloak:26.8.2@{OLD}\nLABEL x=y\n"
        self.assertEqual(keycloak_update.current_pin(dockerfile), ("26.8.2", OLD))
        self.assertEqual(
            keycloak_update.rewrite_pin(dockerfile, "26.9.0", NEW),
            f"FROM quay.io/keycloak/keycloak:26.9.0@{NEW}\nLABEL x=y\n",
        )

    def test_repository_dockerfile_is_pinned_by_digest(self):
        keycloak_update.current_pin(keycloak_update.DOCKERFILE.read_text())


if __name__ == "__main__":
    unittest.main()
