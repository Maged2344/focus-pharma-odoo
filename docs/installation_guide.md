# Installation Guide

## Prerequisites

- Docker Engine
- Docker Compose v2
- Odoo 18 Enterprise license and Enterprise addons source
- PostgreSQL 16 container or managed PostgreSQL 16
- DNS and TLS termination for production

## Install

1. Copy `.env.example` to `.env`.
2. Set secure values for `POSTGRES_PASSWORD` and `ODOO_ADMIN_PASSWORD`.
3. Mount licensed Enterprise addons at `ENTERPRISE_ADDONS_PATH`.
4. Start the stack with `docker compose up -d`.
5. Install `focus_base` first.
6. Install later `focus_*` modules according to the approved implementation phase.

## Production Notes

The current VM has 1 CPU. For the requested scale, use a larger VM, managed PostgreSQL, backups, monitoring, and a reverse proxy with TLS.
