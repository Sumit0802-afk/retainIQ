# RetainIQ frontend

Next.js (App Router), TypeScript, Tailwind CSS, shadcn/ui-style components on Radix, Recharts, React Hook Form and Zod.

## Run it

Needs Node.js 20.9 or later.

```bash
npm install
npm run dev
```

Open http://localhost:3000. Before committing, run `npm run lint` and `npm run build`.

## Sample data and the API

The app starts in sample mode. Everything in `src/mocks` is invented, and no score comes from a trained model.

To use FastAPI, copy `.env.example` to `.env.local`, set `NEXT_PUBLIC_DATA_SOURCE=api` and restart. All endpoints below exist; see `docs/api.md`. Each function in `src/services` names the endpoint it calls, and the response shapes are in `src/types/index.ts`. The API should return camelCase keys.

| Endpoint | Used by |
| --- | --- |
| `GET /analytics/dashboard`, `/analytics/churn` (`?range=7d\|30d\|90d\|12m`), `/analytics/ltv` | Dashboard, Churn Intelligence, LTV Analytics |
| `GET /customers`, `/customers/{id}` | Customers, search |
| `GET /segments` | Segmentation, campaign form |
| `GET, POST /campaigns`, `GET, PATCH, DELETE /campaigns/{id}`, `POST /offers` | Campaigns, offers |
| `GET /simulator/pools` | Revenue Simulator |
| `POST /assistant/messages` | AI Assistant |
| `GET /reports/{id}`, `/models`, `/notifications` | Reports, Model Monitor, header |

Settings, saved scenarios and chat history are kept in the browser (`src/lib/stores.ts`) until user accounts exist.

## Structure

- `src/app`: routes. Each page only sets its title and renders one view.
- `src/components`: one folder per feature, plus `ui`, `charts` and `tables` for shared parts.
- `src/services`: the only code that chooses between sample data and the API.
- `src/mocks`: the sample dataset. Every metric is calculated from the same customers.
- `src/app/globals.css`: colours for the Slate, Midnight and Light themes.
