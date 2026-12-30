# The web app, built for production. Build context: the repository root (npm
# workspaces: apps/web and packages/ui, one lock file at the root).
FROM node:22-alpine AS build
WORKDIR /workspace
ENV NEXT_TELEMETRY_DISABLED=1
COPY package.json package-lock.json ./
COPY packages/ui/package.json packages/ui/
COPY apps/web/package.json apps/web/
RUN npm ci
COPY packages/ui packages/ui
COPY apps/web apps/web
# Public values are fixed at build time (see apps/web/next.config.js).
ARG NEXT_PUBLIC_API_URL=http://localhost:8000
ARG PROJECT_NAME=Runbase
ARG ACCENT_COLOR=turquoise
ENV NEXT_PUBLIC_API_URL=${NEXT_PUBLIC_API_URL} PROJECT_NAME=${PROJECT_NAME} \
    ACCENT_COLOR=${ACCENT_COLOR}
RUN npm run build

FROM node:22-alpine
WORKDIR /workspace
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1
COPY --from=build /workspace /workspace
USER node
EXPOSE 3000
CMD ["npm", "run", "start"]
