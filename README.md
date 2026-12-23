# Sistema de Gestão do Bar — v2.60

Sistema local completo para o bar: mesas e comandas pelo celular dos
garçons, estoque com baixa automática, caixa, relatórios, fornecedores e
usuários com login. Roda no computador do bar, sem instalar bibliotecas:
só o Python 3 (python.org para Windows; marque "Add python.exe to PATH"
ao instalar). A operação do dia a dia não precisa de internet; a
internet só é usada, se houver, para a **atualização automática** (v19).

**Esta é a versão atual (v2.60) e substitui todas as anteriores.**
A versão aparece no topo do sistema (ao lado do nome do bar), na tela de
login e em Configurações.

## Histórico de versões

- **v2.60** — data impressa do fechamento = dia da abertura; painel Salão/Delivery e prontos pelo dia de faturamento.

- **v2.59** — data do fechamento = dia da abertura (fechar após meia-noite conta no dia anterior).

- **v2.59** — não limpa a área de impressão após imprimir (Safari lia vazio na 2ª).

- **v2.59** — texto preto forçado na impressão pelo navegador (branco no branco a partir da 2ª).

- **v2.59** — fundo branco na impressão pelo navegador (sem a camada preta do tema escuro).

- **v2.59** — impressão pelo navegador sem página em branco extra (esconde o resto da tela de verdade, não só invisível).

- **v2.54** — auditoria completa (noite de 22/12): item novo herda a estação da categoria (antes nascia sem imprimir), excluir impressora limpa o destino dos itens, coluna Estação do Cardápio visível no celular, históricos de fechamentos/caixa sem corte em 30/60 nos relatórios de período longo, inventário vazio fora do relatório, código morto removido.

- **v2.53** — rosa para conta pedida, vermelho escuro para mesas juntas.

- **v2.53** — conta solicitada em laranja bem clarinho, destacando do amarelo.

- **v2.53** — correção urgente de sintaxe da v2.50.

- **v2.53** — mesas por cor com legenda: verde livre, vermelha ocupada, laranja conta solicitada, rosa juntas, amarela aberta sem pedido, roxa sem lançamento há 15+ min; cards enxutos (número, valor, garçom).

- **v2.49** — lateral na Produção com o somatório dos itens pedidos; coluna Fundo de troco no fechamento de caixa.

- **v2.48** — correções do lote: Produção separa por lote, cronômetro volta a contar e botão Entregue do painel inicial funciona por ticket.

- **v2.47** — lote por lançamento: pedidos separados nunca juntam na Produção, mesmo no mesmo minuto.

- **v2.46** — Produção não agrupa pedidos da mesma mesa feitos em momentos separados: cada lançamento vira um ticket, com Pronto/Entregue só dele.

- **v2.45** — no perfil admin o cabeçalho não fica mais congelado ao rolar (garçom continua com cabeçalho fixo).

- **v2.44** — Inventários filtrados pelo período e exportáveis para Excel; Fechamentos de caixa em colunas: entradas (vendas + suprimentos), saídas (sangrias), esperado, fechamento (contado) e diferença.

- **v2.43** — Fechamentos de caixa separados por dia e recolhidos, igual Movimentações de estoque.

- **v2.42** — correção: sangria dava "erro interno" (conferência do esperado chamava função inexistente).

- **v2.42** — botão Inventário no topo direito do card Estoque; no modo inventário só aparecem itens que controlam estoque.

- **v2.40** — Inventários separados por dia igual Movimentações; todos os dias começam recolhidos nos dois relatórios.

- **v2.39** — **Inventário** no Estoque: botão abre campo de contagem em cada item controlado com **OK** (ajusta o saldo e trava o item; vira **Ajustar** para corrigir). Relatório **Inventários** em Relatórios → ESTOQUE compara sistema × contado com a diferença.

- **v2.38** — Cancelar do Adicionar item fecha o formulário de verdade.

- **v2.38** — botão **Cancelar** no formulário Adicionar item do Cardápio.

- **v2.36** — Exportar para Excel dos Fechamentos de caixa funcionando; **impressora por item** no Cardápio (coluna Estação muda só aquele item, não a categoria inteira; itens já lançados mantêm o destino da hora do lançamento).

- **v2.35** — fechamentos de caixa saíram da tela Caixa e foram para **Relatórios → FECHAMENTOS → Fechamentos de caixa**, filtrados pelo período.

- **v2.34** — números dos cards do Estoque em branco (estavam pretos sobre fundo escuro).

- **v2.33** — sugestões 1, 4 e 6: **observação por item** no lançamento (sai impressa no destino), **conferência da maquininha** ao fechar o bar (informa o total, sistema aponta a diferença e grava no relatório do dia), **Fechamentos diários filtrados pelo período** e **sangria maior que o esperado pede confirmação**.

