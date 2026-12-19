#!/usr/bin/env bash
set -e
source /opt/omnetpp-6.3.0/setenv
exec opp_run '--image-path=/workspace/inet4.5/images;/workspace/Simu5G/images' "$@"
