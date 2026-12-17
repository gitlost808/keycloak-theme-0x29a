FROM quay.io/keycloak/keycloak:26.8.3@sha256:d4b6ba7b426d96b94d4b47d631d6eaa435c86a4857785491522aec92c51bc222
LABEL org.opencontainers.image.source="https://github.com/gitlost808/keycloak-theme-0x29a"
COPY --chown=1000:0 theme/0x29a/ /opt/keycloak/themes/0x29a/
