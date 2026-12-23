FROM node:22-alpine@sha256:83d923b3c7447fd998cbada9d918d67f64efc7375a104f4ce681f0e8cd496400 AS build
WORKDIR /web
COPY package.json package-lock.json ./
RUN npm ci --ignore-scripts --no-audit --no-fund
COPY index.html tsconfig.json vite.config.ts openapi.json ./
COPY public/ ./public/
COPY src/ ./src/
RUN npm run build

FROM nginx:stable-alpine@sha256:83cc137be6094da4a311e2882a048eb15d463ff06250f4c05dd611d27468bdce
RUN apk upgrade --no-cache
COPY nginx.conf /etc/nginx/nginx.conf
COPY --from=build /web/dist/ /srv/trustrag/
USER nginx
EXPOSE 8081
HEALTHCHECK --interval=20s --timeout=4s --retries=3 CMD wget -q -O /dev/null http://127.0.0.1:8081/index.html || exit 1
ENTRYPOINT ["nginx", "-g", "daemon off;"]
