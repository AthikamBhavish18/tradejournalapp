import createClient from 'openapi-fetch'
import type { paths } from './api-types'

// Vite dev server proxies /api -> http://localhost:8000 (see vite.config.ts).
// In production this is served from the same origin behind CloudFront (PRD §8).
export const api = createClient<paths>({ baseUrl: '/' })
