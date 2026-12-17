// URL da API (se você passar TARGET_URL no ambiente, usa ela; senão, usa localhost na porta 5000)
const TARGET_URL = process.env.TARGET_URL || "http://localhost:5000/stream/authorize";

// Intervalo entre uma requisição e outra, em milissegundos (800 ms = 0,8 segundo)
const INTERVAL_MS = Number(process.env.INTERVAL_MS || 800);

// Listas de valores para testar cenários diferentes no app.py
const USERS = ["usr_99823", "usr_10001", "usr_99999", ""]; // "" simula usuário não informado (400)
const MOVIES = ["mov_dune_part2", "mov_interstellar", "mov_inexistente"]; // testa filmes válidos e inválidos
const BANDWIDTHS = [4.5, 12.0, 28.0, 65.0]; // testa faixas de banda (720p, 1080p, 4K)

// Função auxiliar: sorteia um item qualquer de um array (lista)
function sortear(lista) {
  const indice = Math.floor(Math.random() * lista.length);
  return lista[indice];
}

// Gera uma carga simulada entre 0.00 e 1.00 (igual ao get_server_load do app.py)
function cargaAleatoria() {
  return Number(Math.random().toFixed(2));
}

// Função principal que faz uma chamada HTTP para a API Flask
async function enviarRequisicao() {
  const userId = sortear(USERS);
  const movieId = sortear(MOVIES);
  const bandwidth = sortear(BANDWIDTHS);
  const load = cargaAleatoria();

  // URLSearchParams monta a query string com segurança (?user_id=...&movie_id=...)
  const params = new URLSearchParams();
  if (userId) params.set("user_id", userId);
  if (movieId) params.set("movie_id", movieId);
  params.set("bandwidth_mbps", String(bandwidth));
  params.set("load", String(load));

  const urlCompleta = `${TARGET_URL}?${params.toString()}`;
  const inicio = performance.now();

  try {
    // 'await' espera a resposta da API antes de continuar esta função
    const resposta = await fetch(urlCompleta);
    const dados = await resposta.json();
    const tempoMs = (performance.now() - inicio).toFixed(1);

    console.log(
      `[${resposta.status}] ${tempoMs}ms | user=${userId || "VAZIO"} | movie=${movieId} | bw=${bandwidth} | load=${load} -> authorized=${dados.authorized} | res=${dados.resolution}`
    );
  } catch (erro) {
    // Se a API Flask estiver desligada ou inacessível, cai aqui em vez de quebrar o script
    console.error("Falha ao conectar na API:", erro.message);
  }
}

console.log(`Client iniciado! Enviando requisições para ${TARGET_URL} a cada ${INTERVAL_MS}ms...`);
console.log("Pressione Ctrl + C para parar.\n");

// Dispara a primeira requisição imediatamente e depois repete no intervalo definido
enviarRequisicao();
setInterval(enviarRequisicao, INTERVAL_MS);