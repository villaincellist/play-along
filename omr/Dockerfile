# Free score scanner (Audiveris) for the play-along web app. Listens on 7860 (Hugging Face Spaces default).
FROM ubuntu:24.04
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl python3 fontconfig fonts-dejavu-core \
      libfreetype6 libxrender1 libxtst6 libxi6 libasound2t64 tesseract-ocr tesseract-ocr-eng && rm -rf /var/lib/apt/lists/*
ARG AUDIVERIS_TAG=5.9.0
RUN url=$(curl -fsSL https://api.github.com/repos/Audiveris/audiveris/releases/tags/${AUDIVERIS_TAG} \
      | grep -o '"browser_download_url": *"[^"]*ubuntu24[^"]*x86_64[^"]*\.deb"' | head -1 | sed 's/.*"\(http[^"]*\)"/\1/') \
 && echo "deb: $url" && curl -fsSL -o /tmp/a.deb "$url" && apt-get update && (apt-get install -y /tmp/a.deb || true) && test -x /opt/audiveris/bin/Audiveris && rm -rf /tmp/a.deb /var/lib/apt/lists/* \
 && ls /opt/audiveris/bin
ENV TESSDATA_PREFIX=/usr/share/tesseract-ocr/5/tessdata
ADD https://raw.githubusercontent.com/villaincellist/play-along/main/omr/server.py /app/server.py
RUN chmod 755 /app/server.py
RUN (userdel -r ubuntu || true) && useradd -m -u 1000 user
USER user
ENV HOME=/home/user JAVA_TOOL_OPTIONS="-Djava.awt.headless=true -Xmx6g"
EXPOSE 7860
CMD ["python3", "/app/server.py"]
