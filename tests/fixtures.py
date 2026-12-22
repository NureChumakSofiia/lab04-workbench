REQUEST = "Створи Dockerfile і .dockerignore для React-застосунку на Vite: npm ci, dist, Nginx, порт 8080."

WRITER = "Ти DevOps-інженер"
SECURITY = "Ти фахівець із безпеки контейнерів"
OPTIMIZER = "Ти фахівець з оптимізації Docker-образів"
LEAD = "Ти керівник DevOps-команди"

GOOD = {
    "dockerfile": """FROM node:22.14.0-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM nginxinc/nginx-unprivileged:1.28.0-alpine
COPY --from=build /app/dist /usr/share/nginx/html
USER 101
EXPOSE 8080
CMD ["nginx", "-g", "daemon off;"]""",
    "dockerignore": "node_modules\ndist\n.git\n.env*\n*.log\n",
    "assumptions": [
        "Застосунок є статичним фронтендом Vite з package-lock.json.",
        "Враховано правила [[Контейнеризація React#Вимоги до Dockerfile]].",
    ],
}

SEC = {"score": 5, "issues": [], "recommendations": []}
SIZE = {"score": 5, "issues": [], "recommendations": []}
APPROVE = {"decision": "APPROVE", "comments": []}
