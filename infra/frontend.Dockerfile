FROM node:24.13.0-bookworm-slim
ENV NEXT_TELEMETRY_DISABLED=1
WORKDIR /app/frontend
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
ENV BACKEND_URL=http://backend:8000
RUN npm run build
ENV NODE_ENV=production
EXPOSE 3000
CMD ["npm", "run", "start", "--", "--hostname", "0.0.0.0"]
