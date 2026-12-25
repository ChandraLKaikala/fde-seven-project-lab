FROM ollama/ollama@sha256:668c3d617fb5909328accbb74eb435e2fde5573a6b8227636c6d90fa0abf52b5
# Keep the distribution and model server. Only update affected Noble packages.
RUN apt-get -o APT::Update::Error-Mode=any update \
 && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends --only-upgrade login passwd \
 && for pkg in login passwd; do \
      dpkg --compare-versions "$(dpkg-query -W -f='${Version}' "$pkg")" ge '1:4.13+dfsg1-4ubuntu3.4' || exit 1; \
    done \
 && rm -rf /var/lib/apt/lists/*
