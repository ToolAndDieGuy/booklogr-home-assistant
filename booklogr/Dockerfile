# BookLogr v1.12.0 is fetched at a fixed commit, changed by patches/, and built here.
FROM alpine/git:v2.49.1 AS source
ADD --checksum=sha256:fd4b973345d9421a9dbdb3944f51c1dee4c93635071d9d77a591f4f79853f046 \
    https://github.com/Mozzo1000/booklogr/archive/5db146ff0bcfd83e2302b3d46c8be1b0c472695e.tar.gz /booklogr.tar.gz
COPY patches /patches
RUN mkdir /src \
    && tar -xzf /booklogr.tar.gz -C /src --strip-components=1 \
    && cd /src \
    && git apply --verbose /patches/*.patch

FROM node:22-alpine AS web
COPY --from=source /src/web /src/web
WORKDIR /src/web
ENV VITE_SINGLE_USER_MODE=true VITE_CHECK_UPDATES=false VITE_DEMO_MODE=false VITE_DEBUG=false
RUN npm ci --force --no-audit --no-fund && npm run build
COPY rootfs/opt/addon/defaults.js dist/defaults.js
RUN find dist -type f \( -name '*.js' -o -name '*.css' -o -name '*.svg' \) -exec gzip -9 -k {} +

FROM python:3.12-slim-bookworm
WORKDIR /app
COPY --from=source /src/README.md /src/pyproject.toml /src/LICENSE ./
COPY NOTICE ./
COPY --from=source /src/migrations ./migrations
COPY --from=source /src/api ./api
RUN pip install --no-cache-dir .
COPY --from=web /src/web/dist /web
COPY rootfs /
RUN chmod +x /run.sh
CMD ["/run.sh"]
LABEL org.opencontainers.image.title="BookLogr for Home Assistant" \
      org.opencontainers.image.description="Unofficial, modified version of BookLogr by Andreas Backström" \
      org.opencontainers.image.licenses="Apache-2.0" \
      org.opencontainers.image.source="https://github.com/ToolAndDieGuy/booklogr-home-assistant"
