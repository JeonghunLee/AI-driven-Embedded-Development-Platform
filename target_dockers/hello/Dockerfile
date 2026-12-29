# image: jeonghunlee/hello-build:1.0
# Builds target_projects/hello for a Cortex-M3.
FROM ubuntu:24.04
RUN apt-get update && apt-get install -y --no-install-recommends make binutils-arm-none-eabi && rm -rf /var/lib/apt/lists/*
