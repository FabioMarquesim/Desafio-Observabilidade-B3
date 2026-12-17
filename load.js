import http from 'k6/http';
import { check, sleep } from 'k6';

export const options = {
    vus: 50,
    duration: '5m',
};

export default function () {
    const response = http.get(
        'http://api:8080/live-sync/track?artist=Foo%20Fighters&title=Everlong'
    );

    check(response, {
        'status HTTP 200': (res) => res.status === 200,
    });

    sleep(0.1);
}