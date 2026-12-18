# Sistema de Gestão do Bar — v21

Sistema local completo para o bar: mesas e comandas pelo celular dos
garçons, estoque com baixa automática, caixa, relatórios, fornecedores e
usuários com login. Roda no computador do bar, sem instalar bibliotecas:
só o Python 3 (python.org para Windows; marque "Add python.exe to PATH"
ao instalar). A operação do dia a dia não precisa de internet; a
internet só é usada, se houver, para a **atualização automática** (v19).

**Esta é a versão atual (v21) e substitui todas as anteriores.**
A versão aparece no topo do sistema (ao lado do nome do bar), na tela de
login e em Configurações.

## Histórico de versões

- **v21** — **botão "Dividir conta" no fechamento de mesa** (pedido do
  Felipe): na seção **Fechamento de mesa**, ao lado de imprimir a
  conferência e fechar a conta. Abre um painel para escolher o número
  de pessoas (**− / +**, de 2 a 20) e mostra o valor de cada parte
  sobre o **saldo restante** (total com taxa, já descontados os
  pagamentos parciais), em **centavos exatos** — ex.: R$ 100,00 em 3
  pessoas = R$ 33,34 + R$ 33,33 + R$ 33,33, e a soma fecha o saldo.
  Cada parte tem botão **"Receber R$ …"**, que registra o pagamento
  como **pagamento parcial** comum (sem perguntar forma de pagamento —
  continua no relatório da maquininha) e marca a parte como paga, até
  o saldo zerar; o número de pessoas trava depois do primeiro
  recebimento. Fechar o painel sem receber nada não altera a comanda.
  A divisão é só ajuda de cálculo/registro: **não cria mesas nem
  comandas separadas**, vale para salão e delivery e o garçom pode
  usar. A trava de só fechar com a **conferência impressa e
  atualizada** continua valendo — receber partes depois de imprimir
  desatualiza a conferência e pede reimprimir antes de fechar, como
  qualquer pagamento parcial. Sem taxa de entrega e sem comissão de
  garçom.

- **v20** — **tela Cadastros e menu reorganizado** (pedido do Felipe):
  saem do menu principal as telas **Produtos**, **Fornecedores** e
  **Usuários**; entra a tela **Cadastros** (só admin) com quatro
  botões — **Cadastro de Produtos**, **Cadastro de Compras**,
  **Cadastro de Fornecedores** e **Cadastro de Usuários**. Ao tocar
  num botão, a tela se ajusta para aquele cadastro, com listar,
  cadastrar, editar e excluir/desativar como já era em cada área
  (importar cardápio Zero Grau continua em Cadastro de Produtos;
  compra continua dando entrada no estoque; usuários com papéis
  admin/garçom e regras de senha da v14). O cadastro de
  **categorias de produtos** saiu de **Configurações** e foi para
  dentro de **Cadastro de Produtos** (com a definição de envio para
  a cozinha); **Configurações** fica exclusiva para configurações
  do sistema (nome do bar, mesas, taxa padrão, impressora,
  atualização manual/automática e backups). Menu resultante:
  **Mesas, Estoque, Caixa, Relatórios, Cadastros, Configurações**;
  garçom continua só com mesas/comandas. Nenhum dado ou função foi
  apagado — só mudou o lugar. Segurança, cardápio, meia + meia,
  auto-atualização e a correção do Estoque mantidos. Sem taxa de
  entrega e sem comissão de garçom.

- **v19** — **auto-atualização via GitHub**: o sistema verifica sozinho
  se há versão nova (ao iniciar e a cada 6 horas, sem travar o bar),
  baixa os arquivos do repositório público
  `github.com/Hakanter/bar-comandas`, confere a assinatura (sha256) de
  cada arquivo e **só aplica com o bar fechado ou sem mesas/comandas
  abertas** — com mesas abertas, a atualização fica **pendente** (aviso
  na tela do admin) e entra automaticamente **ao fechar o bar** ou na
  próxima inicialização sem mesas abertas. Antes de aplicar faz o mesmo
  backup automático da v18, troca só os arquivos do programa (o
  `bar.db` nunca é substituído), registra no histórico como usuário
  "automático" e reinicia sozinho. Em **Configurações → Atualização
  automática** (só admin) ficam a versão instalada, a última
  verificação e o resultado, o botão **Verificar agora** e a chave
  **liga/desliga** (ligada por padrão). Sem internet ou com o servidor
  fora do ar, nada acontece: o erro fica registrado para o admin e o
  sistema tenta de novo no próximo ciclo — garçom não vê aviso de rede
  nem acessa essas configurações. O atualizador manual por `.zip` da
  v18, a segurança da v14 e o cardápio da v17 continuam valendo. Sem
  taxa de entrega e sem comissão de garçom (não são cobradas).
  Correção junto: a aba **Estoque** não abria (clicar não fazia nada) e
  o **relatório de estoque do fechamento do bar** quebrava, por uma
  consulta montada na ordem errada desde a v17; os dois voltaram a
  funcionar, e se o estoque não carregar a tela mostra o erro com botão
  de tentar de novo, em vez de ficar muda. **Produtos e Estoque foram
  separados** (estavam iguais): **Produtos** é só o cadastro do
  cardápio (nome, preço, categoria, meia porção, ativar/desativar,
  importar cardápio — sem saldo nem movimentação, e editar preço nunca
  zera custo/estoque); **Estoque** é só quantidade (saldo, mínimo,
  custo, valor em estoque, entrada/ajuste rápidos, alertas e histórico
  de movimentações — sem editar preço/categoria).

