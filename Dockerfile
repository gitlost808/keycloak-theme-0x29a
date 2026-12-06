FROM quay.io/keycloak/keycloak:26.8.2@sha256:7e66a96e4739239070aeaf72e4c5decf0f7f682cfc725b9f7ea2b336eaba38b3
LABEL org.opencontainers.image.source="https://github.com/gitlost808/keycloak-theme-0x29a"
COPY --chown=1000:0 theme/0x29a/ /opt/keycloak/themes/0x29a/
