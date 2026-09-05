FROM mcr.microsoft.com/playwright:v1.63.0-noble
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --ignore-scripts
COPY tools/verify-browser.cjs tools/verify-browser.cjs
CMD ["npm", "run", "test:browser"]
