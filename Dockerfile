# Frontend image: builds the Vite app and serves the static bundle with nginx.
#   docker build -t sentineltravel-frontend .
# Set the backend URL at build time with --build-arg VITE_API_URL=...
FROM node:22-alpine AS build

WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

COPY . .
ARG VITE_API_URL=http://localhost:8000
ENV VITE_API_URL=$VITE_API_URL
RUN npm run build

FROM nginx:alpine
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
