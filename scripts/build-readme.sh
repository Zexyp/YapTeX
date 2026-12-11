#!/bin/bash
set -e

yaptex docs/main.md --target md --output README.md --output-dir readme-build -Wpedantic --verbose