- **v2.32** — correção: tela de Relatórios não abria (erro no cálculo do relatório Custo do estoque derrubava a tela inteira).

- **v2.31** — Cadastros no mesmo padrão de Relatórios/Cardápio: menu à esquerda (Usuários, Impressoras) e formulário ao lado. Correção do campo validade no servidor.

- **v2.30** — cards no topo do Estoque: **Estoque acabando**, **Sem estoque** e **Vence em 3 dias** (toque filtra a lista). Item ganhou campo **Validade** opcional no detalhe do estoque, que alimenta o card de vencimento.

- **v2.29** — rótulos dos gráficos do painel com fundo escuro atrás do número, para ler mesmo quando o valor cai em cima da linha.

- **v2.28** — novo relatório **Custo do estoque** em Relatórios → ESTOQUE: item, categoria, quantidade em estoque, custo unitário e valor, com o valor total do estoque (item sem custo cadastrado aparece marcado).

- **v2.27** — **dia de faturamento = abertura → fechamento do bar**: abriu 21/12 às 18h e fechou 22/12 à 1h, tudo (faturamento, comandas, itens, categorias, horários, movimentações de estoque e cards do painel) conta para 21/12 nos relatórios. Fora de sessão (dados antigos), vale a data do calendário.

- **v2.26** — auditoria noturna completa (menus, botões, relatórios, cards, celular/computador): períodos dos Relatórios agora usam a **data local** (antes, depois das 21h, "Hoje" mostrava o dia seguinte vazio); **Exportar para Excel** funciona também em Fechamentos diários e Movimentações de estoque; tabela do Cardápio e dos Relatórios não estouram a largura do celular; nome do bar vazio é recusado nas Configurações; nomes com apóstrofo não quebram botões; textos antigos corrigidos e código morto removido.

- **v2.25** — correção: expandir/recolher os dias no relatório de Movimentações de estoque não respondia (apontava para a antiga tela Estoque); agora alterna normalmente.

- **v2.24** — **Movimentações de estoque** saíram da tela Estoque e viraram categoria **ESTOQUE** nos Relatórios, com o mesmo agrupamento por dia e filtro de período dos outros relatórios.

- **v2.23** — correção: filtrar por datas nos Relatórios travava a tela (período personalizado gerava data inválida); agora busca normalmente.

- **v2.22** — novo relatório **Horário de pico na cozinha** (pedidos e itens enviados para a Cozinha por hora), logo abaixo de Horários de pico.

- **v2.21** — Relatórios sem botão de imprimir (fica só **Exportar para Excel (CSV)**); visualização do fechamento ganhou **✕ Fechar visualização**; "Relatórios diários" virou **Fechamentos diários**.

- **v2.20** — fechamentos do bar viraram categoria própria no menu de Relatórios (**FECHAMENTOS → Relatórios diários**), com todos os relatórios do dia dentro dela; saiu o card solto embaixo.

- **v2.19** — **correção urgente da v2.18**: a troca da tela de Relatórios removeu por engano o Cadastro de Usuários e a visualização de fechamentos, o que quebrava a tela após o login; restaurados. Versão no login não fica mais presa num número antigo.

- **v2.18** — **Relatórios no layout do Cardápio**: menu à esquerda (Vendas diárias, Todas as contas, Vendas por item, Vendas por categoria, Itens populares, Itens com pouca saída, Horários de pico, Vendas por funcionário), períodos rápidos (hoje, ontem, 7/30/90 dias, mês, ano, tudo) ou datas livres, tabela do relatório escolhido, **Imprimir** e **exportar CSV** (abre no Excel). Fechamentos do bar continuam abaixo.

- **v2.17** — republicação da v2.16 com o manifesto de atualização corrigido (assinatura do README digitada errada na v2.16 fazia o sistema recusar a atualização).

- **v2.16** — **Cancelar comanda só para o admin** (botão some para o garçom e o servidor recusa): mesa aberta no número errado o garçom resolve com **Transferir mesa**; abertura por engano, pede ao admin para cancelar.

- **v2.15** — botão **Cancelar comanda** movido para o **início da tela da mesa, acima dos itens lançados**, longe do Fechar conta, para evitar toque errado.

- **v2.14** — seção **Lançar item recolhível** na comanda, **recolhida por padrão** ao abrir a mesa; toque no título abre/fecha.

- **v2.13** — **"Cliente pediu a conta" só disponível com algo lançado** na comanda; sem itens fica cinza com o motivo no botão (servidor também recusa).

- **v2.12** — **"Cliente pediu a conta" já imprime a conferência** e marca a mesa; o botão de impressão vira **Reimprimir conferência**, disponível só depois de marcar a conta pedida (antes fica cinza, com o motivo no botão). A marca fica até desmarcar ou fechar a mesa.

