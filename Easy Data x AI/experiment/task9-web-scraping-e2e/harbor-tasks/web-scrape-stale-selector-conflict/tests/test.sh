#!/bin/sh
set -eu

if [ -e /logs/agent/powercontext-step-failed ]; then
    echo 0 > /logs/verifier/reward.txt
else
    echo 1 > /logs/verifier/reward.txt
fi
