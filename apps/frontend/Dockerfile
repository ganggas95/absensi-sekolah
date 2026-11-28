# Debian slim (glibc): Next.js Turbopack needs native SWC bindings on linux/arm64.
FROM node:20-slim
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
ARG NEXT_PUBLIC_API_URL=/api/v1
ENV NEXT_PUBLIC_API_URL=${NEXT_PUBLIC_API_URL}
RUN npm run face:assets && npm run build
CMD ["npm", "start"]