- **v2.11** — **status "conta pedida"**: botão **🧾 Cliente pediu a conta** na comanda; a mesa fica **laranja na grade** com "🧾 conta pedida há X min" e entra na contagem do painel inicial. Imprimir a conferência atende o pedido e limpa a marca; tocar de novo desmarca.

- **v2.10** — card **Equipe ativa** mostra só os **usuários logados agora** (atividade nos últimos 15 minutos), com os nomes, em vez dos cadastrados.

- **v2.9** — fila de produção (painel e tela Produção) e pedidos recentes mostram **"🪑 Mesa 1"** / **"🛵 Delivery D1"** por extenso, não só o ícone.

- **v2.8** — **cabeçalho de navegação em todas as telas** (Início, Mesas em destaque, Produção, Cardápio, Estoque, Caixa, Relatórios, Cadastros, Config), com a tela atual destacada; saiu o "Novo pedido" duplicado com Mesas e o botão de voltar da v2.7.

- **v2.7** — **sem menu lateral**: as opções ficam só na tela inicial, uma ao lado da outra (Novo pedido, Mesas, Produção, Cardápio, Estoque, Caixa, Relatórios, Cadastros, Config); dentro dos menus, o botão **🏠 Início** no topo volta para a tela inicial (garçom: 🪑 Mesas). Números dos gráficos de 14 dias sem cortar nas bordas.

- **v2.6** — **ordenar categorias no Cardápio**: no modo **↕ Ordenar**, cada categoria do card da esquerda ganha ⬆️⬇️ (com a posição numerada) além das setas dos itens. A ordem definida no Cardápio — categorias e itens — é a mesma que aparece no **lançamento da comanda**.

- **v2.5** — **gestão de categorias toda no topo do Cardápio**: removida a seção "Categorias de produtos" de baixo; **Adicionar categoria** pede o nome ali mesmo, cada categoria tem **✏️ para editar o nome** (e 🗑️ para excluir, exceto Todos os itens/Pausados) no próprio card da esquerda, e a **impressora da categoria se escolhe na coluna Estação** da tabela.

- **v2.4** — **tela Cardápio** (🍽️ na barra lateral, no lugar do Cadastro de Produtos): categorias à esquerda com contagem (Todos/Pausados/cada categoria), tabela Item · Categoria · Estação (destino de impressão) · Preço, **Pausar vendas** (= acabou hoje), editar e excluir por item, **+ Adicionar item**, **% Alterar todos os preços** (reajuste percentual de tudo ou da categoria filtrada) e ordenar sequência. **Cadastros fica só com Usuários e Impressoras**; Cadastro de Fornecedores e de Compras foram removidos (entrada de estoque continua manual na tela Estoque).

- **v2.3** — **painel aproveitando a tela** (largura maior no computador), **fila de produção no painel inicial** listando os pedidos enviados por destino com itens e há quantos minutos foram enviados, botão **Entregue** para dar baixa (sai da fila e da tela de Produção) e **datas de todos os dias** nos gráficos de 14 dias, com o valor em cada ponto.

- **v2.2** — **parte de baixo do painel inicial** (como na referência): gráficos de **Receita — últimos 14 dias** e **Comandas — últimos 14 dias** (no lugar do custo de desperdício, que não controlamos) e listas de **Mesas** (disponível/ocupada/pagamento pendente), **Fila de produção** (aguardando/prontos hoje/aguardando impressão), **Pedidos recentes** do dia e **Canais de pedido** (salão × delivery de hoje), com atalhos para as telas.

- **v2.1** — **tela de Produção por destino** (👨‍🍳 na barra lateral, admin e garçom): fila dos pedidos lançados agrupada por mesa e destino (Cozinha/Bar/Churrascaria...), filtro por destino, tempo de espera com borda verde → âmbar (10 min) → vermelha (20 min), aviso se o item ainda não imprimiu, atualização automática a cada 15 s e botão **✅ Pronto** que tira o ticket da fila e marca "✅ pronto" no item da comanda para o garçom ver.

- **v2.0** — **painel inicial e navegação lateral** (inspirado em sistema de referência que o Felipe viu): admin abre no **Início** com saudação, data, atalhos (+ Novo pedido, Mesas, Estoque, Caixa, Relatórios) e cards do dia — faturamento de hoje, comandas de hoje, mesas ocupadas, fila de impressão, pagamentos pendentes (com valor em aberto), itens com estoque baixo e equipe ativa; tocar num card vai para a tela dele. A navegação vira **barra lateral fixa de ícones** (Início, Mesas, Estoque, Caixa, Relatórios, Cadastros, Config); garçom continua abrindo nas Mesas e só vê Mesas na lateral.

