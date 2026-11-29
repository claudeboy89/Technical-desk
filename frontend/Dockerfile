FROM node:20-slim AS build
WORKDIR /app
# Vite inlines this into the built JS at build time, not at container
# start — it must be passed as a build arg (docker build --build-arg or
# docker-compose's build.args), not a runtime `environment:` entry.
ARG VITE_API_URL=http://localhost:8000
ENV VITE_API_URL=$VITE_API_URL
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM node:20-slim
WORKDIR /app
RUN npm install -g serve
COPY --from=build /app/dist ./dist
EXPOSE 4173
CMD ["serve", "-s", "dist", "-l", "4173"]
