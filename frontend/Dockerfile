# Stage 1: Build the Vite React application
FROM node:20-alpine AS builder

WORKDIR /app

# Install dependencies
COPY package*.json ./
RUN npm ci

# Copy source code and build config
COPY . .

# Build arguments for Vite environment variables
ARG VITE_API_URL=http://localhost:8000/api/v1
ARG VITE_FALLBACK_API_URL=
ARG VITE_USE_MOCK=false
ENV VITE_API_URL=$VITE_API_URL
ENV VITE_FALLBACK_API_URL=$VITE_FALLBACK_API_URL
ENV VITE_USE_MOCK=$VITE_USE_MOCK

RUN npm run build

# Stage 2: Serve the production static assets with Nginx
FROM nginx:alpine

# Remove default nginx configurations
RUN rm -rf /etc/nginx/conf.d/*

# Copy custom nginx configuration
COPY nginx.conf /etc/nginx/conf.d/default.conf

# Copy build artifacts from builder stage
COPY --from=builder /app/dist /usr/share/nginx/html

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