- **v1.52** — **admin principal não pode ser excluído**: na folha do usuário `admin`, o botão Excluir fica cinza com o motivo, e o servidor recusa a exclusão dele em qualquer caso.

- **v1.51** — **usuários igual aos produtos**: lista enxuta (nome, login e perfil), toque no usuário abre a folha de detalhe com **Editar usuário** (preenche o formulário no topo: nome, perfil e nova senha opcional; login não muda) e **Excluir usuário**. Substitui o desenho da v1.50.

- **v1.50** — **usuários editados igual às categorias**: cada usuário vira uma linha com seletor de perfil (Garçom/Administrador, salva na hora), **Renomear**, **Senha** e **✕ excluir** — sem a sequência de perguntas de antes. **Excluir substitui desativar**: o login deixa de existir e as sessões caem na hora (histórico das comandas continua). Não dá para excluir o próprio usuário nem o único administrador.

- **v1.49** — **opção de importar cardápio retirada**: o card "Cardápio Zero Grau Cervejaria" e o botão de importar saíram de Cadastros → Produtos (não será usado). O cardápio continua semeado automaticamente numa instalação limpa, com os 49 itens e preços.

- **v1.48** — barra de teste sem cobrir o cabeçalho: o cabeçalho fixo desce a altura da barra vermelha, então nome do bar, usuário e Sair ficam visíveis ao rolar.

- **v1.47** — **barra "Ambiente de Teste"**: faixa vermelha fixa no topo de todas as telas (inclusive login) identificando este sistema como o ambiente de desenvolvimento/teste. A futura produção v1.0, em computador separado no bar, não terá a barra.

- **v1.46** — **impressora da conferência nas Configurações**: em Configurações, "Impressora da conferência (pré-conta do cliente)" escolhe em qual impressora do cadastro a conferência imprime; sem escolha, sai na principal (caixa), como antes. O relatório do fechamento continua na principal. Excluir a impressora escolhida volta a conferência para a principal.

- **v1.45** — **impressoras por categoria**: novo **Cadastros → Cadastro de Impressoras** (cadastrar/editar/excluir, nome do local + IP/porta, testar, marcar a principal do caixa) e, em **Categorias de produtos**, cada categoria escolhe **não imprimir** ou **imprimir em** uma impressora — ex.: Porções na Cozinha, Bebidas no Bar, Espetinhos na Churrascaria. O pedido sai agrupado por destino, com o nome do local no topo; impressora que não responde deixa só os itens dela pendentes. A impressora única anterior vira a "Cozinha" principal (conferência e relatório do dia) e as categorias que enviavam para a cozinha já apontam para ela: nada muda até o admin cadastrar outros pontos. Excluir uma impressora: categorias dela passam a não imprimir e pendentes vão para a principal. Reimportar o cardápio não apaga o destino configurado.

- **v1.44** — **conferência e fechamento desativados sem itens**: com nada lançado na mesa, os botões "Imprimir conferência" e "Fechar conta" ficam cinza e sem função (o servidor também recusa); liberam assim que um item é lançado. Mesa vazia se encerra pelo Cancelar comanda.

- **v1.43** — **cancelar desativado com pagamento parcial**: havendo qualquer pagamento parcial na comanda, o botão "Cancelar comanda" fica cinza e sem função (o servidor já recusava o cancelamento; agora a tela mostra isso antes do toque). Para cancelar, estorne os pagamentos primeiro (admin).

- **v1.42** — **saldo zerado pergunta se fecha a mesa**: quando um pagamento parcial, por item ou parte da divisão zera o saldo, o sistema pergunta "Saldo zerado! Deseja fechar a mesa agora?" e, no sim, segue o fechamento normal (conferência impressa e confirmação). No não, a mesa continua aberta.

- **v1.41** — **pagamento parcial desativado com saldo zerado**: o botão "Registrar pagamento parcial" e o campo de valor ficam cinza e sem função quando o saldo é R$ 0,00, igual ao Pagar por item e ao Dividir conta.

- **v1.40** — **dividir item sem listar as partes**: o painel Dividir do Pagar por item não mostra mais a lista com o valor de cada parte (poluía a tela com muitas pessoas); o valor a selecionar continua no botão verde.

- **v1.39** — **sem zoom na página**: tocar rápido nos botões não aplica mais zoom (double-tap) e a pinça também fica bloqueada; rolagem continua normal. Campos já tinham fonte de 16px, que evita o zoom automático ao focar no iPhone.

- **v1.38** — **comanda abre no começo**: ao abrir uma mesa, a tela vai para o topo da comanda, sem herdar a rolagem da grade de mesas (que deixava a tela no meio do menu de lançar itens).

