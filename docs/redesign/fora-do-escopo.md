# O que ficou de fora, limitações conhecidas e por quê

Em ordem de impacto para quem usa. “Já existia” quer dizer que o problema está no código recebido e não foi criado pelo redesign.

## 1. Custo e cobrança

| O quê | Situação | Por quê | Próximo passo sugerido |
|---|---|---|---|
| Estúdios especializados antigos (Trocar rosto, Retocar foto/vídeo, Anúncios, Marketing, Shorts, Faceless, Vibe Motion, Cortes, Animal falando, Avatar, Animar personagem) | Continuam com o próprio jeito de mostrar o custo, quando mostram. **Não** têm a confirmação “Esta criação é paga” das telas de imagem e vídeo. Algumas já pedem confirmação nativa do navegador em casos específicos (renderização final em 1080p, “Encontrar momentos” em Cortes, execução de fluxos). Esses textos agora estão traduzidos. | Cada estúdio tem formulário, preço e chamada próprios (só Anúncios, Marketing, Shorts, Faceless e Cortes somam cerca de 7 000 linhas). Unificar exige ler e testar cada um com respostas simuladas, o que não coube nesta etapa sem arriscar quebrar o que funciona. | Levar `ohNeedsConfirm`/`ohConfirmGen` (em `web/js/composer.js`) para um módulo comum e chamá-lo antes de cada envio pago. Ordem sugerida: Trocar rosto, Shorts, Anúncios. |
| O modo completo (Imagem › modo completo e Vídeo) continua abrindo com um modelo **pago** escolhido | Agora mostra a etiqueta “Pago”, a linha Onde/Custo e **pede confirmação com o valor** antes de enviar. Não muda o modelo sozinho. | Mudar o padrão do compositor antigo mudaria a experiência de quem já usa e o cálculo de preços. A tela simples (Cabeçalho › Imagem) já começa no computador. | Decidir com você se o padrão do compositor deve ser o modelo local quando ele estiver pronto. |
| Valores em dólar no formato americano em textos antigos (“$0.10”) | As telas novas usam “US$ 0,10”. Mensagens antigas traduzidas mantêm o número como o servidor manda. | O valor é inserido no texto pelo código antigo, antes da tradução. | Formatar com `OH.money` nos pontos de origem. |
| Saldo, créditos e cota restante | O app **não mostra**, e o redesign não inventa. A interface diz que o app não recebe o saldo e manda conferir na conta do provedor. | O servidor não tem esse dado. | Só se o provedor oferecer uma consulta de saldo. |

## 2. Telas e funções

| O quê | Situação | Por quê |
|---|---|---|
| Visual interno das telas antigas | Recebem o cabeçalho, as cores, a fonte, o foco e o contraste novos, mas mantêm a densidade e a disposição originais (texto de 13–14 px, cartões pequenos). | Redesenhar por dentro dezenas de formulários em uma etapa só arriscaria perder funções. A regra do pedido é que nada desapareça. |
| Áudio › Traduzir | Continua listada, com “(em breve)” e um aviso de que não existe nesta versão. O título “Diga em outro idioma” ainda aparece no painel direito. | A função não existe no servidor. Escondê-la mudaria o mapa do PDF; o aviso deixa claro que nada é enviado. |
| Elementos reutilizáveis (`Elements`) | Continuam ocultos, como no código recebido. | O `web/shell.css` recebido já os escondia (`display:none !important`), porque dependem de conta no site hospedado. Não ativei algo que a versão instalada desligou de propósito. |
| Excluir criações | Não existe. Arquivos enviados, pastas e vozes podem ser excluídos, com confirmação. | O servidor não tem exclusão de criações. A interface não oferece o que o servidor não faz. |
| Outros idiomas além de português e inglês | As telas novas aparecem em inglês para os outros idiomas da lista; as antigas mantêm as traduções que já tinham. | O pedido é em português; as telas novas trazem textos em pt-BR e en. |
| Faixa do cabeçalho em telas muito estreitas (≤ 760 px) | Os itens rolam na horizontal com um esmaecimento na borda. “Minhas criações” fica sempre visível. | Sete itens com texto não cabem em 390 px sem virar menu escondido, e o pedido evita menus escondidos. |
| Zoom de 200 % no modo completo | O compositor flutuante cobre parte do histórico (já existia). As telas novas não têm esse problema. | O compositor antigo é posicionado de forma fixa; mudar isso mexe em todas as abas. |
| Pasta onde o download é salvo | Não verificado. | Depende da janela `Studio.exe` (WebView2), que não roda neste ambiente Linux. |

## 3. Testes que não foram feitos

| O quê | Por quê |
|---|---|
| Sessões com pessoas iniciantes | Não havia participantes. Há um roteiro pronto em `testes.md` §5. Nada aqui afirma resultado com pessoas. |
| Leitor de tela (NVDA, Narrador) | Não existe leitor de tela neste ambiente. Nomes e papéis foram conferidos pelo axe-core e pela árvore de acessibilidade do Chromium, o que não equivale a usar um leitor. |
| Microfone ao vivo (troca de voz em tempo real) | Proibido pelo pedido. O teste confere que o microfone **não** é pedido. |
| Geração real na nuvem, cobranças reais, publicação | Proibido pelo pedido. Todo envio para a nuvem foi interceptado com resposta de teste identificada. |
| Geração real no computador (GPU) | O ambiente não tem GPU nem o modelo de 6,7 GB. O modelo local foi **simulado**. |
| A janela `Studio.exe` no Windows | O ambiente é Linux. Os testes usam Chromium, o mesmo motor do WebView2, mas não a janela. O código em `windows/` não foi alterado. |
| Teclado virtual de toque | Não há como simular o teclado de toque do Windows. |
| Envio de arquivo em formato errado, referências no compositor, controles internos do vídeo (quadro inicial/final, câmera, áudio) um a um | Exigiriam arquivos e cenários de envio que não cabiam sem risco de mandar algo para fora. As abas foram abertas e conferidas sem erro de JavaScript. |
| Fechar o app no meio de uma criação | O servidor simulado não reproduz o fechamento do Windows. |

## 4. O que não foi feito de propósito

* **O app instalado não foi tocado.** Todo o trabalho está no ramo `redesign` de uma cópia de desenvolvimento.
* Nenhum plugin instalado no projeto. O axe-core foi instalado numa pasta temporária fora do repositório, só para os testes.
* Nenhum arquivo pessoal, chave, `.env`, perfil, modelo ou dado real entrou no repositório ou nas capturas.
* O arquivo de tradução gerado (`web/js/i18n-pt.js`) foi editado por acréscimo, sem rodar `scripts/i18n_build.py`, para o
  diff ficar pequeno. As entradas novas também estão em `docs/redesign/i18n/*.json`, caso se queira reconstruir pelo script.