- **v18** — **atualizador dentro do sistema**: em **Configurações**
  (só admin), card **Atualizar sistema** — escolha o arquivo `.zip`
  da nova versão, toque em **Verificar pacote** (o sistema confere se
  é um pacote válido e mostra "v18 → v19", por exemplo), confirme em
  **Atualizar agora** e aguarde: ele faz **backup automático** dos
  arquivos e do banco em `backups/`, troca só os arquivos do programa
  (**mesas abertas, comandas, produtos e estoque são preservados** —
  o `bar.db` nunca é substituído), **reinicia sozinho** e a tela
  recarrega já na versão nova. Pacote inválido, com arquivo estranho
  ou caminho malicioso é recusado; versão igual ou mais antiga só
  entra com confirmação extra de forçar. Se a atualização falhar no
  meio, os arquivos anteriores são restaurados do backup. Em
  Configurações também ficam o **histórico de atualizações** (quem,
  quando, de qual versão para qual) e os **backups** com botão
  **Restaurar** (volta só os arquivos do programa; o banco atual é
  mantido). Segurança da v14 e cardápio da v17 mantidos.

- **v17** — **cardápio Zero Grau Cervejaria cadastrado**: botão
  **Importar cardápio Zero Grau** em **Cadastros → Cadastro de Produtos** (só admin) que
  cadastra os **49 itens** do cardápio nas **6 categorias separadas
  exatamente como na foto, na mesma ordem**: **Porções** (15 itens —
  única categoria que envia para a cozinha; todas permitem meia
  porção, com a meia valendo metade do inteiro), **Bebidas** (15),
  **Long Neck 330ml** (7), **Cerveja 600ml** (6), **Cerveja Lata**
  (3) e **Outros** (3). Cervejas levam o tamanho no nome (ex.:
  "Heineken Long Neck 330ml", "Heineken 600ml", "Original Lata")
  para não confundir na comanda. A importação é segura para o banco
  já em uso: **rodar de novo não duplica** — item com o mesmo nome
  tem preço/categoria/meia/ordem atualizados, preservando estoque,
  custo e estoque mínimo, e produtos criados manualmente não são
  apagados nem alterados. Ao importar, se o nome do bar ainda
  estiver o padrão ("Meu Bar"), ele passa a ser **Zero Grau
  Cervejaria**; nome já personalizado para outro valor não é
  sobrescrito (o resumo avisa). Em **instalação nova** (banco
  vazio), o sistema já nasce com o cardápio cadastrado. Categorias
  e itens passam a ser exibidos na ordem do cardápio (lançamento,
  Produtos, Estoque e lista de categorias); categorias/produtos
  antigos ou manuais ficam depois. Segurança da v14 e meia + meia
  da v15/v16 mantidas.

- **v16** — **só as meias porções separadas**: na tela **Lançar item**,
  a porção inteira voltou para a seção da categoria (ex.: **PORÇÕES**),
  junto com as outras porções, com toque direto como antes. Só as
  meias ficam separadas, numa seção chamada **Meia porção** logo abaixo
  da categoria, mantendo a montagem meia + meia da v15 (escolher as
  duas metades, preço somado das meias, item único na comanda e na
  cozinha, baixa de 0,5 de cada metade). Saíram os títulos "Porções
  inteiras" e "Meia + meia (montar porção)". Na escolha da segunda
  metade, o mesmo sabor não aparece de novo (meia + meia do mesmo
  produto não é oferecida — quem quer o mesmo sabor pede a inteira);
  se só houver um produto com meia porção cadastrado, a janelinha
  avisa que é preciso outro produto com meia para montar.