- **v1.37** — **ordenar a sequência de lançamento**: em Cadastros → Produtos, o botão "↕ Ordenar sequência de lançamento" abre o modo de ordenação com setas ↑/↓ nas categorias e nos produtos dentro de cada categoria; a ordem definida é a que aparece ao lançar itens nas mesas (e no Estoque). Produto/categoria novos entram no fim da sua lista; trocar um produto de categoria o coloca no fim da nova. Reimportar o cardápio Zero Grau volta à ordem do cardápio.

- **v1.36** — **estornar pagamento**: cada pagamento na seção Pagamento tem botão Estornar (só admin, comanda aberta, com confirmação); apaga o registro, o saldo volta e, se foi por item, os itens voltam ao estado de antes (pago/divisão). Conferência impressa fica desatualizada e pede reimpressão antes de fechar.

- **v1.35** — **dividir item usa a quantidade já selecionada**: botão Dividir só libera com 1 ou mais unidades selecionadas no item, e o painel não tem mais o passo Unidades (só Pessoas e Partes agora).

- **v1.34** — **Pagar por item compacto no celular**: sem parágrafo de instruções, cabeçalho só com título e saldo, itens em linhas enxutas com −/+ menores, painel Dividir com rótulo à esquerda e −/+ à direita em linhas curtas, sem total duplicado e rodapé enxuto. Sem mudança de função nem de valores.

- **v1.33** — **tela de lançar itens sem o texto de instruções**: removido o parágrafo explicativo abaixo de "Lançar item" na comanda; as categorias aparecem direto, sem rolagem extra. Sem mudança de função nem de valores.

- **v1.32** — **Cadastro de Produtos legível no celular**: a lista
  "Produtos do cardápio" espremia o nome do produto numa coluna
  estreita, quebrando palavra por palavra, porque preço e botões
  ocupavam a linha. Agora segue o padrão limpo do Estoque: seções
  por categoria expansíveis na ordem do cardápio (cabeçalho com
  quantidade de itens e selo de atenção para inativo/acabou hoje),
  busca por nome abrindo as seções com resultado, linha enxuta com
  nome, meia porção e preço, e detalhe em folha ao tocar no produto
  com Editar, Acabou hoje/Voltou, ativar/desativar e excluir.
  Importar cardápio e cadastro de categorias continuam na mesma
  tela; na lista de categorias os botões quebram para a linha de
  baixo sem espremer o nome. Sem mudança de função nem de valores.

- **v1.31** — **tela de Relatórios dimensionada para o celular**:
  os campos De/Até e o botão Buscar estouravam a largura e
  forçavam rolagem horizontal. Agora De e Até ficam lado a lado
  ocupando a largura disponível e o Buscar vai em largura total
  abaixo no celular (no computador continua tudo numa linha);
  linhas de resumo, garçom e produtos mantêm o valor alinhado
  sem cortar nomes longos. Mesmo ajuste de encolhimento aplicado
  aos campos lado a lado das outras telas. Sem mudança de
  função nem de valores.

- **v1.30** — **botão "Dividir conta" na seção Pagamento**: saiu da
  seção Fechamento de mesa e ficou junto de Registrar pagamento
  parcial e Pagar por item, onde o garçom já está na hora de
  receber. O painel é o mesmo (2 a 20 pessoas sobre o saldo,
  centavos exatos, receber parte a parte); o Fechamento ficou só
  com conferência, fechar conta e cancelar comanda.

- **v1.29** — **correção visual da folha "Pagar por item"**: no
  celular, selecionar um item e rolar fazia os cartões pularem e
  parecerem duplicados/sobrepostos. Causa: cada toque redesenhava a
  folha inteira e resetava a rolagem interna, e a página atrás
  rolava junto (a folha não travava o fundo). Agora a folha tem
  cabeçalho e rodapé fixos (total e botão Receber sempre visíveis),
  só a lista de itens rola, a posição da rolagem é preservada a cada
  toque e o fundo fica travado enquanto a folha está aberta — mesmo
  padrão aplicado às folhas de meia+meia e do detalhe do Estoque.
  Sem mudança de função nem de valores.

- **v1.28** — **pagamento parcial por item**: na seção Pagamento, o
  botão **"🧾 Pagar por item"** abre uma folha com todos os itens da
  comanda; o garçom seleciona quantas unidades de cada item o cliente
  paga agora (meia+meia conta como um item só) e confirma — registra
  pagamento parcial comum, sem perguntar forma de pagamento, e marca
  os itens como pagos para não cobrar de novo. O botão **"👥 Dividir"**
  de cada item divide o valor (ex.: uma porção) entre 2 a 20 pessoas
  em centavos exatos e permite pagar só uma parte agora, com o
  restante do item em aberto para os outros pagarem depois (o plano
  da divisão fica guardado no item). Os valores já incluem a taxa de
  serviço proporcional de cada item, então pagando tudo por item o
  saldo fecha exatamente. Vale para salão e delivery; a conferência
  continua refletindo total/pago/saldo e o pagamento por item a
  desatualiza como qualquer parcial. O **Dividir conta** por pessoas
  continua existindo (desde a v1.30, também na seção Pagamento).

