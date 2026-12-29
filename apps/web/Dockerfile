FROM node:22-bookworm-slim AS build
WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1
COPY apps/web/package*.json ./
RUN npm ci --no-audit --no-fund
COPY apps/web/next.config.mjs apps/web/postcss.config.mjs apps/web/tsconfig.json ./
COPY apps/web/app ./app
ENV API_ORIGIN=http://backend:8000 DOCKER_STANDALONE=1 NEXT_PUBLIC_PROXY_WS=1
RUN npm run build

FROM node:22-bookworm-slim AS runtime
WORKDIR /app
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 HOSTNAME=0.0.0.0 PORT=3000
COPY --from=build --chown=node:node /app/.next/standalone ./
COPY --from=build --chown=node:node /app/.next/static ./.next/static
USER node
EXPOSE 3000
CMD ["node", "server.js"]
