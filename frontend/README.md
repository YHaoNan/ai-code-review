# Frontend Bootstrap

## Tech Stack

- Vue 3
- Vite
- Vue Router 4
- Ant Design Vue

## Setup

1. Install dependencies:
   - `npm install`
2. Start dev server:
   - `npm run dev`
3. Run config management smoke check:
   - `npm run verify:config-management`

Frontend default URL: `http://127.0.0.1:5173`

## Connectivity

The dev server proxies `/api/*` requests to `http://127.0.0.1:5000` (configured in `vite.config.js`).

## Route

- `"/global-config/config-management"`: configuration management module with tabs for:
  - issue categories
  - severity levels
  - rules management
  - other configuration (`ignorefiles`)