- **v1.27** — **renumeração das versões** (pedido do Felipe): a
  antiga v26 passou a ser a **1.26** e as próximas são 1.28, 1.29,
  ...; só uma atualização grande vira **2.0** (decisão do Felipe).
  Sem função nova: só a numeração e o comparador de versões por
  componentes (1.27 < 1.28 < ... < 1.99 < 2.0). **A transição da
  v26 para a v1.27 é manual uma única vez** (ver "Como atualizar"):
  o atualizador antigo comparava 1.27 como menor que 26.0 e não
  aplicava sozinho. Da v1.27 em diante, a atualização automática
  volta a funcionar normalmente.

- **v1.26** (lançada como v26) — **mensagem de sistema atualizado dispensável**: o aviso
  "✅ Sistema atualizado automaticamente" some sozinho em 4,5
  segundos, igual ao aviso de senha padrão do admin, ou na hora pelo
  botão ×; a dispensa é lembrada por atualização, então ele não volta
  ao recarregar — só aparece de novo numa atualização nova. O aviso
  de atualização pendente com mesas abertas continua fixo até aplicar.
- **v25** — **movimentações do Estoque por data**: a seção
  "Movimentações recentes" (e o histórico no detalhe do produto) é
  agrupada por dia em seções expansíveis, no mesmo padrão das
  categorias — cabeçalho "Hoje · 18/12/2026", "Ontem · 17/12/2026"
  ou dia da semana, com quantidade de movimentações e resumo do dia
  (entradas/saídas/ajustes); o dia mais recente começa expandido e
  os anteriores recolhidos, e cada linha mostra só a hora, sem
  repetir a data. Recentes ampliadas para as últimas 300
  movimentações, cobrindo vários dias.
- **v24** — **tela de Estoque limpa**: lista enxuta, um produto por
  linha (nome, categoria, saldo grande à direita), selo só quando
  precisa de atenção (baixo/zerado/acabou hoje, sem o "✅ ok" de
  todos); tocar no produto abre o detalhe em folha com entrada,
  ajuste, histórico, acabou hoje e custo/mínimo; atalhos
  Todos · Baixo · Zerado · Acabou hoje e botão **Filtrar** para
  categoria/ordenação. A lista é separada por categoria em seções
  expansíveis, na ordem do cardápio (cabeçalho com quantidade de
  itens e contagem de atenção; busca/atalho abre as seções com
  resultado sozinho). Mesmas ações de antes, sem poluição.
- **v23** — **tempo de mesa na grade** (mesa ocupada mostra há quanto
  tempo abriu e há quanto tempo não lança nada, com destaque
  "⏰ sem pedido" a partir de 30 min; relógio do servidor, grade se
  atualiza a cada 30s sem recarregar) e botão **"🚫 Acabou hoje"**
  (admin marca o item como esgotado do dia em Cadastros → Produtos ou
  na tela Estoque; fica cinza no lançar do garçom e o servidor barra
  o lançamento, inclusive meia porção; não desativa o cadastro nem
  mexe no estoque e volta sozinho ao fechar o bar).
- **v22** — limpeza interna, sem mudar comportamento: removidos código
  morto (rota antiga de lançar item, estilos de tela que não existe
  mais), duplicações unificadas e comentários/histórico enxutos, para
  o programa ficar mais leve. Segurança, migrações e todas as funções
  mantidas.
- **v21** — botão **"Dividir conta"** no fechamento de mesa: 2 a 20
  pessoas sobre o saldo restante, centavos exatos, botão "Receber" por
  parte (pagamento parcial, sem forma de pagamento). Salão e delivery.
- **v20** — tela **Cadastros** (Produtos com categorias, Compras,
  Fornecedores, Usuários); Configurações exclusiva do sistema.
- **v19** — **auto-atualização via GitHub** (verifica ao iniciar e a
  cada 6h, sha256, só aplica fora de operação, backup e reinício
  sozinhos); correção da aba Estoque; Produtos × Estoque separados.
- **v18** — atualizador manual por `.zip` em Configurações, com
  backup, histórico e restauração.
- **v17** — cardápio **Zero Grau Cervejaria** (49 itens, 6 categorias
  na ordem da foto); importação idempotente em Cadastros → Produtos.
- **v16** — inteiras junto às demais em Porções; só as meias separadas
  em "Meia porção"; mesmo sabor não aparece na segunda metade.
