FROM node:22-slim
ENV NEXT_TELEMETRY_DISABLED=1
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
# The website and the API share one address online, so the API is just a path.
ENV NEXT_PUBLIC_API_URL=/api/v1 NEXT_PUBLIC_DATA_SOURCE=api
RUN npm run build
USER node
CMD ["npm", "start"]
