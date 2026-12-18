import http from 'k6/http';

export const options = {
  scenarios: {
    guestbook: {
      executor: 'constant-arrival-rate',
      rate: 25,
      timeUnit: '1s',
      duration: '40s',
      preAllocatedVUs: 5,
      maxVUs: 15,
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    dropped_iterations: ['count==0'],
  },
};

export default function () {
  const baseURL = __ENV.BASE_URL || 'http://127.0.0.1:3000';
  http.get(baseURL + '/', { timeout: '2s' });
}
