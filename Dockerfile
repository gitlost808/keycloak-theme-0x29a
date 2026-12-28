FROM quay.io/keycloak/keycloak:26.8.4-2@sha256:d6fa62cdbf02f731d58ecc23d26dc90d3696a7bd839d6452189ad19b454bb165
LABEL org.opencontainers.image.source="https://github.com/gitlost808/keycloak-theme-0x29a"
COPY --chown=1000:0 theme/0x29a/ /opt/keycloak/themes/0x29a/
