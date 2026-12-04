# Build context: repo root is NOT needed; the Jenkins workspace is mounted at runtime.
#   docker build -t pyice-code-review PyICe/plugins/code_review_ci
FROM node:22-slim

RUN apt-get update \
 && apt-get install -y --no-install-recommends git bash ca-certificates \
 && rm -rf /var/lib/apt/lists/* \
 && npm install -g @anthropic-ai/claude-code

# Run as non-root; Jenkins passes -u to match workspace ownership if needed.
USER node
WORKDIR /workspace
