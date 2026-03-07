FROM node:18-bullseye-slim

USER root

# Install Python, pip, ffmpeg, and build essentials
RUN apt-get update && \
    apt-get install -y python3 python3-pip python3-venv ffmpeg build-essential && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/*

# Install n8n version 1.17.1 globally
RUN npm install -g n8n@1.17.1

RUN pip3 install --no-cache-dir ollama openai-whisper

USER node
EXPOSE 5678
CMD ["n8n"]
