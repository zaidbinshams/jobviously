# Jobviously frontend: build the React app, then serve it with nginx (which also forwards /api to the backend).
# Build from the REPOSITORY ROOT, because a test file reads docs/openapi.json:
#   docker build -f frontend/Dockerfile -t jobviously-frontend .

# ---- Stage 1: build ----
FROM node:24-alpine AS build
WORKDIR /app/frontend

# Install first, on its own, so Docker reuses this step until package-lock.json changes.
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci

# `npm run build` type-checks the tests too, and one of them reads docs/openapi.json.
COPY docs/openapi.json /app/docs/openapi.json
COPY frontend/ ./

# Empty = the app calls /api on its own address, where nginx forwards it to the backend.
# For a frontend hosted apart from the backend (Cloudflare Pages), set it to the backend's public address.
ARG VITE_API_BASE_URL=
ENV VITE_API_BASE_URL=$VITE_API_BASE_URL
RUN npm run build

# ---- Stage 2: serve ----
# This nginx image runs as a normal user (not root) and listens on port 8080.
FROM nginxinc/nginx-unprivileged:1.28-alpine
COPY frontend/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/frontend/dist /usr/share/nginx/html
EXPOSE 8080