FROM ubuntu:24.04@sha256:541f4bc68ba6724c7bbf055e3f8e9fd1be134f690a5521a22e7904249ed82f09
RUN apt-get update && apt-get install -y --no-install-recommends \
        7zip android-sdk-libsparse-utils e2fsprogs gcc libc6-dev lz4 openssl pigz python3 squashfs-tools \
    && rm -rf /var/lib/apt/lists/*
