FROM arraydiff-numpy-222-1264:latest

RUN rm -f /etc/apt/sources.list.d/debian.sources && \
    printf '%s\n' \
      'deb https://mirrors.tuna.tsinghua.edu.cn/debian/ bookworm main contrib non-free non-free-firmware' \
      'deb https://mirrors.tuna.tsinghua.edu.cn/debian/ bookworm-updates main contrib non-free non-free-firmware' \
      'deb https://mirrors.tuna.tsinghua.edu.cn/debian-security/ bookworm-security main contrib non-free non-free-firmware' \
      > /etc/apt/sources.list && \
    apt-get update && \
    apt-get install -y --no-install-recommends octave && \
    rm -rf /var/lib/apt/lists/* && \
    command -v octave-cli && octave-cli --version | head -n 1
