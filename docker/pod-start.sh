#!/bin/sh
# Entry point of the monthly-run pod (#105): ssh for the run's steps, then Ollama.
set -eu

# RunPod passes the account's public key as PUBLIC_KEY
mkdir -p /root/.ssh
chmod 700 /root/.ssh
if [ -n "${PUBLIC_KEY:-}" ]; then
    echo "$PUBLIC_KEY" >> /root/.ssh/authorized_keys
    chmod 600 /root/.ssh/authorized_keys
fi

# ssh sessions don't inherit the image's ENV: the parse and `ollama pull` need these
env | grep -E '^(PATH|TORCHDYNAMO_DISABLE|NVIDIA_|OLLAMA_|PYTHON)' > /etc/environment

ssh-keygen -A
/usr/sbin/sshd -o PasswordAuthentication=no -o PermitRootLogin=prohibit-password

mkdir -p "$OLLAMA_MODELS"
exec ollama serve
