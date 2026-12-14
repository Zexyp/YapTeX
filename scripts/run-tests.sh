#!/bin/bash
set -e

python -m unittest -v

shopt -s globstar
pylint src/yaptex/**/*.py
