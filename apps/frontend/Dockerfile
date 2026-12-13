# Debian slim (glibc): Next.js Turbopack needs native SWC bindings on linux/arm64.
FROM node:20-slim
WORKDIR /app
# Release metadata is baked into the client bundle at build time.
ARG APP_VERSION=""
ARG GIT_SHA=""
ARG BUILD_DATE=""
ARG NEXT_PUBLIC_API_URL=/api/v1
ENV NEXT_PUBLIC_APP_VERSION=${APP_VERSION} \
    NEXT_PUBLIC_GIT_SHA=${GIT_SHA} \
    NEXT_PUBLIC_API_URL=${NEXT_PUBLIC_API_URL} \
    NEXT_TELEMETRY_DISABLED=1
LABEL org.opencontainers.image.title="Absensi Siswa SMPI Frontend" \
      org.opencontainers.image.description="Next.js Pages Router frontend untuk absensi dan e-Rapor" \
      org.opencontainers.image.source="https://github.com/ganggas95/absensi-sekolah" \
      org.opencontainers.image.version="${APP_VERSION}" \
      org.opencontainers.image.revision="${GIT_SHA}" \
      org.opencontainers.image.created="${BUILD_DATE}"
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run face:assets && npm run build
EXPOSE 3000
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD node -e "fetch('http://127.0.0.1:3000/login').then((response) => process.exit(response.ok ? 0 : 1)).catch(() => process.exit(1))"
CMD ["npm", "start"]
