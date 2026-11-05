# JAKH CRM: Node's built-in HTTP server and SQLite, no npm packages.
# Build context: this folder (crm/). The database lives on the volume mounted at /data.
FROM node:24.22.0-bookworm-slim
ENV NODE_ENV=production HOST=0.0.0.0 PORT=8090 CRM_DB=/data/crm.sqlite
WORKDIR /app
COPY --chown=root:root package.json ./
COPY --chown=root:root server ./server
COPY --chown=root:root public ./public
COPY --chown=root:root bin ./bin
# An empty named volume takes this folder's owner on first use.
# A root-owned release may be extracted with umask 077. COPY preserves those
# modes; normalize code read/traverse access before switching to Node's UID.
RUN chmod -R a+rX /app \
    && mkdir -p /data && chown node:node /data && chmod 700 /data
USER node
EXPOSE 8090
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD ["node", "-e", "fetch('http://127.0.0.1:8090/healthz').then(r => process.exit(r.ok ? 0 : 1), () => process.exit(1))"]
CMD ["node", "server/index.mjs"]
