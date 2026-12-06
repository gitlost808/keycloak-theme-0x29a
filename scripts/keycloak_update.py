#!/usr/bin/env python3
"""Compare the Dockerfile's Keycloak pin with the newest release on quay.io.

Keycloak republishes a release tag (e.g. 26.8.2) whenever its base image is
rebuilt, so an update is either a newer version or a new digest for the pinned
one. Prints key=value lines suitable for $GITHUB_OUTPUT; --write also rewrites
the Dockerfile pin.
"""
import argparse
import json
from pathlib import Path
import re
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
DOCKERFILE = ROOT / "Dockerfile"
REPOSITORY = "quay.io/keycloak/keycloak"
TAGS_URL = "https://quay.io/api/v1/repository/keycloak/keycloak/tag/?onlyActiveTags=true&limit=100&page={page}"
RELEASE = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")
DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
PIN = re.compile(r"^FROM quay\.io/keycloak/keycloak:(?P<version>[^@\s]+)@(?P<digest>sha256:[0-9a-f]{64})$", re.M)
PAGES = 5


def fetch_tags():
    tags = []
    for page in range(1, PAGES + 1):
        with urllib.request.urlopen(TAGS_URL.format(page=page), timeout=30) as response:
            body = json.load(response)
        tags.extend(body["tags"])
        if not body.get("has_additional"):
            break
    return tags


def latest_release(tags):
    """The (version, digest) of the highest X.Y.Z tag; rebuild and moving tags are ignored."""
    releases = [
        (tuple(map(int, match.groups())), tag["name"], tag["manifest_digest"])
        for tag in tags
        if (match := RELEASE.match(tag["name"]))
    ]
    if not releases:
        raise SystemExit("quay.io returned no X.Y.Z Keycloak release tags")
    _, version, digest = max(releases)
    if not DIGEST.match(digest or ""):
        raise SystemExit(f"quay.io returned an unexpected digest for {version}: {digest!r}")
    return version, digest


def current_pin(dockerfile):
    match = PIN.search(dockerfile)
    if not match:
        raise SystemExit("Dockerfile has no digest-pinned quay.io/keycloak/keycloak FROM line")
    return match["version"], match["digest"]


def rewrite_pin(dockerfile, version, digest):
    return PIN.sub(f"FROM {REPOSITORY}:{version}@{digest}", dockerfile, count=1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="update the Dockerfile pin in place")
    write = parser.parse_args().write
    dockerfile = DOCKERFILE.read_text()
    current_version, current_digest = current_pin(dockerfile)
    latest_version, latest_digest = latest_release(fetch_tags())
    if latest_version == current_version:
        kind = "none" if latest_digest == current_digest else "rebuild"
    else:
        kind = "version"
    if write and kind != "none":
        DOCKERFILE.write_text(rewrite_pin(dockerfile, latest_version, latest_digest))
    print(f"current_version={current_version}")
    print(f"current_digest={current_digest}")
    print(f"latest_version={latest_version}")
    print(f"latest_digest={latest_digest}")
    print(f"update={kind}")


if __name__ == "__main__":
    main()
