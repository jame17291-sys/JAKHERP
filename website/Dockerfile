# Build frontend locally with npm run build. Only the SMTP library and built
# static files enter this image; React/Vite/build tooling stay outside it.
FROM node:24.22.0-bookworm-slim AS dependencies
WORKDIR /app
COPY deploy/runtime/package*.json ./
RUN npm ci --omit=dev --ignore-scripts --no-audit --no-fund && npm cache clean --force

FROM node:24.22.0-bookworm-slim
ENV NODE_ENV=production HOST=0.0.0.0 PORT=4173
WORKDIR /app
COPY --from=dependencies --chown=node:node /app/package*.json ./
COPY --from=dependencies --chown=node:node /app/node_modules ./node_modules
COPY --chown=node:node server/index.mjs server/enquiries.mjs server/chat.mjs ./server/
COPY --chown=node:node dist/chat ./dist/chat
COPY --chown=node:node dist/client ./dist/client
USER node
EXPOSE 4173
CMD ["node", "server/index.mjs"]