- **v15** — **porções inteiras e meias em menus separados (meia + meia)**:
  na tela **Lançar item**, produtos que permitem meia porção aparecem em
  duas seções: **Porções inteiras** (toque soma a inteira direto, como
  antes) e **Meia + meia (montar porção)**. Meia porção não lança mais
  sozinha: o garçom toca na primeira metade e escolhe a outra metade
  numa janelinha (ex.: meia batata + meia carne) para completar uma
  porção inteira — pode ser do mesmo sabor. O preço da combinação é a
  soma das duas meias e aparece antes de confirmar; cancelar volta sem
  lançar. Dá para montar várias combinações (cartão laranja com contador,
  lista das combinações selecionadas e botão para desfazer/remover). Na
  comanda e na conferência a combinação é um item só ("Meia Batata
  Simples + Meia Carne"); na cozinha sai "1x MEIA BATATA SIMPLES + MEIA
  CARNE"; o estoque baixa 0,5 de cada metade ao fechar a mesa e os
  relatórios contam 0,5 para cada produto. Comandas antigas com meia
  simples (v9–v14) continuam exibindo e fechando normalmente. As
  correções de segurança da v14 foram mantidas.

- **v14** — **segurança (auditoria de login e do app)**: trava contra
  tentativa repetida de senha (5 erros seguidos bloqueiam o login por
  1 minuto; insistindo, 5 minutos), aviso na tela enquanto a senha do
  admin for a padrão (`admin123`), senha nova com pelo menos 6
  caracteres, sessão que expira no servidor em 30 dias e fica guardada
  só como código embaralhado no banco, garçom sem ver custo/estoque dos
  produtos nem o IP da impressora, valores negativos ou absurdos
  recusados (preço, estoque, taxa, pagamento), requisição gigante ou
  inválida recusada sem derrubar o sistema, duplo clique não duplica
  lançamento nem pagamento parcial e proteções extras no navegador
  (anti-CSRF e cabeçalhos de segurança). Nada muda no uso do dia a dia:
  garçons no celular e admin no computador como antes, e os dados são
  preservados ao atualizar por cima.

- **v13** — **botão de pendentes indisponível sem pendentes**: na tela da
  comanda, o botão **Enviar pendentes para a cozinha** fica **cinza e
  sem clique** quando não há nenhum item pendente de envio para a
  cozinha (ele continua visível, só indisponível). Quando há pendente
  — por exemplo, se a impressora falhou no envio automático ao
  confirmar o lançamento (v11) — o botão volta a ficar verde e
  clicável, com a quantidade (ex.: "Enviar pendentes para a cozinha
  (3)"). O estado acompanha a comanda: após confirmar lançamento,
  após reenvio manual, ao remover item pendente e ao abrir/trocar de
  mesa.

- **v12** — **meia porção em janela que sobe de baixo**: ao tocar num
  item que permite meia porção, em vez da escolha grande dentro da lista
  (que no celular empurrava tudo e confundia), abre uma janelinha fixa na
  parte de baixo da tela, por cima da lista, sem perder a rolagem. Nela
  ficam duas linhas — **Inteira** e **Meia porção**, com preço — cada uma
  com botões **−** e **+** grandes e a quantidade no meio, o subtotal do
  item e o botão **Pronto**. Tocar fora da janela também fecha, mantendo
  a seleção; abrir de novo mostra as quantidades já escolhidas. Ao
  fechar, o cartão continua laranja com o selo de quantidade e o texto
  "Nx inteira + Mx meia" (zerar volta ao normal). Item sem meia porção
  continua somando direto ao toque, e confirmar continua lançando e
  enviando para a cozinha na mesma ação (v11).

- **v11** — **confirmar já lança e envia para a cozinha**: na barra da
  seleção, o botão virou **Confirmar e enviar para a cozinha** quando há
  item de cozinha selecionado (a barra mostra quantos vão). Um toque
  lança os itens na comanda e já imprime/envia para a cozinha os de
  categorias marcadas "Enviar para a cozinha" (meia porção identificada,
  mesmo modelo de impressão); bebidas e demais categorias que não enviam
  só lançam. Se a impressora não responder, os itens continuam lançados
  e ficam **pendentes**, com aviso na tela — o botão **Enviar pendentes
  para a cozinha** (com a quantidade) continua na comanda para reenvio
  manual/correções, sem duplicar o que já foi enviado.

- **v10** — **Pagamento e Fechamento abaixo do lançamento de itens**:
  na tela da comanda, a ordem passou a ser lista de itens da mesa,
  **Lançar item** (com a seleção colorida e contagem da v9) e, abaixo
  dele, **Pagamento** (pagamento parcial, mesa continua aberta) e
  **Fechamento de mesa** (imprimir conferência, fechar conta e
  cancelar comanda). Só mudou a ordem das seções: a trava da
  conferência impressa/atualizada para fechar, o fechamento sem
  perguntar taxa/desconto/forma de pagamento e sem imprimir ao fechar
  e todo o resto continuam iguais.

- **v9** — **quantidade selecionada direto no item, ao lançar**: na tela
  "Lançar item" da comanda, cada toque no cartão soma 1 à seleção, o
  cartão **muda de cor** (fundo laranja com borda branca) e mostra um
  **selo grande com a quantidade** (ex.: "3x") e o subtotal do item,
  para o garçom enxergar de relance o que já escolheu. O botão **−** no
  cartão diminui (zerar volta à cor normal e some o selo). No fim da
  tela fica a barra da seleção (itens e valor, ainda não lançados) com
  **Confirmar lançamento** e **Limpar seleção**. Meia porção continua:
  ao tocar num item que permite meia, escolhe inteira/meia e cada uma
  conta na seleção. O contador é só da seleção em andamento; itens já
  lançados continuam na lista da comanda, acima.

- **v8** — **relatório de estoque ao fechar o bar** e **tela de Estoque
  melhorada**. Ao fechar o bar, junto do relatório do dia sai o
  relatório de estoque do período (tela + impressão, guardado no
  histórico de fechamentos em Relatórios, com opção de imprimir só o
  estoque): por produto controlado, saldo inicial (abertura do bar),
  entradas, saídas por venda, ajustes e saldo final, com destaque para
  item baixo/zerado/negativo, itens sem movimentação resumidos e valor
  em estoque pelo custo quando há custo cadastrado. A tela de Estoque
  ganhou resumo no topo (itens, alertas e valor em estoque), busca por
  nome, filtro por categoria e por situação (baixo/zerado/negativo),
  ordenação por nome, menor saldo ou mais vendidos (30 dias), selo de
  situação em cada item, entrada/ajuste rápidos na própria lista e
  histórico de movimentações por produto. Estoque continua só para o
  admin. Sem taxa de entrega e sem comissão de garçom (não são
  cobradas).

- **v7** — **confirmação antes de fechar a mesa, com conferência
  obrigatória**: a mesa só fecha se a **conferência (pré-conta) foi
  impressa** pelo botão de conferência e está atualizada — se lançar
  item, remover item ou registrar pagamento parcial depois da impressão,
  a conferência fica desatualizada e é preciso imprimir de novo. Ao
  tocar em **Fechar conta** sem conferência atualizada, o sistema avisa
  "Imprima a conferência antes de fechar a mesa" e oferece imprimir na
  hora; com a conferência em dia, pede confirmação ("Fechar a Mesa X?
  Saldo a cobrar: R$ Y") antes de fechar. O bloqueio também é feito no
  servidor, então tela antiga ou outro aparelho não fecha sem
  conferência. A tela da comanda mostra se a conferência já foi
  impressa ou está pendente/desatualizada.
- **v6** — ajuste de tamanhos na impressão da cozinha: "Cozinha" sai no
  **mesmo tamanho do nome do bar**, e "*** DELIVERY ***", "DELIVERY D1"
  (e "MESA X" do salão, para manter consistência) saem no **mesmo tamanho
  de "*** PARA ENTREGA ***"**, em negrito e em uma linha só — na
  impressora térmica e na tela de impressão do navegador. Os itens
  continuam grandes.
- **v5** — ajuste na impressão da cozinha de delivery: o informativo
  "*** PARA ENTREGA ***" sai com letras menores, em **uma linha só**
  (antes quebrava em duas), tanto na impressora térmica quanto na
  tela de impressão do navegador.
- **v4** — **mesas de delivery** (D1, D2...) em seção própria na tela de
  mesas, em cor diferente (azul livre, laranja ocupada), com dados do
  cliente/endereço na comanda; todo pedido dessas mesas sai na cozinha
  com o informativo **"*** DELIVERY — PARA ENTREGA ***"** e
  "DELIVERY D1"; relatórios e relatório do dia separam salão × delivery.
  Quantidade de mesas de delivery em Configurações (padrão 10).
- **v3** — botão de **abrir e fechar o bar** (admin, na tela de mesas):
  com o bar fechado não abre mesa nem lança item; ao fechar, gera o
  **relatório do dia** para conferência (tela + impressão), guardado no
  histórico em Relatórios.
- **v2** — gestão completa: login admin/garçom, estoque com baixa
  automática, caixa, relatórios, fornecedores/compras, categorias em
  Configurações (com enviar/não enviar para a cozinha), pagamento
  parcial, transferir/juntar mesas na grade, conferência impressa,
  meia porção e pedido da cozinha em modelo de bobina.
- **v1** — mesas e comandas pelo celular, cadastro de produtos e
  impressão do pedido na cozinha.

## Como atualizar

**Jeito automático (a partir da v19, recomendado):** não precisa fazer
nada. Com a chave **Atualização automática** ligada (padrão, em
**Configurações**, só admin), o sistema verifica se há versão nova ao
iniciar e a cada 6 horas, baixa os arquivos do repositório público
`github.com/Hakanter/bar-comandas` e confere a assinatura (sha256) de
cada um antes de qualquer troca.

- **Bar fechado ou sem mesas abertas:** aplica na hora — backup
  automático em `backups/`, troca só os arquivos do programa (mesas,
  comandas, produtos e estoque preservados; o `bar.db` nunca é
  substituído), reinicia sozinho e a tela recarrega na versão nova,
  com aviso para o admin.
- **Mesas abertas:** a atualização é baixada, validada e fica
  **pendente** (aviso na tela do admin). Ela entra automaticamente
  **ao fechar o bar** ou na próxima inicialização sem mesas abertas —
  nunca no meio da operação nem no fechamento de uma mesa.
- **Sem internet / servidor fora do ar / arquivo adulterado:** nada é
  trocado. O erro fica registrado em Configurações para o admin e o
  sistema tenta de novo no próximo ciclo. Garçom não vê aviso de rede.
- Para conferir na hora, use **Configurações → Atualização automática
  → Verificar agora** (mostra o resultado na tela). Para desligar,
  use a chave no mesmo card; desligada, o sistema não verifica nem
  aplica sozinho (o jeito manual abaixo continua funcionando).

**Jeito manual por .zip (desde a v18, sem descompactar nada):**

1. Baixe o arquivo `.zip` da nova versão (ex.: `bar-comandas-v21.zip`).
2. Entre como **admin** e abra **Configurações → Atualizar sistema**.
3. Escolha o arquivo `.zip` e toque em **Verificar pacote** — confira
   a troca de versão mostrada (ex.: v20 → v21).
4. Toque em **Atualizar agora**, confirme e **aguarde**: o sistema faz
   backup automático, atualiza, reinicia sozinho e a tela recarrega
   já na versão nova. Não feche a tela durante o processo.
5. Se a tela não voltar em ~30 segundos, feche e abra o sistema pelo
   atalho `iniciar-bar.bat` no computador do bar e recarregue a página.

Mesas abertas, comandas, produtos, estoque e vendas são preservados:
a atualização troca só os arquivos do programa, nunca o banco
(`bar.db`). Os backups ficam na pasta `backups/` e dá para restaurar
os arquivos de uma versão anterior em Configurações → Atualizar sistema.

**Jeito manual descompactando (emergência):**

1. Feche o sistema (feche a janela do `iniciar-bar.bat`).
2. Descompacte o `bar-comandas-v21.zip` **por cima** da pasta atual,
   substituindo os arquivos. O zip contém só os 4 arquivos do programa
   (`app.py`, `index.html`, `README.md`, `iniciar-bar.bat`) e **não**
   contém o banco de dados (`bar.db`), então produtos, comandas e
   vendas já registrados são preservados e migrados automaticamente na
   primeira abertura.
3. Inicie de novo com dois cliques em `iniciar-bar.bat`. A partir daí,
   as próximas versões chegam pela atualização automática.

## Publicando uma nova versão (para quem mantém o sistema)

O servidor de atualização é o repositório **público**
`https://github.com/Hakanter/bar-comandas`, com os arquivos individuais
na raiz da branch `main` (sem `.zip` no servidor). O sistema lê sempre
este manifesto estável:

    https://raw.githubusercontent.com/Hakanter/bar-comandas/main/atualizacao.json

Para publicar, por exemplo, a v21:

1. Prepare os 4 arquivos da nova versão (`app.py`, `index.html`,
   `README.md`, `iniciar-bar.bat`) já com a versão nova visível no
   topo, na tela de login e em Configurações (`VERSAO = "20.0"` no
   `app.py`, histórico v1–v21 neste README).
2. Calcule o sha256 de cada arquivo final (no Windows:
   `certutil -hashfile app.py SHA256`; no Linux/macOS:
   `sha256sum app.py index.html README.md iniciar-bar.bat`).
3. Monte o `atualizacao.json` com a versão, as notas e a lista dos 4
   arquivos com URL e sha256 — modelo:

```json
{
  "versao": "20.0",
  "notas": "Resumo curto do que muda nesta versão.",
  "arquivos": [
    {"nome": "app.py", "url": "https://raw.githubusercontent.com/Hakanter/bar-comandas/main/app.py", "sha256": "<hex do app.py>"},
    {"nome": "index.html", "url": "https://raw.githubusercontent.com/Hakanter/bar-comandas/main/index.html", "sha256": "<hex do index.html>"},
    {"nome": "README.md", "url": "https://raw.githubusercontent.com/Hakanter/bar-comandas/main/README.md", "sha256": "<hex do README.md>"},
    {"nome": "iniciar-bar.bat", "url": "https://raw.githubusercontent.com/Hakanter/bar-comandas/main/iniciar-bar.bat", "sha256": "<hex do iniciar-bar.bat>"}
  ]
}
```

4. Envie (commit/push) os 4 arquivos **e** o `atualizacao.json` para a
   branch `main` do repositório. O manifesto só deve apontar para a
   versão nova quando os 4 arquivos já estiverem publicados com os
   sha256 conferindo — se algum sha256 não conferir, os sistemas
   recusam a atualização e continuam na versão atual (nada quebra).
5. Confira abrindo o endereço do manifesto no navegador e, num sistema
   de teste, use **Configurações → Verificar agora**.

Regras que o sistema impõe ao manifesto (não adianta tentar burlar):
só os 4 nomes de arquivo acima; URLs obrigatoriamente `https` em
`raw.githubusercontent.com/Hakanter/bar-comandas/`; sha256 conferindo
arquivo a arquivo; `app.py` compilando e declarando a mesma versão do
manifesto; README citando a versão maior (ex.: `v21`). Versão igual ou
mais antiga que a instalada é ignorada.

## Cardápio Zero Grau Cervejaria (v17)

**Como ativar no banco atual:** entre como admin, abra a tela
**Produtos** e toque em **Importar cardápio Zero Grau** (card no
topo da tela). Confira o resumo (criados × atualizados) — pronto.
Pode rodar de novo quando quiser para reaplicar preços do cardápio:
não duplica, não apaga produto manual e não mexe no estoque. Em
instalação nova, o cardápio já vem cadastrado.

Itens cadastrados, na ordem do cardápio:

- **Porções** (enviam para a cozinha; meia porção permitida):
  Almôndega R$ 40,00 · Batata Especial R$ 40,00 · Batata Simples
  R$ 30,00 · Bolinho de Milho R$ 35,00 · Conserva Cenoura R$ 15,00 ·
  Caldo de Frango R$ 15,00 · Croquetes R$ 35,00 · Coxinha da Asa
  R$ 35,00 · Calabresa Com Mandioca R$ 30,00 · Carne Alcatra ou
  Contra R$ 80,00 · Filé de Tilápia R$ 70,00 · Frango Frito
  R$ 35,00 · Filezinho Sassame R$ 40,00 · Quibe R$ 40,00 · Salada
  Repolho e Tomate R$ 25,00.
- **Bebidas**: Água Com Gás R$ 5,00 · Água Sem Gás R$ 4,00 · Coca
  Cola Lata R$ 6,00 · Coca Cola Zero Lata R$ 6,00 · Coca Cola 1Lt.
  R$ 10,00 · Coca Cola 2Lt. R$ 15,00 · Energético Pequeno R$ 10,00 ·
  Energético Grande R$ 13,00 · Guaraná Lata R$ 5,00 · Guaraná 1Lt.
  R$ 8,00 · H2oh Limoneto R$ 9,00 · Sukita R$ 5,00 · Suco Uva
  R$ 8,00 · Suco Pêssego R$ 8,00 · Suco Laranja R$ 12,00.
- **Long Neck 330ml**: Heineken, Heineken Zero, Corona, Corona
  Zero, Amstel Ultra, Michelob e Budweiser — R$ 10,00 cada
  (cadastradas como "Heineken Long Neck 330ml" etc.).
- **Cerveja 600ml**: Heineken R$ 15,00 · Corona R$ 15,00 · Original
  R$ 12,00 · Antarctica R$ 10,00 · Skol R$ 10,00 · Amstel R$ 10,00
  (cadastradas como "Heineken 600ml" etc.).
- **Cerveja Lata**: Original, Antarctica e Skol — R$ 5,00 cada
  (cadastradas como "Original Lata" etc.).
- **Outros**: Ice Cabaré R$ 10,00 · Ice 51 R$ 10,00 · Vinho
  (garrafa) R$ 40,00.

Depois de importar, lance a contagem inicial de estoque dos itens
que controla (tela **Estoque**) — os itens novos entram com estoque
zero.

## Como rodar

- Windows: dois cliques em `iniciar-bar.bat`. Se o Firewall perguntar,
  permita em rede privada.
- Manual: `python app.py` nesta pasta.
- No computador: http://localhost:8080
- Nos celulares (mesmo Wi-Fi): `http://IP-DO-COMPUTADOR:8080`
  (no Windows, descubra o IP com `ipconfig`, campo IPv4; fixe o IP no
  roteador para o endereço não mudar).

Os dados ficam em `bar.db`, nesta pasta. O sistema salva backup automático
diário em `backups/bar-AAAA-MM-DD.db`. Copie a pasta `backups` para um
pendrive ou nuvem de vez em quando.

## Login e perfis

Na primeira execução é criado o administrador padrão:

    Usuário: admin
    Senha:   admin123

**Troque essa senha** em **Cadastros → Cadastro de Usuários** logo no primeiro acesso, e crie
um usuário para cada garçom.

- **Administrador**: acesso a todas as telas.
- **Garçom**: só Mesas e Comandas. O bloqueio é feito no servidor, não só
  na tela — garçom não acessa estoque, caixa, relatórios nem cadastros.

A comanda registra automaticamente o garçom logado que abriu a mesa.

## Abrir e fechar o bar (v3)

Na tela de mesas, o administrador vê o botão **Abrir o bar** /
**Fechar o bar** e o estado atual (aberto/fechado) fica visível para
todos. Garçom não abre nem fecha o bar.

- **Bar fechado**: não dá para abrir novas mesas nem lançar itens (o
  sistema avisa "Bar fechado"); consultas e telas de gestão continuam
  acessíveis ao admin, e comandas que ficaram abertas podem ser
  conferidas/fechadas.
- **Ao abrir**: a operação é liberada e fica registrado quem abriu e a
  que horas.
- **Ao fechar**: se ainda houver mesas abertas, o sistema avisa quais
  são e pede confirmação (não fecha as mesas sozinho). Confirmando,
  gera o **relatório do dia** para conferência: abertura/fechamento,
  total vendido, comandas fechadas, ticket médio, total recebido
  (parciais + fechamentos, sem duplicar), produtos mais vendidos,
  vendas por garçom, caixa do dia (fundo, sangrias, suprimentos,
  esperado × contagem), mesas que ficaram abertas e itens com estoque
  baixo. Junto sai o **relatório de estoque do dia** (saldo inicial na
  abertura, entradas, saídas por venda, ajustes e saldo final por
  produto, com alertas e valor em estoque pelo custo). Os relatórios
  aparecem na tela e são impressos juntos (impressora térmica de rede,
  se configurada; senão, tela de impressão do navegador). Cada
  fechamento fica guardado em **Relatórios → Fechamentos do bar** para
  ver e reimprimir depois — completo ou só o estoque.

Na primeira abertura após atualizar para a v3, o bar começa **fechado**:
toque em **Abrir o bar** para começar o dia.

## Telas

- **Mesas / Comanda**: grade de mesas do salão (verde livre, vermelha
  ocupada) e, abaixo, a seção **Delivery** com mesas D1, D2... em cor
  diferente (azul livre, laranja ocupada) para pedidos de entrega. A
  comanda de delivery funciona igual à do salão e tem campos de nome e
  telefone do cliente e endereço/observação da entrega (aparecem na
  conferência). Todo pedido de mesa delivery sai na cozinha com o
  informativo **"*** DELIVERY — PARA ENTREGA ***"** e "DELIVERY D1" no
  lugar de "MESA 1", com os dados do cliente quando preenchidos.
  Transferir/juntar só dentro do mesmo tipo (salão com salão, delivery
  com delivery). Relatórios e o relatório do dia mostram salão ×
  delivery separados.
  lançar itens tocando nos produtos: ao confirmar a seleção, os itens
  entram na comanda e os de categorias que enviam já vão para a
  cozinha automaticamente (só os recém-lançados); o botão **Enviar
  pendentes para a cozinha** fica para reenvio se a impressora falhar
  ou para correções — e fica **cinza/indisponível** quando não há
  nenhum item pendente (v13). O fechamento usa direto a **taxa de serviço padrão** das
  Configurações (não pergunta taxa nem desconto) e a **forma de
  pagamento não é perguntada** — o controle por forma (Pix, cartão etc.)
  é feito pelo relatório da maquininha; aqui só entram os valores.
  Dá para registrar **pagamento parcial** (só o valor)
  sem fechar a mesa: a comanda mostra total, já pago e saldo, e o
  fechamento cobra só o saldo restante. Pagamentos parciais entram no
  caixa e nos relatórios como "Recebido (maquininha/outros)" no dia em
  que foram feitos, sem duplicar no fechamento; a baixa de estoque continua só no
  fechamento. O botão **Imprimir conferência** gera a pré-conta para o
  cliente conferir antes de pagar (itens, taxa, pagamentos já feitos e
  saldo; não é documento fiscal e não fecha a mesa): imprime na
  impressora térmica de rede configurada ou, sem impressora, abre a tela
  de impressão do navegador. **Ao fechar a conta**, o sistema **não
  imprime nada** (a impressão para o cliente é feita antes, pelo botão de
  conferência): só volta para a grade de mesas com um aviso curto de
  confirmação. Desde a v7, **fechar exige a conferência impressa e
  atualizada** (alteração depois da impressão pede nova conferência) e
  uma **confirmação** com o saldo a cobrar antes de fechar. Na
  **tela principal de mesas** ficam os botões **Transferir mesa** e
  **Juntar mesas**, em dois toques sem abrir a comanda: toque no botão,
  toque na mesa ocupada de origem e depois na mesa de destino (livre
  para transferir — a origem fica livre; ocupada para juntar), com
  instrução na tela e botão Cancelar. Ao **juntar duas mesas ocupadas**,
  itens e pagamentos parciais viram uma conta só e as mesas ficam
  **marcadas como juntas na grade** (mesa principal com o saldo único e a
  outra como "juntada com a mesa X", em roxo) até fechar/cancelar, quando
  todas ficam livres. Clicar numa mesa juntada abre a comanda principal.
- **Cadastros → Cadastro de Produtos** (admin): cadastro do cardápio — no topo, o botão
  **Importar cardápio Zero Grau** (v17, ver seção acima); cadastro com
  nome, preço de venda, categoria, opção **"Permitido meia porção"** e
  ativar/desativar ao editar. Saldo, custo e estoque mínimo **não**
  ficam aqui: são da tela **Estoque** (produto novo nasce ativo, com
  saldo zero, e a contagem inicial é lançada lá). Nos produtos com meia
  porção permitida, ao lançar na comanda a inteira fica na seção da
  categoria junto com os outros produtos (toque direto) e só as meias
  ficam separadas, na seção **Meia porção** logo abaixo —
  meia só combinando duas metades (ex.: meia batata + meia carne, preço =
  soma das duas meias), como um item só na comanda e na conferência,
  destacado no pedido da cozinha (ex.: "1x MEIA BATATA SIMPLES + MEIA
  CARNE") e com baixa de **0,5 unidade de cada metade** no estoque ao
  fechar a mesa. Produtos sem a opção lançam direto, como antes. A **categoria é escolhida numa lista suspensa** com as
  categorias cadastradas no card **Categorias de produtos**, nesta
  mesma tela — ali dá para cadastrar, renomear (os produtos da categoria
  acompanham) e excluir categorias, e marcar cada categoria como
  **"Enviar para a cozinha"** ou **"Não enviar para a cozinha"**: só os
  itens de categorias que enviam entram no pedido da cozinha (ex.:
  bebidas normalmente não vão) e contam como pendentes; os demais
  aparecem na comanda como "não vai p/ cozinha". Categorias existentes
  entram como "enviar" até o admin mudar. Categoria com produtos não pode ser
  excluída: primeiro mude a categoria desses produtos. As categorias que
  já estavam nos produtos entram no cadastro automaticamente na
  atualização.
- **Estoque** (admin): só quantidade — resumo no topo (itens, alertas e
  valor em estoque pelo custo), busca por nome, filtro por categoria e
  por situação (baixo/zerado/negativo), ordenação por nome, menor saldo
  ou mais vendidos (30 dias), selo de situação em cada item, saldo,
  custo e mínimo visíveis, **entrada/ajuste rápidos** na própria lista
  (campo Qtd + botão), edição de **custo/mínimo/controla estoque** por
  item (botão Salvar custo/mínimo) e histórico de movimentações por
  produto, além das movimentações recentes. Preço e categoria não são
  editados aqui: são de **Cadastros → Cadastro de Produtos**. Alerta de estoque também aparece como ícone no menu. **Ao
  fechar/pagar uma comanda, os produtos vendidos dão baixa automática
  no estoque.**
- **Caixa** (admin): abertura com fundo de troco, sangria, suprimento e
  fechamento com conferência pelo **total recebido** (fundo + total
  recebido + suprimentos − sangrias) comparado com a contagem; a quebra
  por forma de pagamento é pelo relatório da maquininha.
- **Relatórios** (admin): vendas por período (total recebido), por
  garçom, produtos mais vendidos, ticket médio e comandas fechadas.
- **Cadastros** (admin): tela única com quatro botões —
  **Cadastro de Produtos** (cardápio, categorias e importar cardápio
  Zero Grau), **Cadastro de Compras** (registro de compras, que dão
  entrada automática no estoque e atualizam o custo),
  **Cadastro de Fornecedores** (cadastrar/editar/ativar fornecedores)
  e **Cadastro de Usuários** (criar/editar/desativar garçons e admins,
  trocar senhas). Cada botão ajusta a tela para aquele cadastro, com
  manutenção dos itens já cadastrados.
- **Configurações** (admin): exclusiva para configurações do sistema —
  nome do
  bar, número de mesas do salão e de delivery, taxa de serviço padrão e IP/porta da impressora
  da cozinha (salvos no banco, sem precisar de variável de ambiente);
  card **Atualização automática** (v19: versão instalada, última
  verificação/resultado, **Verificar agora** e chave liga/desliga) e
  card **Atualizar sistema** (manual por `.zip`, backups e histórico).

## Impressora da cozinha

Configure o IP na tela **Configurações** (impressora térmica de rede,
ESC/POS, porta 9100). O pedido sai no modelo de bobina: nome do bar e
"Cozinha" centralizados, no mesmo tamanho, **MESA** em negrito (mesas
juntas mostram "MESAS 6 + 7"; no delivery, "*** DELIVERY ***",
"*** PARA ENTREGA ***" e "DELIVERY D1" no mesmo tamanho) e itens em
maiúsculas, grandes e espaçados, entre separadores. Sem IP, o pedido abre na tela de impressão do navegador de
quem enviou, com o mesmo visual. Se o IP estiver configurado e a impressora não
responder (desligada, sem papel, fora da rede), o pedido **continua
pendente** e o garçom é avisado — nada se perde.

## Proteções

- Comanda fechada/paga não pode ser cancelada nem receber itens, mesmo de
  uma tela desatualizada no celular.
- Total nunca fica negativo (desconto/taxa são limitados).
- Senhas guardadas com hash (pbkdf2), nunca em texto puro.
- Backup diário automático; banco fora do zip de atualização.
- Auto-atualização (v19) só baixa do repositório oficial, confere o
  sha256 de cada arquivo e só aplica com o bar fechado ou sem mesas
  abertas; qualquer falha mantém a versão atual intacta.

## Variáveis de ambiente (opcionais, valor inicial)

    PORT=8080   MESAS=50   MESAS_DELIVERY=10   TAXA_SERVICO=10
    IMPRESSORA_IP=192.168.0.50   IMPRESSORA_PORTA=9100

Depois da primeira abertura, mesas/taxa/impressora são controlados pela
tela Configurações.

Uso de teste/suporte: `BAR_ATUALIZACAO_URL` sobrescreve o endereço do
manifesto de atualização (padrão: o `atualizacao.json` do repositório
oficial). Com a sobrescrita, os arquivos do manifesto só são aceitos da
mesma origem/pasta do manifesto — serve para testar uma versão nova
numa réplica local antes de publicar. No uso normal, **não** defina
essa variável.
