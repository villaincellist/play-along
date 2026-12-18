# Free score scanner (Audiveris) for the play-along web app. Listens on 7860 (Hugging Face Spaces default).
FROM ubuntu:24.04
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl python3 python3-pil fontconfig fonts-dejavu-core \
      libfreetype6 libxrender1 libxtst6 libxi6 libasound2t64 tesseract-ocr tesseract-ocr-eng && rm -rf /var/lib/apt/lists/*
ARG AUDIVERIS_TAG=5.9.0
RUN url=https://github.com/Audiveris/audiveris/releases/download/${AUDIVERIS_TAG}/Audiveris-${AUDIVERIS_TAG}-ubuntu24.04-x86_64.deb \
 && echo "deb: $url" && curl -fsSL -o /tmp/a.deb "$url" && apt-get update && (apt-get install -y /tmp/a.deb || true) && test -x /opt/audiveris/bin/Audiveris && rm -rf /tmp/a.deb /var/lib/apt/lists/* \
 && ls /opt/audiveris/bin
ENV TESSDATA_PREFIX=/usr/share/tesseract-ocr/5/tessdata
ADD https://raw.githubusercontent.com/villaincellist/play-along/main/omr/server.py /app/server.py
RUN chmod 755 /app/server.py
RUN (userdel -r ubuntu || true) && useradd -m -u 1000 user
USER user
ENV HOME=/home/user JAVA_TOOL_OPTIONS="-Djava.awt.headless=true -Xmx3g"
EXPOSE 7860
CMD ["python3", "/app/server.py"]