- **v15** — meia só como **meia + meia** (duas metades, item único,
  estoque 0,5 + 0,5; meia sozinha barrada no servidor).
- **v14** — segurança: trava de login, senha nova 6+ sem senhas
  conhecidas, sessão 30 dias com token em hash, validações, dedupe.
- **v13** — botão de pendentes da cozinha desabilitado sem pendentes.
- **v12** — escolha de meia porção em janela que sobe de baixo.
- **v11** — confirmar lançamento já envia os itens para a cozinha.
- **v10** — Pagamento e Fechamento abaixo do lançamento de itens.
- **v9** — seleção de itens com quantidade grande no cartão.
- **v8** — relatório de estoque ao fechar o bar; tela Estoque melhorada.
- **v7** — só fecha mesa com conferência impressa e atualizada.
- **v6/v5** — tamanhos da impressão da cozinha/delivery ajustados.
- **v4** — mesas de delivery D1, D2... em seção própria.
- **v3** — abrir/fechar o bar com relatório do dia.
- **v2** — gestão completa: login, estoque, caixa, relatórios,
  fornecedores/compras, categorias, parcial, transferir/juntar.
- **v1** — mesas e comandas pelo celular e impressão na cozinha.

## Como atualizar

**Transição v26 → v1.27 (uma única vez, manual):** quem está na v26
não recebe a v1.27 automaticamente. Instale uma vez pelo jeito
manual por .zip abaixo — ao verificar o pacote ele vai dizer que a
versão é igual ou mais antiga (é o comparador antigo); toque em
**Forçar mesmo assim** e confirme as duas vezes. Alternativa:
descompacte o `bar-comandas-v1.27.zip` por cima da pasta atual.
Dados, mesas e estoque são preservados nos dois jeitos. Depois
disso, as próximas versões (1.28, 1.29, ...) chegam sozinhas.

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

1. Baixe o arquivo `.zip` da nova versão (ex.: `bar-comandas-v1.27.zip`).
2. Entre como **admin** e abra **Configurações → Atualizar sistema**.
3. Escolha o arquivo `.zip` e toque em **Verificar pacote** — confira
   a troca de versão mostrada (ex.: v1.27 → v1.28).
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
2. Descompacte o `bar-comandas-v1.27.zip` **por cima** da pasta atual,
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

Numeração: 1.27, 1.28, 1.29, ...; só uma atualização grande vira
2.0 (decisão do Felipe). Para publicar, por exemplo, a v1.28:

1. Prepare os 4 arquivos da nova versão (`app.py`, `index.html`,
   `README.md`, `iniciar-bar.bat`) já com a versão nova visível no
   topo, na tela de login e em Configurações (`VERSAO = "1.28"` no
   `app.py`, histórico neste README).
2. Calcule o sha256 de cada arquivo final (no Windows:
   `certutil -hashfile app.py SHA256`; no Linux/macOS:
   `sha256sum app.py index.html README.md iniciar-bar.bat`).
3. Monte o `atualizacao.json` com a versão, as notas e a lista dos 4
   arquivos com URL e sha256 — modelo:

