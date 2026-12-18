/*
VELHO CÓDIGO 


import http from 'k6/http';
import { sleep } from 'k6';

export const options = {
  vus: 50, // 50 usuários virtuais simultâneos simulados
  duration: '1m', // Duração total do teste
  //duration: '5m',
};

export default function () {
  // ATENÇÃO: Ajuste a URL abaixo para refletir o cenário que você escolheu
  //http.get('http://api:8080/stream/authorize?user_id=123&movie_id=dune2');
  http.get('http://localhost:5000/stream/authorize?user_id=usr_99823&movie_id=mov_dune_part2');
  http.get('http://localhost:5000/stream/authorize?user_id=usr_10001&movie_id=mov_dune_part2')
  http.get('http://api:5000/stream/authorize?user_id=123&movie_id=dune2');
  sleep(0.1); // Pausa de 100ms entre as requisições de cada usuário
  } 

*/



import http from 'k6/http';
import { check, sleep } from 'k6';

export const options = {
  vus: 50, // 50 utilizadores virtuais simultâneos simulados
  duration: '5m', // Duração total do teste
  // duration: '5m',
  thresholds: {
    // Exemplo: alerta se a taxa de erro (status != 200) passar de 30%
    http_req_failed: ['rate<0.30'],
  },
};

//Espectadores do filme Duna2
const users = ['usr_99823', 'usr_10001', 'usr123', 'usr_45012', 'usr_77890','usr_77777'];
const movies = ['mov_dune_part2'];


//Usuários que verão outros filmes, como naturalmente ocorre numa plataforma de streaming
const users_nondune = ['usr_02112', 'usr_56789','usr123'];
const othermovies = ['mov_dune_part1', 'mov_interstellar', 'mov_matrix', 'mov_batmanrobin'];

function pickRandom(list) {
  return list[Math.floor(Math.random() * list.length)];
}

export default function () {
  //const userId = pickRandom(users);
  //const movieId = pickRandom(movies);
  
  //const baseUrl = 'http://localhost:5000'; // Ajusta para 'http://api:5000' se correr em rede Docker/cluster
  //const baseUrl = 'http://localhost:5000';
  
  const baseUrl = __ENV.TARGET_URL || 'http://api:5000';
  let userId;
  let movieId;

  // Adição de uma condicional para escolher entre os usuários do Duna 2 e outros filmes, com viés de 90% para o Duna2:
  if (Math.random() < 0.9) {
    userId = pickRandom(users);
    movieId = pickRandom(movies);
  }
  else {
    userId = pickRandom(users_nondune);
    movieId = pickRandom(othermovies);
  }
  // 90%: ramo movies (Dune 2)
  // ex.: sorteia da othermovies ou fixa o filme de Dune 2

  const url = `${baseUrl}/stream/authorize?user_id=${encodeURIComponent(userId)}&movie_id=${encodeURIComponent(movieId)}`;
  const res = http.get(url);

  // Condicional baseada na resposta da requisição
  const ok = check(res, {
    'status é 200': (r) => r.status === 200,
    'resposta não está vazia': (r) => r.body && r.body.length > 0,
  });

  if (!ok) {
    switch (res.status) {
      case 400:
        console.log('BadRequest');
        sleep(0.3);
        break;
      case 401:
        console.log('Unauthorized');
        sleep(0.3);
        break;
      case 403:
        console.log('Forbidden');
        sleep(0.3);
        break;
      default:
        console.log(`Outro erro: status ${res.status}`);
        break;
    } 
  } else if(res.status === 200 && Math.random() < 0.05){
    //Condicional pega apenas 5% das requisições bem sucedidas, pois atualmente 80% de todas as requests são registradas
      console.log(`200 OK | user=${userId} | movie=${movieId} | body=${res.body}`);
    }

  sleep(0.1); // Pausa de 100ms entre as requisições de cada utilizador
}