// loadtest.js
import http from 'k6/http';
import { check, sleep } from 'k6';

export const options = {
  vus: __ENV.VUS ? parseInt(__ENV.VUS) : 20,
  duration: __ENV.DURATION || '30s',
  thresholds: {
    'http_req_duration{endpoint:/recommendations}': ['p(95)<1500'], // adjust live
    'checks': ['rate>0.99']
  },
};

const BASE = __ENV.BASE_URL || 'http://localhost:8000';

export default function () {
  const res = http.get(`${BASE}/recommendations/Alice`, { tags: { endpoint: '/recommendations' }});
  check(res, { 'status is 200': r => r.status === 200 });
  sleep(0.2);
}
