FROM n8nio/n8n:1.17.1

USER root
RUN apk add --no-cache python3 py3-pip && \
    pip3 install --no-cache-dir ollama || pip3 install --no-cache-dir ollama --break-system-packages

USER node
