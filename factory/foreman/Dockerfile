FROM oven/bun:1.4.5-slim AS deps
WORKDIR /app
COPY package.json bun.lock ./
RUN bun install --frozen-lockfile --production

FROM oven/bun:1.4.5-distroless
WORKDIR /app
COPY --from=deps /app/node_modules node_modules
COPY package.json ./
COPY db db
COPY src src
USER nonroot
RUN ["/usr/local/bin/bun", "node_modules/.bin/dbmate", "--version"]
EXPOSE 3000
CMD ["src/main.ts"]
