#!/usr/bin/env bash

set -e
set -x

mypy searchjob
ty check searchjob
ruff check searchjob
ruff format searchjob --check
