FROM node:24-alpine AS build
WORKDIR /app
COPY DJANGO_PUERTO_REAL/FRONTEND/package*.json ./
RUN npm ci
COPY DJANGO_PUERTO_REAL/FRONTEND/ ./
RUN npm run build

FROM nginx:alpine
COPY docker/staging.nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist/ /usr/share/nginx/html/
