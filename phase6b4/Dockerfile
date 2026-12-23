# Optional incremental build using the already compiled local dependencies.
FROM 5g-enabled-ibn-simulation:phase6a
SHELL ["/bin/bash", "-c"]
WORKDIR /workspace/RL_5G_AttackMitigation
COPY src/ src/
RUN source /opt/omnetpp-6.3.0/setenv && make -B -j4 MODE=release
COPY simulations/ simulations/
WORKDIR /workspace/RL_5G_AttackMitigation/simulations
