FROM node:20-alpine

WORKDIR /app

# Copy package descriptors first to cache layers
COPY package*.json ./
RUN npm install

# Copy frontend source code
COPY . .

# Expose Vite dev port
EXPOSE 5173

# Run Vite dev server, binding to host interface
CMD ["npm", "run", "dev", "--", "--host"]
