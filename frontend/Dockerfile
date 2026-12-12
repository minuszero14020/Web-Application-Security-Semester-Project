FROM nginx:1.27-alpine

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY index.html /usr/share/nginx/html/index.html
COPY dashboard.html /usr/share/nginx/html/dashboard.html
COPY app.js index.js dashboard.js /usr/share/nginx/html/
COPY vendor /usr/share/nginx/html/vendor

EXPOSE 80

