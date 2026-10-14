#!/bin/sh
# Thin wrapper: required nonclinical studies by modality and stage.
# Usage: required_studies.sh --modality small-molecule --stage first-in-human --duration-weeks 4
set -eu
exec pharmaskills reg required-studies "$@"
