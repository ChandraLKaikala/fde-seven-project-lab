FROM node:22-alpine AS build
WORKDIR /repo/platform/frontend
COPY platform/frontend/package.json platform/frontend/package-lock.json ./
RUN npm ci --ignore-scripts
COPY platform/frontend .
COPY 04-enterprise-rag/policies.json /repo/04-enterprise-rag/policies.json
COPY 06-ai-evaluations/changelog.mjs 06-ai-evaluations/github-changelog.mjs /repo/06-ai-evaluations/
COPY tests/fixtures/generated-preview.webm.b64 /repo/tests/fixtures/generated-preview.webm.b64
RUN npm run build
FROM nginx:alpine
COPY platform/runtime/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /repo/platform/frontend/dist /usr/share/nginx/html
EXPOSE 8080
