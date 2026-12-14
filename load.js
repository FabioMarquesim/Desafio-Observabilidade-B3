import http from 'k6/http';
import { sleep } from 'k6';

export const options = {
  vus: 50,
  duration: '5m',
};

export default function () {
  const userId = `usr_${Math.floor(Math.random() * 100000)}`;
  http.get(`http://api:8080/stream/authorize?user_id=${userId}&movie_id=mov_dune_part2`);
  sleep(0.1);
}
