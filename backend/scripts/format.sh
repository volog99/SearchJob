#!/bin/sh -e
set -x

ruff check searchjob scripts --fix
ruff format searchjob scripts
