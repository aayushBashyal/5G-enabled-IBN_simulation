FROM ubuntu:24.04

SHELL ["/bin/bash", "-c"]
ARG BUILD_JOBS=4

RUN apt-get update && apt-get install -y --no-install-recommends \
    bison build-essential ca-certificates clang curl flex git libqt6svg6 \
    libxml2-dev perl pkg-config python3 python3-matplotlib python3-numpy \
    python3-packaging python3-pandas python3-scipy qt6-base-dev qt6-tools-dev \
    zlib1g-dev && rm -rf /var/lib/apt/lists/*

# The official OMNeT++ source release and its published SHA-256.
WORKDIR /opt
RUN curl -fsSL --retry 3 -o omnetpp.tgz \
    https://github.com/omnetpp/omnetpp/releases/download/omnetpp-6.3.0/omnetpp-6.3.0-core.tgz && \
    echo '8bfe89e36c0fc1e80853b46e27c01cff670002fdd2abdba989e8148240748fd1  omnetpp.tgz' | sha256sum -c - && \
    tar -xzf omnetpp.tgz && rm omnetpp.tgz

WORKDIR /opt/omnetpp-6.3.0
RUN source setenv && \
    ./configure WITH_QTENV=yes WITH_OSG=no WITH_SCAVE_PYTHON_BINDINGS=no && \
    make -j"${BUILD_JOBS}" MODE=release base

WORKDIR /workspace/inet4.5
RUN git init -q && \
    git fetch --depth 1 https://github.com/inet-framework/inet.git 0a1d4097331b6731639fd07dd742bd560470c720 && \
    git checkout --detach FETCH_HEAD && \
    source /opt/omnetpp-6.3.0/setenv && source ./setenv -q && \
    make makefiles && make -j"${BUILD_JOBS}" MODE=release

WORKDIR /workspace/Simu5G
RUN git init -q && \
    git fetch --depth 1 https://github.com/Unipisa/Simu5G.git 894b6978cba3c9a4fae28e2b0ee01282a2e469d1 && \
    git checkout --detach FETCH_HEAD && \
    source /opt/omnetpp-6.3.0/setenv && source /workspace/inet4.5/setenv -q && \
    make makefiles && make -j"${BUILD_JOBS}" MODE=release

WORKDIR /workspace/RL_5G_AttackMitigation
COPY src/ src/
RUN source /opt/omnetpp-6.3.0/setenv && \
    opp_makemake --deep -o RL_5G_AttackMitigation --make-so \
    -I/workspace/inet4.5/src -I/workspace/Simu5G/src \
    -L/workspace/inet4.5/src -L/workspace/Simu5G/src -lINET -lsimu5g && \
    make -j"${BUILD_JOBS}" MODE=release

COPY simulations/ simulations/
COPY scripts/entrypoint.sh /usr/local/bin/simulation-entrypoint
WORKDIR /workspace/RL_5G_AttackMitigation/simulations
ENTRYPOINT ["/usr/local/bin/simulation-entrypoint"]
CMD ["-u", "Cmdenv", "-c", "Normal", "-r", "0", "-f", "omnetpp.ini"]
