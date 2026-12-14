# Two images from one build: `--target migrate` runs dbmate migrations (the init container),
# `--target service` runs Foreman on distroless Bun.

FROM ghcr.io/amacneil/dbmate:2.39.0 AS migrate
COPY db/migrations /db/migrations
ENV DBMATE_MIGRATIONS_DIR=/db/migrations DBMATE_NO_DUMP_SCHEMA=true DBMATE_WAIT=true
USER 65532
CMD ["migrate"]

FROM oven/bun:1.4.5-slim AS deps
WORKDIR /app
COPY package.json bun.lock ./
RUN bun install --frozen-lockfile --production

FROM oven/bun:1.4.5-distroless AS service
WORKDIR /app
COPY --from=deps /app/node_modules node_modules
COPY package.json ./
COPY src src
USER nonroot
EXPOSE 3000
CMD ["src/main.ts"]
