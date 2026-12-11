FROM node:22-bookworm-slim

ENV DEBIAN_FRONTEND=noninteractive \
    LANG=C.UTF-8

# 32-bit runtime (the game is a 32-bit Multimedia Fusion 2 build) plus WineHQ's
# recent Wine: older wined3d builds render the game to an offscreen surface that
# never reaches the X server, so the streamed screen stays black.
RUN dpkg --add-architecture i386 \
 && apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates wget gnupg rsync procps \
 && mkdir -pm755 /etc/apt/keyrings \
 && wget -qO /etc/apt/keyrings/winehq-archive.key https://dl.winehq.org/wine-builds/winehq.key \
 && wget -qNP /etc/apt/sources.list.d/ https://dl.winehq.org/wine-builds/debian/dists/bookworm/winehq-bookworm.sources \
 && apt-get update \
 && apt-get install -y --install-recommends winehq-stable \
 && apt-get install -y --no-install-recommends \
      xserver-xorg-core xserver-xorg-video-dummy xauth \
      x11vnc novnc websockify \
      xdotool x11-utils imagemagick \
      python3 python3-tk \
      libgl1-mesa-dri libglx-mesa0 libgl1:i386 libglx-mesa0:i386 libgl1-mesa-dri:i386 \
      libegl1 libegl1:i386 \
      libxcomposite1:i386 libxdamage1:i386 libxfixes3:i386 libxext6:i386 \
      libxrender1:i386 libxi6:i386 libxrandr2:i386 libxcursor1:i386 \
      fonts-liberation \
 && rm -rf /var/lib/apt/lists/*

ENV DISPLAY=:99 \
    WINEARCH=win32 \
    WINEPREFIX=/wine \
    WINEDLLOVERRIDES=mscoree,mshtml= \
    GAME_DIR=/game

COPY launcher/xorg.conf /etc/X11/xorg-dummy.conf
COPY launcher/entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod +x /usr/local/bin/entrypoint.sh

WORKDIR /app
EXPOSE 3000

# Run the entrypoint straight from the mounted source so its edits apply on restart.
CMD ["sh", "/app/launcher/entrypoint.sh"]
