# Image for the Claude functional-review job. Based on the same Python image as the Morpheus lint jobs.
#   docker build -t pyice-code-review PyICe/plugins/code_review_ci
FROM python:3.10.16-bookworm

# Claude Code CLI (needs Node 18+; Debian bookworm's nodejs is 18) plus git.
RUN apt-get update \
 && apt-get install -y --no-install-recommends nodejs npm git bash ca-certificates wget \
 && rm -rf /var/lib/apt/lists/*

# NOTE: if the build network intercepts TLS, npm may need the ADI CA bundle at build time too.
RUN npm install -g @anthropic-ai/claude-code && claude --version

# p4 client, only used by the Jenkinsfile to map depot paths and look up author emails.
RUN wget -q https://cdist2.perforce.com/perforce/r24.2/bin.linux26x86_64/p4 -O /usr/local/bin/p4 && \
    chmod +x /usr/local/bin/p4

# At run time Jenkins mounts the workspace and the ADI certs (see Jenkinsfile_Perforce args).
ENV NODE_EXTRA_CA_CERTS=/tmp/adi_certs/extracted/pem/tls-ca-bundle.pem
