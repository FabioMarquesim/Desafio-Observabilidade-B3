import http from 'k6/http';
import { check } from 'k6';
import { sleep } from 'k6';

export const options = {
  vus: 50,
  duration: '5m',
  thresholds: {
    checks: ['rate==1'],
    http_req_failed: ['rate==0'],
  },
};

http.setResponseCallback(http.expectedStatuses(200, 503));

export function setup() {
  const deadline = Date.now() + 60000;

  while (Date.now() < deadline) {
    const response = http.get('http://api:8080/metrics');
    if (response.status === 200) {
      return;
    }
    sleep(1);
  }

  throw new Error('API did not become ready within 60 seconds');
}

export default function () {
  const userId = `usr_${Math.floor(Math.random() * 100000)}`;
  const response = http.get(
    `http://api:8080/stream/authorize?user_id=${userId}&movie_id=mov_dune_part2`
  );
  check(response, {
    'authorization returns 200 or expected 503': (res) => res.status === 200 || res.status === 503,
  });
  sleep(0.1);
}
