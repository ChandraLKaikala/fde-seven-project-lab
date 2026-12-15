FROM node:22-alpine
WORKDIR /app
COPY 06-ai-evaluations/*.mjs ./
RUN mkdir /data
ENV PORT=8006 EVAL_DATA_DIR=/data
EXPOSE 8006
CMD ["node","server.mjs"]
