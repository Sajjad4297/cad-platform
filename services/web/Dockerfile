FROM nginx:alpine
COPY nginx.conf /etc/nginx/nginx.conf
COPY dist/ /site/
USER 101
ENTRYPOINT ["nginx","-g","daemon off;"]
