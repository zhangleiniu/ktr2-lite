FROM ubuntu:24.04@sha256:541f4bc68ba6724c7bbf055e3f8e9fd1be134f690a5521a22e7904249ed82f09
# Mesa needs a newer Meson, Rust and bindgen than Ubuntu's defaults.
RUN apt-get update && apt-get install -y --no-install-recommends \
        binutils bison ca-certificates cargo-1.97 clang-18 flex g++ git glslang-tools libclang-18-dev libclang-cpp18-dev \
        libclc-18-dev libdrm-dev libexpat1-dev libllvmspirvlib-18-dev libudev-dev libwayland-dev libx11-xcb-dev \
        libxcb-dri3-dev libxcb-present-dev libxcb-randr0-dev libxcb-shm0-dev libxcb-sync-dev libxcb-xfixes0-dev \
        libxcb1-dev libxrandr-dev libxshmfence-dev llvm-18-dev llvm-spirv-18 ninja-build pkg-config python3-mako \
        python3-packaging python3-pip python3-pycparser python3-yaml rustc-1.97 spirv-tools wayland-protocols zlib1g-dev \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --break-system-packages --no-cache-dir meson==1.13.1 \
    && PATH=/usr/lib/rust-1.97/bin:$PATH cargo install --locked --root /usr/local bindgen-cli --version 0.71.1
