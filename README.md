# VaultPull PH — Decoupled Collectibles Commerce Sandbox

A mobile-first Philippine collectibles PWA and decoupled transactional backend demonstrating how to modernize monolithic ERP storefronts without modifying ERP internals.

## Architecture Overview

```text
Next.js 16 PWA (Mobile-First, Shopee-Pattern UX)
        │  REST / JSON
        ▼
FastAPI + FastMCP (Python 3.12)
  ├── Catalog Grouping (Parent Template -> Child Variants)
  ├── Cart & Mix-and-Match Promo Engine (Buy 2 Get 1 Free)
  ├── Idempotent Guest Checkout (12% PH VAT Breakdown + COD Risk Cap)
  ├── Payment & PH Courier Webhook Orchestrator + Simulators
  ├── Transactional Outbox Queue -> Mock ERP Boundary (OpenAPI 3.1)
  └── FastMCP Tools (search_catalog, get_order_status, get_tracking_timeline)
        │
        ▼
PostgreSQL 16 + Redis 7