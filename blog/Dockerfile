# syntax=docker/dockerfile:1

# Stage 1: generate the static site (no npm install needed — zero dependencies)
FROM node:22-alpine AS build
WORKDIR /app
COPY . .
RUN node build.mjs

# Stage 2: serve the generated files with nginx
FROM nginx:alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
# nginx:alpine's default CMD already runs nginx in the foreground
