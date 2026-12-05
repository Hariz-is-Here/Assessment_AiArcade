FROM node:22-alpine AS build
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npx nuxt build

FROM node:22-alpine
ENV NODE_ENV=production PORT=3100 HOST=0.0.0.0
WORKDIR /web
COPY --from=build /web/.output ./.output
COPY docker/entrypoint.sh /entrypoint.sh
RUN chmod 0555 /entrypoint.sh
USER node
EXPOSE 3100
ENTRYPOINT ["/entrypoint.sh"]
CMD ["node", ".output/server/index.mjs"]
