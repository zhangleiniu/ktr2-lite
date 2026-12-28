FROM ubuntu:24.04@sha256:541f4bc68ba6724c7bbf055e3f8e9fd1be134f690a5521a22e7904249ed82f09
# ES-DE's own AppImage was built on Ubuntu 24.04 too, and its libraries are used on the handheld.
RUN apt-get update && apt-get install -y --no-install-recommends \
        cmake g++ gettext make patch pkg-config libasound2-dev libavcodec-dev libavfilter-dev libavformat-dev \
        libavutil-dev libbluetooth-dev libcurl4-openssl-dev libfreeimage-dev libfreetype-dev libgit2-dev \
        libgl-dev libopengl-dev libharfbuzz-dev libicu-dev libpoppler-cpp-dev libpugixml-dev libsdl2-dev \
    && rm -rf /var/lib/apt/lists/*