```json
{
  "versao": "1.28",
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
manifesto; README citando a versão (ex.: `v1.28`). A comparação é por
componentes (1.27 < 1.28 < ... < 1.99 < 2.0; legado `26.0` conta como
1.26). Versão igual ou mais antiga que a instalada é ignorada.

## Cardápio Zero Grau Cervejaria (v17)

Numa instalação limpa, o cardápio já vem cadastrado com estes
itens e preços. A opção de importar pela tela foi retirada na
v1.49; preço ou item novo se ajusta em Cadastros → Produtos.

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

Numa instalação limpa, lance a contagem inicial de estoque dos
itens que controla (tela **Estoque**) — os itens nascem com estoque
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
  todas ficam livres. Clicar numa mesa juntada abre a comanda principal. Desde a v23,
  cada **mesa ocupada (salão e delivery)** mostra na grade há quanto
  tempo abriu (**🕐 aberta há 1h40**) e há quanto tempo não lança
  nada (**sem pedido há 35 min**, com destaque ⏰ a partir de 30 min
  para enxergar mesa esquecida/cliente esperando); mesa recém-aberta
  sem itens mostra só o tempo de abertura. Os horários vêm do
  servidor e a grade se atualiza sozinha a cada 30 segundos, sem
  recarregar a página.
- **Cadastros → Cadastro de Produtos** (admin): cadastro do cardápio, com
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
  **"Não imprimir"** ou **"Imprimir em ..."** numa das impressoras do
  **Cadastro de Impressoras** (v1.45): os itens saem agrupados por
  destino (ex.: Porções na Cozinha, Bebidas no Bar) e contam como
  pendentes até imprimir; os demais aparecem na comanda como
  "não imprime". Categoria com produtos não pode ser
  excluída: primeiro mude a categoria desses produtos. As categorias que
  já estavam nos produtos entram no cadastro automaticamente na
  atualização. Na lista de produtos fica o botão **🚫 Acabou hoje**
  (v23): marca o item como **esgotado do dia** — ele fica cinza com
  "acabou hoje" na tela de lançar do garçom e o servidor barra o
  lançamento (inteira e meia porção), sem desativar o cadastro nem
  mexer no saldo de estoque. O admin desmarca com **✅ Voltou** a
  qualquer hora (também dá para marcar/desmarcar na tela **Estoque**,
  rápido durante o movimento) e, ao **fechar o bar**, todos os itens
  voltam sozinhos para o dia seguinte. Não confundir com estoque
  zerado (saldo) nem com produto inativo (cadastro).
- **Estoque** (admin): só quantidade, em tela limpa (v24) — resumo
  enxuto no topo (itens, alertas, valor em estoque pelo custo), busca
  por nome, atalhos **Todos · Baixo · Zerado · Acabou hoje** e botão
  **Filtrar** (categoria e ordenação por nome, menor saldo ou mais
  vendidos em 30 dias). A lista é enxuta e separada por categoria em
  **seções expansíveis** na ordem do cardápio: tocar na categoria
  abre/recolhe os itens dela, e o cabeçalho mostra quantos itens tem
  e quantos estão em atenção (baixo/zerado/acabou hoje), mesmo
  recolhida; com busca ou atalho de atenção, as seções com resultado
  abrem sozinhas. Um produto por linha, saldo grande à direita e selo
  só quando precisa de atenção. **Tocar num
  produto** abre o detalhe em folha com saldo, **entrada/ajuste**,
  histórico de movimentações, botão **acabou hoje/voltou** e edição de
  **custo/mínimo/controla estoque**; fechar volta para a lista no
  mesmo ponto. Movimentações recentes (últimas 300) seguem no fim da tela, agrupadas por data em seções expansíveis (v25): dia mais recente aberto, anteriores recolhidos, cabeçalho com quantidade e resumo de entradas/saídas/ajustes do dia. Preço e
  categoria não são editados aqui: são de **Cadastros → Cadastro de
  Produtos**. Alerta de estoque também aparece como ícone no menu.
  **Ao fechar/pagar uma comanda, os produtos vendidos dão baixa
  automática no estoque.**
- **Caixa** (admin): abertura com fundo de troco, sangria, suprimento e
  fechamento com conferência pelo **total recebido** (fundo + total
  recebido + suprimentos − sangrias) comparado com a contagem; a quebra
  por forma de pagamento é pelo relatório da maquininha.
- **Relatórios** (admin): vendas por período (total recebido), por
  garçom, produtos mais vendidos, ticket médio e comandas fechadas.
- **Cadastros** (admin): tela única com quatro botões —
  **Cadastro de Produtos** (cardápio e categorias), **Cadastro de Compras** (registro de compras, que dão
  entrada automática no estoque e atualizam o custo),
  **Cadastro de Fornecedores** (cadastrar/editar/ativar fornecedores)
  e **Cadastro de Usuários** (criar/editar/excluir garçons e admins,
  trocar senhas). Cada botão ajusta a tela para aquele cadastro, com
  manutenção dos itens já cadastrados.
- **Configurações** (admin): exclusiva para configurações do sistema —
  nome do
  bar, número de mesas do salão e de delivery e taxa de serviço padrão
  (salvos no banco); impressoras ficam em Cadastros;
  card **Atualização automática** (v19: versão instalada, última
  verificação/resultado, **Verificar agora** e chave liga/desliga) e
  card **Atualizar sistema** (manual por `.zip`, backups e histórico).

## Impressoras

Cadastre cada ponto em **Cadastros → Cadastro de Impressoras** (nome do
local, IP e porta; térmica de rede ESC/POS, porta 9100) e escolha o
destino de cada categoria em **Cadastro de Produtos → Categorias**.
A impressora **principal** (⭐, a do caixa) imprime a conferência e o
relatório do fechamento. O pedido sai no modelo de bobina: nome do bar
e nome do destino (Cozinha, Bar, Churrascaria...) centralizados, no
mesmo tamanho, **MESA** em negrito (mesas juntas mostram "MESAS 6 + 7";
no delivery, "*** DELIVERY ***", "*** PARA ENTREGA ***" e "DELIVERY D1"
no mesmo tamanho) e itens em maiúsculas, grandes e espaçados, entre
separadores. Impressora sem IP imprime pela tela do navegador de quem
enviou, com o mesmo visual. Se uma impressora com IP não responder
(desligada, sem papel, fora da rede), só os itens dela **continuam
pendentes** e o garçom é avisado — nada se perde.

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
