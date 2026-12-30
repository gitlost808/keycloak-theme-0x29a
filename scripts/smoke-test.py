#!/usr/bin/env python3
"""Start the image and check that Keycloak renders pages with the 0x29a theme.

Keycloak falls back to its default theme when one cannot be loaded, so a
successful response is not enough: the pages must reference this theme's files,
and every stylesheet, script and font they reference must be served.
"""
import argparse
from html.parser import HTMLParser
import http.cookiejar
import json
import re
import secrets
import subprocess
import time
import urllib.error
from urllib.parse import urlencode, urljoin, urlsplit
import urllib.request

REALM = "smoke"
STARTUP_SECONDS = 120
CSS_URL = re.compile(r'url\("([^")]+)"\)')


class Assets(HTMLParser):
    """The stylesheets and scripts a page loads."""

    def __init__(self, html):
        super().__init__()
        self.urls = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "link" and "stylesheet" in (attrs.get("rel") or "").split():
            self.urls.append(attrs["href"])
        elif tag == "script" and attrs.get("src"):
            self.urls.append(attrs["src"])


def require(condition, message):
    if not condition:
        raise SystemExit(f"Smoke test failed: {message}")


def request(opener, url, data=None, headers=None):
    try:
        with opener.open(urllib.request.Request(url, data, headers or {}), timeout=30) as response:
            return response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as error:
        raise SystemExit(f"Smoke test failed: {url} returned HTTP {error.code}")


def wait_until_ready(container, url):
    deadline = time.monotonic() + STARTUP_SECONDS
    while time.monotonic() < deadline:
        running = subprocess.check_output(
            ["docker", "inspect", "--format", "{{.State.Running}}", container], text=True).strip()
        require(running == "true", "Keycloak exited during startup")
        try:
            with urllib.request.urlopen(url, timeout=5):
                return
        except OSError:
            time.sleep(1)
    require(False, f"Keycloak was not ready after {STARTUP_SECONDS} seconds")


def create_realm(base, password):
    opener = urllib.request.build_opener()
    token = json.loads(request(
        opener, f"{base}/realms/master/protocol/openid-connect/token",
        urlencode({"grant_type": "password", "client_id": "admin-cli",
                   "username": "admin", "password": password}).encode()))["access_token"]
    request(opener, f"{base}/admin/realms",
            json.dumps({"realm": REALM, "enabled": True, "sslRequired": "none",
                        "resetPasswordAllowed": True,
                        "loginTheme": "0x29a", "accountTheme": "0x29a"}).encode(),
            {"Authorization": f"Bearer {token}", "Content-Type": "application/json"})


def check_page(name, base, url, theme_type, markers):
    opener = urllib.request.build_opener(
        urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    html = request(opener, url)
    for marker in markers:
        require(marker in html, f"the {name} page does not contain {marker!r}")
    assets = [urljoin(url, asset) for asset in Assets(html).urls]
    own = f"/{theme_type}/0x29a/"
    for path in ("css/0x29a.css", "js/0x29a.js"):
        require(any(own in asset and path in asset for asset in assets),
                f"the {name} page does not load this theme's {path}")
    fonts = 0
    for asset in assets:
        require(urlsplit(asset).netloc == urlsplit(base).netloc, f"unexpected external asset {asset}")
        body = request(opener, asset)
        if own in asset and "css/0x29a.css" in asset:
            for font in CSS_URL.findall(body):
                request(opener, urljoin(asset, font))
                fonts += 1
    require(fonts, f"the {name} stylesheet loads no font")
    print(f"{name}: themed, {len(assets)} assets and {fonts} font(s) served")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image")
    image = parser.parse_args().image
    password = secrets.token_urlsafe(24)
    container = subprocess.check_output(
        ["docker", "run", "--detach", "--publish", "127.0.0.1::8080",
         "--env", "KC_BOOTSTRAP_ADMIN_USERNAME=admin",
         "--env", f"KC_BOOTSTRAP_ADMIN_PASSWORD={password}", image, "start-dev"], text=True).strip()
    passed = False
    try:
        address = subprocess.check_output(["docker", "port", container, "8080/tcp"], text=True).split()[0]
        base = f"http://{address}"
        wait_until_ready(container, f"{base}/realms/master")
        create_realm(base, password)
        realm = f"{base}/realms/{REALM}"
        # account-console is a built-in public client that requires PKCE.
        login = f"{realm}/protocol/openid-connect/auth?" + urlencode({
            "client_id": "account-console", "redirect_uri": f"{realm}/account/",
            "response_type": "code", "scope": "openid",
            "code_challenge": "A" * 43, "code_challenge_method": "S256"})
        reset = f"{realm}/login-actions/reset-credentials?client_id=account-console"
        check_page("login", base, login, "login", ['id="kc-form-login"', "kc-0x29a-home"])
        check_page("password reset", base, reset, "login",
                   ['id="kc-reset-password-form"', "kc-0x29a-home"])
        check_page("account", base, f"{realm}/account/", "account", [])
        passed = True
    finally:
        if not passed:
            subprocess.run(["docker", "logs", "--tail", "60", container])
        subprocess.run(["docker", "rm", "--force", "--volumes", container],
                       check=True, stdout=subprocess.DEVNULL)


if __name__ == "__main__":
    main()
