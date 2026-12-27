# Viral Finder Regular Guide

Versão independente inspirada em https://github.com/saulojosee1/viral-finder.
Rode em pasta própria com Python 3.11 ou superior. Usa apenas a biblioteca padrão.
O painel está em português e os vídeos são pesquisados em inglês nos EUA.

## Teste imediato

Abra demo/index.html ou execute:

    python radar.py --demo
    python -m unittest -v test_radar

A demonstração usa exemplos fictícios. Os títulos da demonstração não abrem vídeos.

## Coleta do YouTube

No Google Cloud, ative YouTube Data API v3 e crie uma chave restrita à API.
Defina YOUTUBE_API_KEY no ambiente. Em Bash, sem salvar a chave no histórico:

    read -rsp "Chave do YouTube: " YOUTUBE_API_KEY
    export YOUTUBE_API_KEY
    python radar.py

No PowerShell:

    $env:YOUTUBE_API_KEY = [System.Net.NetworkCredential]::new('', (Read-Host -AsSecureString 'Chave do YouTube')).Password
    python radar.py

Abra reports/index.html. O CSV e o JSON ficam na mesma pasta. Uma coleta bem-sucedida
substitui a anterior. Uma busca vazia limpa os resultados antigos. Falhas da API mantêm a versão anterior.
Use python radar.py --max-subs 20000 para reduzir o teto a 20 mil.

## GitHub Actions opcional

Extraia o conteúdo na raiz de um repositório próprio, incluindo .github/workflows.
Cadastre YOUTUBE_API_KEY nos secrets do Actions. Execute Viral Finder Regular Guide via Run workflow
ou aguarde o agendamento de 11h35 UTC no branch padrão. Baixe o artefato regular-guy-us
da execução. Ele fica disponível por até 7 dias. O job deploy publica o painel e seus dados no GitHub Pages. Para republicar sem nova coleta, informe o ID numérico da execução no campo report_run enquanto o artefato estiver disponível.
Evite usar a mesma cota simultaneamente com o robô antigo sem conferir os limites do projeto.

## Critérios ajustáveis em radar.py

- QUERIES inclui 16 termos, 2 janelas e 2 faixas (medium, long). São 64 buscas search.list,
  com até 50 resultados por consulta, mais chamadas em lotes de até 50 vídeos e canais.
  A API retorna uma amostra. A busca de 7 dias ordena por visualizações e a de 3 dias
  por relevância. Os IDs são deduplicados. O título precisa ter relação com o tema.
- Só canais com inscritos públicos até 50 mil, independentemente da data de criação.
  Vídeos de pelo menos 4 minutos. Exclui transmissões e títulos fora do perfil.
  O idioma considera metadados e, quando ausentes, usa indícios do título e a busca EN.
  US define a região de busca. Views e inscritos são globais. Não há informação
  pública exata sobre idade, dispositivo ou nacionalidade dos espectadores de terceiros.
- Validado: até 7 dias, 10 mil views, média de 800/dia e pelo menos 1x os inscritos.
  Emergente: menos de 72 horas, 3 mil views, média de mil/dia e 1,5x os inscritos.
  Sinal inicial cobre vídeos com menos de 24h, a partir de mil views, 100 views/h e 1x os inscritos.
  Vale o primeiro critério atendido na ordem acima. A aba Potencial viral mostra todas
  as fases com menos de 72h. Escolha Mais recentes para priorizar a idade.
  Os limites se aplicam no momento da coleta. O CSV e o JSON incluem todos os resultados,
  com fresh e ageSeconds para filtrar. A página é estática, rode novamente para atualizar.
  Para o filtro e a nota, usa-se piso de
  500 inscritos e 6 horas de publicação. A tabela mostra as razões reais e a média
  de views por hora desde a publicação. Não mede o crescimento da última hora.
- Nota heurística: 10 pontos de recência (decaimento linear em 7 dias), 35 de velocidade e 25 de views/inscritos, em escala logarítmica
  limitada a 1.000 views/h e 25x. Até 30 de afinidade editorial: 12 para o núcleo de
  treino, 4 por marcador e 6 para 8–20 minutos. O bônus de duração é uma hipótese editorial.
  Café, recuperação e nutrição complementares ficam após o núcleo na ordem padrão.
- Antes de modelar um vídeo, compare o título, a miniatura e o histórico do canal.
  O indicador views/inscritos é uma aproximação, não um cálculo sobre a mediana dos vídeos.

## Repetir a coleta no mesmo dia

Marque Economizar cota na execução manual ou use `python radar.py --compact` para fazer 32 buscas na faixa medium (4 a 20 minutos). A execução diária continua com 64 buscas nas duas faixas. Itens sem duração válida são descartados individualmente.
