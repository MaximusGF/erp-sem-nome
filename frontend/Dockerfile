FROM node:22-alpine AS build
WORKDIR /app

# CAs extras (proxy/antivírus com inspeção HTTPS) vindos da pasta ./certs
COPY --from=certs . /tmp/certs/
RUN cat /etc/ssl/certs/ca-certificates.crt /tmp/certs/*.crt > /tmp/ca-bundle.pem 2>/dev/null || cp /etc/ssl/certs/ca-certificates.crt /tmp/ca-bundle.pem
ENV NODE_EXTRA_CA_CERTS=/tmp/ca-bundle.pem

COPY package*.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run build

FROM nginx:1.27-alpine
# origens externas liberadas na Content-Security-Policy (widget do Pluggy Connect); sobrescreva no compose
ENV CSP_ORIGENS_EXTERNAS="https://*.pluggy.ai"
# porta do nginx e endereço da API (no Railway: PORT injetado e BACKEND_HOST=backend.railway.internal)
ENV PORT=80 BACKEND_HOST=backend RESOLVER=127.0.0.11
# modelo: o envsubst da imagem gera /etc/nginx/conf.d/default.conf na subida
COPY nginx.conf /etc/nginx/templates/default.conf.template
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
