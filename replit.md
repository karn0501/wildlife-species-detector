# Workspace

## Overview

pnpm workspace monorepo using TypeScript. Each package manages its own dependencies.

## Stack

- **Monorepo tool**: pnpm workspaces
- **Node.js version**: 24
- **Package manager**: pnpm
- **TypeScript version**: 5.9
- **API framework**: Express 5
- **Database**: PostgreSQL + Drizzle ORM
- **Validation**: Zod (`zod/v4`), `drizzle-zod`
- **API codegen**: Orval (from OpenAPI spec)
- **Build**: esbuild (CJS bundle)
- **AI**: OpenAI via Replit AI Integrations (gpt-5.2 with vision for species detection)

## Key Commands

- `pnpm run typecheck` — full typecheck across all packages
- `pnpm run build` — typecheck + build all packages
- `pnpm --filter @workspace/api-spec run codegen` — regenerate API hooks and Zod schemas from OpenAPI spec
- `pnpm --filter @workspace/db run push` — push DB schema changes (dev only)
- `pnpm --filter @workspace/api-server run dev` — run API server locally

See the `pnpm-workspace` skill for workspace structure, TypeScript setup, and package details.

## IBIS Wildlife Species Identifier

A React web app for detecting and classifying wildlife species from the Indian subcontinent via image upload.

### Taxonomic Groups Supported (IBIS Portal)
- Mammals
- Reptiles
- Insects
- Birds
- Amphibians
- Arachnids

### Special Cases
- **Human detected**: Returns "Homo sapiens" classification
- **Not in IBIS records**: Species outside Indian subcontinent or unrecognized subjects shown with "Not in Records" status

### Architecture
- **Frontend**: `artifacts/ibis-identifier/` — React + Vite, dark theme UI matching IBIS portal style
- **Backend**: `artifacts/api-server/` — Express 5 API server
- **AI**: OpenAI gpt-5.2 vision model via Replit AI Integrations (no API key needed)
- **API Endpoint**: `POST /api/species/detect` — multipart/form-data with image file

### API Contract
- `POST /api/species/detect` — Upload image, returns detected species with: common name, scientific name, taxonomic group, confidence score, IBIS status, habitat, conservation status, description
- Supports multiple detections in a single image
- Returns `imageAnalysisSummary` and `processingTime`
