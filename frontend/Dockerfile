FROM node:22-slim AS build
ENV NEXT_TELEMETRY_DISABLED=1
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
# The website and the API share one address online, so the API is just a path.
ENV NEXT_PUBLIC_API_URL=/api/v1 NEXT_PUBLIC_DATA_SOURCE=api
RUN npm run build && npm prune --omit=dev --no-audit --no-fund

# Only what the running website needs. npm stays out, because it brings packages with known vulnerabilities.
FROM node:22-slim
ENV NEXT_TELEMETRY_DISABLED=1 NODE_ENV=production
WORKDIR /app
RUN rm -rf /usr/local/lib/node_modules /usr/local/bin/npm /usr/local/bin/npx /usr/local/bin/corepack /opt/yarn*
COPY --from=build /app/package.json /app/next.config.ts ./
COPY --from=build /app/node_modules ./node_modules
COPY --from=build /app/public ./public
COPY --from=build --chown=node:node /app/.next ./.next
USER node
CMD ["node", "node_modules/next/dist/bin/next", "start"]
