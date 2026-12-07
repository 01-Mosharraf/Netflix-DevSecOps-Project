# Stage 1: Build the React/TypeScript/Vite application
FROM node:20.18.1-alpine3.20 AS builder

WORKDIR /app

# Install dependencies cleanly using frozen lockfile for reproducible builds
COPY application/package.json application/yarn.lock ./
RUN yarn install --frozen-lockfile --network-timeout 100000

# Copy application source
COPY application/ ./

# Inject build-time Vite configuration (never bake real secrets into git)
ARG TMDB_V3_API_KEY
ARG API_ENDPOINT_URL=https://api.themoviedb.org/3
ENV VITE_APP_TMDB_V3_API_KEY=${TMDB_V3_API_KEY}
ENV VITE_APP_API_ENDPOINT_URL=${API_ENDPOINT_URL}

RUN yarn build

# Stage 2: Minimal non-root Nginx runtime
FROM nginxinc/nginx-unprivileged:1.27-alpine AS runtime

LABEL org.opencontainers.image.title="netflix-clone-devsecops" \
      org.opencontainers.image.description="Netflix Clone React/Vite application served by hardened unprivileged Nginx" \
      org.opencontainers.image.source="https://github.com/01-Mosharraf/Netflix-DevSecOps-Project"

# Remove default nginx config and apply hardened SPA config
RUN rm -f /etc/nginx/conf.d/default.conf
COPY application/nginx.conf /etc/nginx/conf.d/default.conf

# Copy compiled static assets owned by nginx user (UID 101)
COPY --from=builder --chown=101:101 /app/dist /usr/share/nginx/html

USER 101
EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD wget -qO- http://127.0.0.1:8080/healthz || exit 1

CMD ["nginx", "-g", "daemon off;"]
