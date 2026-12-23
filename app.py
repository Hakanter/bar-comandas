#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Sistema de gestao de bar — mesas, delivery, comandas, estoque, caixa e
relatorios. Roda localmente, sem dependencias alem do Python 3 (biblioteca
padrao):  python3 app.py   ->   http://localhost:8080
Nos celulares (mesma rede Wi-Fi): http://IP-DO-COMPUTADOR:8080

Login padrao na primeira execucao: usuario "admin", senha "admin123"
(troque em Cadastros > Cadastro de Usuarios). Garcons so acessam
Mesas/Comandas. Configuracoes ficam na tela Configuracoes (salvas no
banco); variaveis de ambiente valem como valor inicial: PORT, MESAS,
TAXA_SERVICO, IMPRESSORA_IP, IMPRESSORA_PORTA.

Atualizacao: automatica via manifesto atualizacao.json no repositorio
publico Hakanter/bar-comandas (ver Configuracoes), ou manual pelo .zip
da nova versao. BAR_ATUALIZACAO_URL sobrescreve o manifesto (teste).
"""
import hashlib
import hmac
import io
import json
import os
import re
import secrets
import shutil
import socket
import ssl
import sqlite3
import sys
import textwrap
import threading
import time
import urllib.error
import urllib.request
import zipfile
from datetime import datetime, date, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

# Numeracao (pedido do Felipe em 18/12/2026): a antiga v26 passou a
# ser a 1.26 e as proximas sao 1.27, 1.28, ...; so uma atualizacao
# grande vira 2.0. A transicao 26.0 -> 1.27 e manual uma unica vez
# (o atualizador antigo comparava 1.27 < 26.0 e nao aplicava
# sozinho; Felipe topou instalar o .zip pelo "Forcar mesmo assim").
# Da 1.27 em diante a atualizacao automatica funciona normalmente.
VERSAO = "2.60"
# Forma de pagamento nao e perguntada (controle pela maquininha); pagamentos
# novos sao gravados sem forma e agrupados neste rotulo nos relatorios/caixa.
ROTULO_RECEBIDO = "Recebido (maquininha/outros)"
PORT = int(os.environ.get("PORT", "8080"))
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "bar.db")
_lock = threading.RLock()

CONFIG_PADRAO = {
    "nome_bar": "Meu Bar",
    "num_mesas": os.environ.get("MESAS", "50"),
    "num_mesas_delivery": os.environ.get("MESAS_DELIVERY", "10"),
    "taxa_servico": os.environ.get("TAXA_SERVICO", "10"),
    "impressora_ip": os.environ.get("IMPRESSORA_IP", "").strip(),
    "impressora_porta": os.environ.get("IMPRESSORA_PORTA", "9100"),
    # v19: auto-atualizacao ligada por padrao (admin desliga em
    # Configuracoes; fica salvo no banco)
    "atualizacao_automatica": "1",
    # v1.46: impressora da conferencia (id do cadastro; vazio =
    # impressora principal)
    "conferencia_impressora_id": "",
}

# v17: cardapio da Zero Grau Cervejaria, transcrito da foto enviada
# pelo Felipe. Categorias separadas exatamente como no cardapio e
# itens na mesma ordem: (categoria, enviar_cozinha, [(nome, preco)]).
# So Porcoes envia para a cozinha e permite meia porcao (preco da
# meia = metade do inteiro, calculado na tela/servidor). Cervejas
# levam o tamanho no nome para nao confundir na comanda/lancamento
# (ex.: Heineken Long Neck 330ml x Heineken 600ml).
CARDAPIO_ZERO_GRAU = [
    ("Porções", 1, [
        ("Almôndega", 40.0), ("Batata Especial", 40.0),
        ("Batata Simples", 30.0), ("Bolinho de Milho", 35.0),
        ("Conserva Cenoura", 15.0), ("Caldo de Frango", 15.0),
        ("Croquetes", 35.0), ("Coxinha da Asa", 35.0),
        ("Calabresa Com Mandioca", 30.0),
        ("Carne Alcatra ou Contra", 80.0), ("Filé de Tilápia", 70.0),
        ("Frango Frito", 35.0), ("Filezinho Sassame", 40.0),
        ("Quibe", 40.0), ("Salada Repolho e Tomate", 25.0),
    ]),
    ("Bebidas", 0, [
        ("Água Com Gás", 5.0), ("Água Sem Gás", 4.0),
        ("Coca Cola Lata", 6.0), ("Coca Cola Zero Lata", 6.0),
        ("Coca Cola 1Lt.", 10.0), ("Coca Cola 2Lt.", 15.0),
        ("Energético Pequeno", 10.0), ("Energético Grande", 13.0),
        ("Guaraná Lata", 5.0), ("Guaraná 1Lt.", 8.0),
        ("H2oh Limoneto", 9.0), ("Sukita", 5.0),
        ("Suco Uva", 8.0), ("Suco Pêssego", 8.0),
        ("Suco Laranja", 12.0),
    ]),
    ("Long Neck 330ml", 0, [
        ("Heineken Long Neck 330ml", 10.0),
        ("Heineken Zero Long Neck 330ml", 10.0),
        ("Corona Long Neck 330ml", 10.0),
        ("Corona Zero Long Neck 330ml", 10.0),
        ("Amstel Ultra Long Neck 330ml", 10.0),
        ("Michelob Long Neck 330ml", 10.0),
        ("Budweiser Long Neck 330ml", 10.0),
    ]),
    ("Cerveja 600ml", 0, [
        ("Heineken 600ml", 15.0), ("Corona 600ml", 15.0),
        ("Original 600ml", 12.0), ("Antarctica 600ml", 10.0),
        ("Skol 600ml", 10.0), ("Amstel 600ml", 10.0),
    ]),
    ("Cerveja Lata", 0, [
        ("Original Lata", 5.0), ("Antarctica Lata", 5.0),
        ("Skol Lata", 5.0),
    ]),
    ("Outros", 0, [
        ("Ice Cabaré", 10.0), ("Ice 51", 10.0),
        ("Vinho (garrafa)", 40.0),
    ]),
]
NOME_BAR_ZERO_GRAU = "Zero Grau Cervejaria"


def importar_cardapio_zero_grau(conn):
    """Cadastra/atualiza o cardapio Zero Grau sem apagar nada.

    Idempotente: rodar de novo nao duplica — item ja existente (pelo
    nome) tem preco/categoria/meia/ordem atualizados, preservando
    estoque, custo, estoque minimo e controle de estoque. Produtos
    criados manualmente fora do cardapio nao sao tocados. Nao faz
    commit: quem chama decide (init_db ou a rota de importacao).
    """
    resumo = {"ok": True, "categorias_criadas": 0,
              "categorias_atualizadas": 0, "itens_criados": 0,
              "itens_atualizados": 0, "total_itens": 0,
              "por_categoria": []}
    for ordem_cat, (categoria, enviar_cozinha, itens) in enumerate(
            CARDAPIO_ZERO_GRAU, start=1):
        cat = conn.execute(
            "SELECT * FROM categorias WHERE nome=? COLLATE NOCASE",
            (categoria,)).fetchone()
        if cat:
            if cat["nome"] != categoria:
                conn.execute(
                    "UPDATE produtos SET categoria=?"
                    " WHERE categoria=? COLLATE NOCASE",
                    (categoria, cat["nome"]))
            # v1.45: reimportar nao mexe no destino de impressao que
            # o admin configurou (ex.: Bebidas -> impressora do Bar)
            conn.execute(
                "UPDATE categorias SET nome=?, ordem=? WHERE id=?",
                (categoria, ordem_cat, cat["id"]))
            resumo["categorias_atualizadas"] += 1
        else:
            conn.execute(
                "INSERT INTO categorias(nome,enviar_cozinha,ordem,impressora_id)"
                " VALUES(?,?,?, CASE WHEN ? THEN (SELECT id FROM impressoras"
                " WHERE principal=1 ORDER BY id LIMIT 1) END)",
                (categoria, enviar_cozinha, ordem_cat, enviar_cozinha))
            resumo["categorias_criadas"] += 1
        permite_meia = 1 if categoria == "Porções" else 0
        for ordem_item, (nome, preco) in enumerate(itens, start=1):
            prod = conn.execute(
                "SELECT * FROM produtos WHERE nome=? COLLATE NOCASE"
                " ORDER BY id LIMIT 1", (nome,)).fetchone()
            if prod:
                conn.execute(
                    "UPDATE produtos SET nome=?, preco=?, categoria=?,"
                    " ativo=1, permite_meia=?, ordem=? WHERE id=?",
                    (nome, preco, categoria, permite_meia, ordem_item,
                     prod["id"]))
                resumo["itens_atualizados"] += 1
            else:
                conn.execute(
                    "INSERT INTO produtos(nome,preco,categoria,ativo,"
                    "estoque,estoque_minimo,controla_estoque,custo,"
                    "permite_meia,ordem) VALUES(?,?,?,1,0,0,1,0,?,?)",
                    (nome, preco, categoria, permite_meia, ordem_item))
                resumo["itens_criados"] += 1
            resumo["total_itens"] += 1
        resumo["por_categoria"].append(
            {"categoria": categoria, "itens": len(itens),
             "enviar_cozinha": bool(enviar_cozinha)})
    # nome do bar: so define se ainda estiver o padrao/generico; nome
    # personalizado para outro valor nao e sobrescrito
    nome_atual = (config(conn).get("nome_bar") or "").strip()
    if nome_atual in ("", "Meu Bar", "Gestão do Bar", "Gestao do Bar"):
        _set_config(conn, "nome_bar", NOME_BAR_ZERO_GRAU)
        resumo["nome_bar"] = NOME_BAR_ZERO_GRAU
        resumo["nome_bar_status"] = "definido"
    elif nome_atual == NOME_BAR_ZERO_GRAU:
        resumo["nome_bar"] = nome_atual
        resumo["nome_bar_status"] = "ja_estava"
    else:
        resumo["nome_bar"] = nome_atual
        resumo["nome_bar_status"] = "mantido"
    return resumo


def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def hash_senha(senha):
    salt = secrets.token_hex(16)
    h = hashlib.pbkdf2_hmac("sha256", senha.encode(), bytes.fromhex(salt), 200_000)
    return f"{salt}${h.hex()}"


def confere_senha(senha, guardado):
    try:
        salt, esperado = guardado.split("$", 1)
        h = hashlib.pbkdf2_hmac("sha256", senha.encode(), bytes.fromhex(salt), 200_000)
        return hmac.compare_digest(h.hex(), esperado)
    except Exception:
        return False


# v14 (seguranca): hash dummy para o login gastar o mesmo tempo com
# usuario inexistente (nao revelar quais logins existem pelo tempo)
_HASH_DUMMY = hash_senha("usuario-inexistente")
# trava de forca bruta: (ip, login) -> [falhas, bloqueado_ate]
_tentativas_login = {}
# deduplicacao de duplo clique: chave -> instante (lancar/pagamento)
_recentes = {}
SESSAO_DIAS = 30


def _hash_token(token):
    """No banco fica so o hash do token de sessao: quem le o bar.db
    nao consegue reutilizar as sessoes abertas."""
    return hashlib.sha256((token or "").encode()).hexdigest()


def _txt(v, limite=200):
    return str(v or "").strip()[:limite]


def _num(v, minimo=None, maximo=None, campo="valor"):
    """Numero validado; entrada invalida vira erro 400, nao derruba
    a conexao. Aceita virgula decimal como a tela envia."""
    try:
        n = float(str(v).replace(",", ".")) if isinstance(v, str) else float(v)
    except (TypeError, ValueError):
        raise ValueError(f"{campo} invalido")
    if n != n or n in (float("inf"), float("-inf")):
        raise ValueError(f"{campo} invalido")
    if minimo is not None and n < minimo:
        raise ValueError(f"{campo} nao pode ser menor que {minimo:g}")
    if maximo is not None and n > maximo:
        raise ValueError(f"{campo} acima do limite permitido")
    return n


def _senha_valida(senha):
    """Politica minima ao criar/trocar senha (senhas antigas continuam
    valendo; a regra so vale para senha nova)."""
    if not senha or len(str(senha)) < 6:
        return "A senha precisa ter pelo menos 6 caracteres."
    if str(senha).lower() in ("admin123", "123456", "senha123"):
        return "Essa senha e muito conhecida. Escolha outra."
    return None


def _config_publica(conn, user):
    """Garcom nao precisa do IP da impressora nem das configuracoes
    internas: recebe so o que a tela dele usa."""
    cfg = config(conn)
    if user and user["perfil"] == "admin":
        return cfg
    return {k: cfg.get(k, "") for k in
            ("nome_bar", "num_mesas", "num_mesas_delivery", "taxa_servico")}


def _aviso_senha_padrao(user):
    return bool(user and user["perfil"] == "admin"
                and confere_senha("admin123", user["senha_hash"]))


def _duplicado(chave, janela=2.0):
    """True se a mesma acao chegou de novo em menos de `janela`s
    (duplo clique/toque repetido nao duplica lancamento/pagamento)."""
    agora_t = time.time()
    for k in [k for k, t in _recentes.items() if agora_t - t > 60]:
        del _recentes[k]
    if chave in _recentes and agora_t - _recentes[chave] < janela:
        return True
    _recentes[chave] = agora_t
    return False


def _colunas(conn, tabela):
    return {r["name"] for r in conn.execute(f"PRAGMA table_info({tabela})")}


def _add_coluna(conn, tabela, coluna, definicao):
    if coluna not in _colunas(conn, tabela):
        conn.execute(f"ALTER TABLE {tabela} ADD COLUMN {coluna} {definicao}")


def init_db():
    """Cria tabelas e migra bancos da v1 sem apagar dados."""
    with _lock, db() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS produtos(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            preco REAL NOT NULL DEFAULT 0,
            categoria TEXT NOT NULL DEFAULT 'Geral',
            ativo INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS categorias(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL UNIQUE COLLATE NOCASE,
            enviar_cozinha INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS impressoras(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL UNIQUE COLLATE NOCASE,
            ip TEXT NOT NULL DEFAULT '',
            porta INTEGER NOT NULL DEFAULT 9100,
            principal INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS comandas(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            mesa INTEGER NOT NULL,
            garcom TEXT DEFAULT '',
            status TEXT NOT NULL DEFAULT 'aberta',
            abertura TEXT NOT NULL,
            fechamento TEXT,
            taxa_percent REAL NOT NULL DEFAULT 10,
            desconto REAL NOT NULL DEFAULT 0,
            forma_pagamento TEXT DEFAULT '',
            total REAL NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS itens(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            comanda_id INTEGER NOT NULL REFERENCES comandas(id),
            produto_id INTEGER,
            nome TEXT NOT NULL,
            preco REAL NOT NULL,
            qtd INTEGER NOT NULL DEFAULT 1,
            obs TEXT DEFAULT '',
            enviado_cozinha INTEGER NOT NULL DEFAULT 0,
            criado_em TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS mesas_juntadas(
            mesa INTEGER PRIMARY KEY,
            comanda_id INTEGER NOT NULL REFERENCES comandas(id)
        );
        CREATE TABLE IF NOT EXISTS pagamentos_parciais(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            comanda_id INTEGER NOT NULL REFERENCES comandas(id),
            valor REAL NOT NULL,
            forma_pagamento TEXT NOT NULL,
            usuario TEXT DEFAULT '',
            criado_em TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS usuarios(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            login TEXT NOT NULL UNIQUE,
            senha_hash TEXT NOT NULL,
            perfil TEXT NOT NULL DEFAULT 'garcom',
            ativo INTEGER NOT NULL DEFAULT 1,
            criado_em TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS sessoes(
            token TEXT PRIMARY KEY,
            usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
            criado_em TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS config(
            chave TEXT PRIMARY KEY,
            valor TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS estoque_mov(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            produto_id INTEGER,
            nome TEXT NOT NULL,
            tipo TEXT NOT NULL,
            qtd REAL NOT NULL,
            saldo_apos REAL NOT NULL,
            obs TEXT DEFAULT '',
            usuario TEXT DEFAULT '',
            comanda_id INTEGER,
            criado_em TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS caixa(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            abertura TEXT NOT NULL,
            fechamento TEXT,
            fundo REAL NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'aberto',
            usuario_abertura TEXT DEFAULT '',
            usuario_fechamento TEXT DEFAULT '',
            total_vendas REAL NOT NULL DEFAULT 0,
            esperado_dinheiro REAL NOT NULL DEFAULT 0,
            contado REAL,
            diferenca REAL,
            obs TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS caixa_mov(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            caixa_id INTEGER NOT NULL REFERENCES caixa(id),
            tipo TEXT NOT NULL,
            valor REAL NOT NULL,
            obs TEXT DEFAULT '',
            usuario TEXT DEFAULT '',
            criado_em TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS fornecedores(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            telefone TEXT DEFAULT '',
            obs TEXT DEFAULT '',
            ativo INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS compras(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fornecedor_id INTEGER,
            produto_id INTEGER,
            nome TEXT NOT NULL,
            qtd REAL NOT NULL,
            custo_unit REAL NOT NULL DEFAULT 0,
            total REAL NOT NULL DEFAULT 0,
            usuario TEXT DEFAULT '',
            criado_em TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS bar_sessoes(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            abertura TEXT NOT NULL,
            fechamento TEXT,
            usuario_abertura TEXT DEFAULT '',
            usuario_fechamento TEXT DEFAULT '',
            status TEXT NOT NULL DEFAULT 'aberto',
            relatorio_json TEXT DEFAULT '',
            relatorio_texto TEXT DEFAULT ''
        );
        """)
        # colunas acrescentadas ao longo das versoes (migracao sem
        # apagar dados; banco antigo ganha as que faltam)
        for _tabela, _coluna, _definicao in (
                ("produtos", "estoque", "REAL NOT NULL DEFAULT 0"),
                ("produtos", "estoque_minimo", "REAL NOT NULL DEFAULT 0"),
                ("produtos", "controla_estoque", "INTEGER NOT NULL DEFAULT 1"),
                ("produtos", "custo", "REAL NOT NULL DEFAULT 0"),
            ("produtos", "validade", "TEXT"),
            ("produtos", "impressora_id", "INTEGER"),
                ("produtos", "permite_meia", "INTEGER NOT NULL DEFAULT 0"),
                ("produtos", "ordem", "INTEGER NOT NULL DEFAULT 999"),
                # v23: "acabou hoje" (esgotado do dia; volta ao fechar o bar)
                ("produtos", "esgotado_hoje", "INTEGER NOT NULL DEFAULT 0"),
                ("categorias", "ordem", "INTEGER NOT NULL DEFAULT 999"),
                # v1.45: destino de impressao da categoria (NULL = nao
                # imprime) e foto do destino no item lancado
                ("categorias", "impressora_id", "INTEGER"),
                ("itens", "impressora_id", "INTEGER"),
                ("itens", "impressora_nome", "TEXT"),
                # v2.1: tela de producao marca item pronto
                ("itens", "pronto_em", "TEXT"),
                # v2.3: baixa de entrega a partir do painel inicial
                ("itens", "lote", "TEXT"),
                ("itens", "entregue_em", "TEXT"),
                # v2.10: ultimo acesso da sessao (equipe logada no painel)
                ("sessoes", "ultimo_acesso", "TEXT"),
                # v2.11: cliente pediu a conta (status na grade de mesas)
                ("comandas", "conta_pedida_em", "TEXT"),
                ("itens", "meia", "INTEGER NOT NULL DEFAULT 0"),
                ("itens", "produto2_id", "INTEGER"),
                ("itens", "nome2", "TEXT DEFAULT ''"),
                ("comandas", "usuario_id", "INTEGER"),
                ("comandas", "tipo", "TEXT NOT NULL DEFAULT 'salao'"),
                ("comandas", "cliente_nome", "TEXT DEFAULT ''"),
                ("comandas", "cliente_telefone", "TEXT DEFAULT ''"),
                ("comandas", "entrega_obs", "TEXT DEFAULT ''"),
                ("comandas", "conferencia_em", "TEXT"),
                ("comandas", "conferencia_usuario", "TEXT DEFAULT ''"),
                ("comandas", "conferencia_hash", "TEXT DEFAULT ''"),
                # v1.28: pagamento parcial por item (valor pago do item,
                # com taxa proporcional, em centavos) e divisao de um
                # item entre pessoas (plano guardado no proprio item)
                ("itens", "pago_cent", "INTEGER NOT NULL DEFAULT 0"),
                ("itens", "divisao_pessoas", "INTEGER NOT NULL DEFAULT 0"),
                ("itens", "divisao_partes_pagas", "INTEGER NOT NULL DEFAULT 0"),
                ("itens", "divisao_total_cent", "INTEGER NOT NULL DEFAULT 0"),
                ("pagamentos_parciais", "detalhe", "TEXT DEFAULT ''"),
                # v1.36: foto dos itens antes do pagamento por item,
                # para estornar devolvendo pago/divisao como estavam
                ("pagamentos_parciais", "itens_json", "TEXT DEFAULT ''"),
        ):
            _add_coluna(conn, _tabela, _coluna, _definicao)
        # v18: registro das atualizacoes feitas pelo atualizador
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS inventarios(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                criado_em TEXT, usuario TEXT);
            CREATE TABLE IF NOT EXISTS inventario_itens(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                inventario_id INTEGER, produto_id INTEGER, nome TEXT,
                categoria TEXT, sistema REAL, contado REAL,
                diferenca REAL, criado_em TEXT,
                UNIQUE(inventario_id, produto_id));
        """)
        conn.execute(
            "CREATE TABLE IF NOT EXISTS atualizacoes("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, quando TEXT, usuario TEXT,"
            " de_versao TEXT, para_versao TEXT, backup TEXT, status TEXT)")
        # v19: estado da auto-atualizacao (ultima verificacao, resultado,
        # pendente) guardado como JSON na tabela config; a chave
        # liga/desliga entra pelo CONFIG_PADRAO (INSERT OR IGNORE abaixo)
        conn.execute(
            "INSERT OR IGNORE INTO config(chave,valor)"
            " VALUES('auto_atualizacao_estado','{}')")
        # v8: relatorio de estoque guardado junto ao fechamento do bar
        _add_coluna(conn, "bar_sessoes", "relatorio_estoque_json", "TEXT DEFAULT ''")
        _add_coluna(conn, "bar_sessoes", "relatorio_estoque_texto", "TEXT DEFAULT ''")
        # marco das movimentacoes na abertura: o relatorio de estoque do
        # dia conta so o que movimentou depois de abrir o bar
        _add_coluna(conn, "bar_sessoes", "estoque_mov_id_abertura", "INTEGER")
        if "tipo" not in _colunas(conn, "mesas_juntadas"):
            conn.executescript("""
            CREATE TABLE mesas_juntadas_nova(
                mesa INTEGER NOT NULL,
                tipo TEXT NOT NULL DEFAULT 'salao',
                comanda_id INTEGER NOT NULL REFERENCES comandas(id),
                PRIMARY KEY (mesa, tipo)
            );
            INSERT INTO mesas_juntadas_nova(mesa, tipo, comanda_id)
                SELECT mesa, 'salao', comanda_id FROM mesas_juntadas;
            DROP TABLE mesas_juntadas;
            ALTER TABLE mesas_juntadas_nova RENAME TO mesas_juntadas;
            """)
        # categorias existentes entram como "enviar para a cozinha" (padrao 1),
        # para nao mudar o comportamento atual sem o admin configurar
        _add_coluna(conn, "categorias", "enviar_cozinha", "INTEGER NOT NULL DEFAULT 1")
        for chave, valor in CONFIG_PADRAO.items():
            conn.execute("INSERT OR IGNORE INTO config(chave,valor) VALUES(?,?)",
                         (chave, str(valor)))
        # v1.45: cadastro de impressoras. A impressora unica das
        # versoes anteriores (config impressora_ip) vira a impressora
        # "Cozinha", principal (conferencia e relatorio do dia), e as
        # categorias marcadas "enviar para a cozinha" passam a apontar
        # para ela. Nada muda para quem nao mexer no cadastro.
        if conn.execute("SELECT COUNT(*) c FROM impressoras").fetchone()["c"] == 0:
            cfg_ini = config(conn)
            try:
                porta_ini = int(cfg_ini.get("impressora_porta") or 9100)
            except ValueError:
                porta_ini = 9100
            conn.execute(
                "INSERT INTO impressoras(nome,ip,porta,principal)"
                " VALUES('Cozinha',?,?,1)",
                ((cfg_ini.get("impressora_ip") or "").strip(), porta_ini))
        if not conn.execute(
                "SELECT 1 FROM impressoras WHERE principal=1").fetchone():
            conn.execute(
                "UPDATE impressoras SET principal=1 WHERE id="
                "(SELECT MIN(id) FROM impressoras)")
        conn.execute(
            "UPDATE categorias SET impressora_id="
            "(SELECT id FROM impressoras WHERE principal=1 ORDER BY id LIMIT 1)"
            " WHERE enviar_cozinha=1 AND impressora_id IS NULL")
        conn.execute(
            "UPDATE categorias SET enviar_cozinha="
            "CASE WHEN impressora_id IS NULL THEN 0 ELSE 1 END")
        if conn.execute("SELECT COUNT(*) c FROM produtos").fetchone()["c"] == 0:
            # instalacao nova/banco vazio: ja nasce com o cardapio
            # Zero Grau cadastrado (49 itens, 6 categorias). Em banco
            # ja usado, o admin importa pelo botao na tela Produtos.
            importar_cardapio_zero_grau(conn)
        # --- migracao: categorias ja usadas nos produtos entram no cadastro ---
        conn.execute("UPDATE produtos SET categoria='Geral'"
                     " WHERE categoria IS NULL OR trim(categoria)=''")
        for r in conn.execute("SELECT DISTINCT trim(categoria) AS nome FROM produtos"):
            conn.execute("INSERT OR IGNORE INTO categorias(nome) VALUES(?)", (r["nome"],))
        conn.execute(
            "UPDATE categorias SET impressora_id="
            "(SELECT id FROM impressoras WHERE principal=1 ORDER BY id LIMIT 1),"
            " enviar_cozinha=1 WHERE enviar_cozinha=1 AND impressora_id IS NULL")
        # itens lancados antes da v1.45 ganham o destino atual da
        # categoria (nome vazio = nao imprime, como lancado agora)
        for r in conn.execute(
                "SELECT i.id, c.impressora_id, imp.nome AS imp_nome"
                " FROM itens i"
                " LEFT JOIN produtos p ON p.id=i.produto_id"
                " LEFT JOIN categorias c ON c.nome=p.categoria COLLATE NOCASE"
                " LEFT JOIN impressoras imp ON imp.id=c.impressora_id"
                " WHERE i.impressora_nome IS NULL").fetchall():
            conn.execute(
                "UPDATE itens SET impressora_id=?, impressora_nome=? WHERE id=?",
                (r["impressora_id"], r["imp_nome"] or "", r["id"]))
        # v2.36: impressora por item; na primeira vez copia o destino
        # atual da categoria para cada produto (nada muda no uso)
        if not conn.execute("SELECT 1 FROM config WHERE chave='impressora_por_item'").fetchone():
            conn.execute(
                "UPDATE produtos SET impressora_id=(SELECT c.impressora_id"
                " FROM categorias c WHERE c.nome=produtos.categoria COLLATE NOCASE)"
                " WHERE impressora_id IS NULL")
            conn.execute("INSERT INTO config(chave,valor)"
                         " VALUES('impressora_por_item','1')")
        if conn.execute("SELECT COUNT(*) c FROM usuarios").fetchone()["c"] == 0:
            conn.execute(
                "INSERT INTO usuarios(nome,login,senha_hash,perfil,criado_em) VALUES(?,?,?,?,?)",
                ("Administrador", "admin", hash_senha("admin123"), "admin", agora()))
            print("Usuario admin criado: login 'admin', senha 'admin123' (troque em Cadastros > Cadastro de Usuarios).")
        # v14: sessoes antigas guardavam o token puro; passa a guardar
        # so o hash (token puro tem 43 caracteres, hash sha256 tem 64)
        for r in conn.execute("SELECT token FROM sessoes").fetchall():
            if len(r["token"]) != 64:
                conn.execute("UPDATE sessoes SET token=? WHERE token=?",
                             (_hash_token(r["token"]), r["token"]))
        conn.commit()


def _set_config(conn, chave, valor):
    conn.execute(
        "INSERT INTO config(chave,valor) VALUES(?,?)"
        " ON CONFLICT(chave) DO UPDATE SET valor=excluded.valor",
        (chave, valor))


def config(conn):
    cfg = dict(CONFIG_PADRAO)
    for r in conn.execute("SELECT chave, valor FROM config"):
        cfg[r["chave"]] = r["valor"]
    return cfg


def categorias_list(conn):
    # v17: ordem do cardapio primeiro (Porcoes, Bebidas, Long Neck
    # 330ml, Cerveja 600ml, Cerveja Lata, Outros); demais no fim
    return [dict(r) for r in conn.execute(
        "SELECT c.id, c.nome, c.enviar_cozinha, c.ordem, c.impressora_id,"
        " imp.nome AS impressora_nome,"
        " (SELECT COUNT(*) FROM produtos p WHERE p.categoria=c.nome COLLATE NOCASE)"
        " AS qtd_produtos FROM categorias c"
        " LEFT JOIN impressoras imp ON imp.id=c.impressora_id"
        " ORDER BY c.ordem, c.nome COLLATE NOCASE")]


def impressoras_list(conn):
    return [dict(r) for r in conn.execute(
        "SELECT imp.*, (SELECT COUNT(*) FROM categorias c"
        " WHERE c.impressora_id=imp.id) AS qtd_categorias"
        " FROM impressoras imp ORDER BY imp.principal DESC, imp.nome COLLATE NOCASE")]


def impressora_principal(conn):
    r = conn.execute(
        "SELECT * FROM impressoras WHERE principal=1 ORDER BY id LIMIT 1"
    ).fetchone()
    return dict(r) if r else None


def _destino_categoria(conn, categoria):
    """Impressora da categoria (dict) ou None = nao imprime."""
    r = conn.execute(
        "SELECT imp.* FROM categorias c"
        " JOIN impressoras imp ON imp.id=c.impressora_id"
        " WHERE c.nome=? COLLATE NOCASE", (categoria or "",)).fetchone()
    return dict(r) if r else None


def _destino_produto(conn, prod):
    imp_id = prod["impressora_id"] if "impressora_id" in prod.keys() else None
    if not imp_id:
        return None
    r = conn.execute("SELECT * FROM impressoras WHERE id=?", (imp_id,)).fetchone()
    return dict(r) if r else None


def _destino_item(conn, prod, prod2):
    """Destino de impressao do item: o da primeira metade que imprime
    (meia+meia sai como um item so, numa impressora so)."""
    for p in (prod, prod2):
        if p is not None:
            destino = _destino_produto(conn, p)
            if destino:
                return destino
    return None


def _mover_na_ordem(conn, tabela, item_id, direcao, filtro_sql="", params=()):
    """v1.37: sobe/desce um item na sequencia (categoria ou produto
    dentro da categoria) e renumera 1..n, para a ordem escolhida no
    cadastro ser exatamente a ordem de lancar nas mesas. Retorna
    False se o item nao existe; nas pontas, nao muda nada."""
    linhas = [r["id"] for r in conn.execute(
        f"SELECT id FROM {tabela} {filtro_sql}"
        " ORDER BY ordem, nome COLLATE NOCASE, id", params)]
    if item_id not in linhas:
        return False
    i = linhas.index(item_id)
    j = i + direcao
    if 0 <= j < len(linhas):
        linhas[i], linhas[j] = linhas[j], linhas[i]
    for pos, lid in enumerate(linhas, start=1):
        conn.execute(f"UPDATE {tabela} SET ordem=? WHERE id=?", (pos, lid))
    return True


# produtos na ordem do cardapio: categoria (ordem), item (ordem).
# JOIN e ORDER BY separados: consulta com WHERE precisa do JOIN antes
# do WHERE (v19 corrige a tela Estoque e o relatorio de estoque do
# fechamento do bar, que quebravam com erro de SQL desde a v17).
_JOIN_CATEGORIA = " LEFT JOIN categorias c ON c.nome=p.categoria COLLATE NOCASE"
_ORDEM_PRODUTOS_SQL = (
    " ORDER BY COALESCE(c.ordem,999), p.categoria COLLATE NOCASE,"
    " p.ordem, p.nome COLLATE NOCASE, p.id")
_ORDEM_PRODUTOS = _JOIN_CATEGORIA + _ORDEM_PRODUTOS_SQL
# item + categoria das duas metades (meia+meia), p/ saber se vai p/ cozinha
_JOIN_ITENS_COZINHA = (
    " LEFT JOIN produtos p ON p.id=i.produto_id"
    " LEFT JOIN categorias c ON c.nome=p.categoria COLLATE NOCASE"
    " LEFT JOIN produtos p2 ON p2.id=i.produto2_id"
    " LEFT JOIN categorias c2 ON c2.nome=p2.categoria COLLATE NOCASE")


def categoria_canonica(conn, nome):
    """Nome como cadastrado, ou None se a categoria nao existe."""
    nome = (nome or "").strip()
    if not nome:
        return None
    r = conn.execute("SELECT nome FROM categorias WHERE nome=? COLLATE NOCASE",
                     (nome,)).fetchone()
    return r["nome"] if r else None


def num_mesas(cfg):
    try:
        return max(1, min(500, int(float(cfg.get("num_mesas") or 50))))
    except ValueError:
        return 50


def num_mesas_delivery(cfg):
    try:
        return max(0, min(200, int(float(cfg.get("num_mesas_delivery") or 10))))
    except ValueError:
        return 10


def rotulo_mesa(mesa, tipo="salao"):
    """1 -> '1' (salao); 1 delivery -> 'D1'."""
    return f"D{mesa}" if tipo == "delivery" else str(mesa)


def _nome_bar(cfg):
    return (cfg.get("nome_bar") or "Meu Bar").strip() or "Meu Bar"


def taxa_padrao(cfg):
    try:
        return max(0.0, float(str(cfg.get("taxa_servico") or 10).replace(",", ".")))
    except ValueError:
        return 10.0


def backup_diario():
    if not os.path.exists(DB_PATH):
        return
    pasta = os.path.join(os.path.dirname(DB_PATH), "backups")
    destino = os.path.join(pasta, f"bar-{date.today().isoformat()}.db")
    if os.path.exists(destino):
        return
    try:
        os.makedirs(pasta, exist_ok=True)
        shutil.copy2(DB_PATH, destino)
        print(f"Backup do dia salvo em {destino}")
    except OSError as e:
        print(f"Aviso: nao consegui fazer o backup diario ({e})")


# Atualizador manual (Configuracoes, so admin): valida o .zip da nova
# versao, faz backup (arquivos + bar.db) em backups/, troca so os
# arquivos do programa (nunca bar.db/backups/) e reinicia; se falhar
# no meio, restaura os arquivos do backup.
ARQUIVOS_SISTEMA = ("app.py", "index.html", "README.md", "iniciar-bar.bat")
ARQUIVOS_OBRIGATORIOS = ("app.py", "index.html", "README.md")
LIMITE_ZIP = 10 * 1024 * 1024          # tamanho do .zip enviado
LIMITE_ARQUIVO = 2 * 1024 * 1024       # cada arquivo descompactado
LIMITE_TOTAL = 5 * 1024 * 1024         # soma descompactada


def _versao_tuple(v):
    try:
        return tuple(int(p) for p in str(v).split("."))
    except ValueError:
        return (0,)


def _versao_chave(v):
    """Chave de comparacao por componentes, nunca como decimal:
    1.27 < 1.28 < ... < 1.99 < 2.0 (e 1.9 < 1.27). Normaliza o
    legado "26.0" para 1.26, para historico/pacote antigo nao
    parecer mais novo que a 1.27."""
    t = _versao_tuple(v)
    if len(t) == 2 and t[0] >= 10 and t[1] == 0:
        return (1, t[0])
    if len(t) == 1:
        return (1, t[0]) if t[0] >= 10 else (t[0], 0)
    return t


def _versao_exibicao(v):
    """Versao como o Felipe ve: "1.27" -> "1.27", "26.0" -> "1.26"."""
    if not re.fullmatch(r"\d+(\.\d+){0,3}", str(v or "")):
        return str(v or "?")
    return ".".join(str(n) for n in _versao_chave(v))


def _validar_pacote(dados):
    """Valida o .zip de atualizacao e devolve {versao, arquivos}.
    Levanta ValueError com mensagem clara se nao for um pacote valido
    do sistema. So aceita os arquivos conhecidos, na raiz do zip (ou
    dentro de uma unica pasta), sem caminho malicioso nem executavel
    solto; bar.db no pacote e recusado (o banco nunca e substituido)."""
    try:
        zf = zipfile.ZipFile(io.BytesIO(dados))
    except Exception:
        raise ValueError("O arquivo escolhido nao e um .zip valido. "
                         "Escolha o pacote da nova versao (ex.: bar-comandas-v19.zip).")
    infos = [i for i in zf.infolist() if not i.is_dir()]
    if not infos:
        raise ValueError("O .zip esta vazio; nao e um pacote do sistema.")
    nomes = []
    for info in infos:
        nome = info.filename.replace("\\", "/")
        partes = nome.split("/")
        if (nome.startswith("/") or re.match(r"^[A-Za-z]:", nome)
                or ".." in partes or "" in partes[:-1]):
            raise ValueError("O pacote tem caminho invalido e foi recusado por seguranca.")
        # link simbolico dentro do zip: recusar
        if (info.external_attr >> 16) & 0o170000 == 0o120000:
            raise ValueError("O pacote tem link simbolico e foi recusado por seguranca.")
        nomes.append(nome)
    # aceita arquivos na raiz ou dentro de uma unica pasta do zip
    prefixo = ""
    if "app.py" not in nomes:
        pastas = {n.split("/")[0] for n in nomes if "/" in n}
        if len(pastas) == 1 and f"{pastas.pop()}/app.py" in nomes:
            prefixo = nomes[0].split("/")[0] + "/"
    arquivos = {}
    total = 0
    for info, nome in zip(infos, nomes):
        rel = nome[len(prefixo):] if prefixo and nome.startswith(prefixo) else nome
        if "/" in rel or rel not in ARQUIVOS_SISTEMA:
            raise ValueError(
                f"O pacote contem um arquivo inesperado ({rel}) e foi recusado. "
                "Use o .zip oficial da nova versao, sem arquivos extras.")
        if rel in arquivos:
            raise ValueError("O pacote tem arquivo duplicado e foi recusado.")
        if info.file_size > LIMITE_ARQUIVO:
            raise ValueError(f"O arquivo {rel} do pacote e grande demais; pacote recusado.")
        total += info.file_size
        if total > LIMITE_TOTAL:
            raise ValueError("O pacote descompactado e grande demais; pacote recusado.")
        arquivos[rel] = zf.read(info)
    return {"versao": _validar_arquivos_sistema(arquivos),
            "arquivos": arquivos}


def _validar_arquivos_sistema(arquivos):
    """Mesmas regras do validador v18, para o .zip e para os arquivos
    baixados pelo manifesto v19: app.py compila, declara VERSAO, e o
    README cita a versao (v1.27 ou maior legado). Devolve a versao
    do app.py."""
    faltando = [a for a in ARQUIVOS_OBRIGATORIOS if a not in arquivos]
    if faltando:
        raise ValueError("O pacote nao parece ser do sistema do bar "
                         f"(falta {', '.join(faltando)}). Escolha o .zip da nova versao.")
    try:
        app_txt = arquivos["app.py"].decode("utf-8")
        index_txt = arquivos["index.html"].decode("utf-8")
        readme_txt = arquivos["README.md"].decode("utf-8")
    except UnicodeDecodeError:
        raise ValueError("O pacote tem arquivo ilegivel e foi recusado.")
    m = re.search(r'^VERSAO\s*=\s*"(\d+(?:\.\d+)*)"', app_txt, re.M)
    if not m or "Sistema de gestao de bar" not in app_txt:
        raise ValueError("O pacote nao parece ser do sistema do bar; atualizacao recusada.")
    versao = m.group(1)
    try:
        compile(app_txt, "app.py", "exec")  # nao instala codigo quebrado
    except SyntaxError:
        raise ValueError("O app.py do pacote esta com erro e nao pode ser instalado.")
    if "<html" not in index_txt.lower() or "Sistema de Gestão do Bar" not in readme_txt:
        raise ValueError("O pacote nao parece ser do sistema do bar; atualizacao recusada.")
    if (f"v{_versao_exibicao(versao)}" not in readme_txt
            and f"v{versao.split('.')[0]}" not in readme_txt):
        raise ValueError("A versao do README nao confere com a do sistema; pacote recusado.")
    return versao


def _backup_pre_atualizacao(conn, rotulo=""):
    """Copia arquivos atuais + bar.db para backups/atualizacao-<data>-v<atual>.
    Devolve (nome_da_pasta, caminho). O bar.db e copiado pela API de
    backup do SQLite (copia consistente mesmo com o sistema rodando)."""
    pasta_backups = os.path.join(BASE_DIR, "backups")
    os.makedirs(pasta_backups, exist_ok=True)
    carimbo = datetime.now().strftime("%Y%m%d-%H%M%S")
    nome = f"atualizacao-{carimbo}-v{_versao_exibicao(VERSAO)}" + (f"-{rotulo}" if rotulo else "")
    destino = os.path.join(pasta_backups, nome)
    sufixo = 2
    while os.path.exists(destino):
        destino = os.path.join(pasta_backups, f"{nome}-{sufixo}")
        sufixo += 1
    os.makedirs(destino)
    for arq in ARQUIVOS_SISTEMA:
        origem = os.path.join(BASE_DIR, arq)
        if os.path.exists(origem):
            shutil.copy2(origem, os.path.join(destino, arq))
    if os.path.exists(DB_PATH):
        dest_conn = sqlite3.connect(os.path.join(destino, "bar.db"))
        try:
            conn.backup(dest_conn)
        finally:
            dest_conn.close()
    with open(os.path.join(destino, "info.json"), "w", encoding="utf-8") as f:
        json.dump({"versao": VERSAO, "quando": agora(), "rotulo": rotulo}, f,
                  ensure_ascii=False)
    return os.path.basename(destino), destino


def _aplicar_arquivos(arquivos, backup_caminho):
    """Troca os arquivos do programa (nunca bar.db/backups). Se falhar
    no meio, restaura os arquivos do backup e levanta o erro."""
    temporarios = []
    try:
        for nome, conteudo in arquivos.items():
            if nome not in ARQUIVOS_SISTEMA:
                continue
            tmp = os.path.join(BASE_DIR, f".{nome}.novo-{secrets.token_hex(4)}")
            with open(tmp, "wb") as f:
                f.write(conteudo)
            temporarios.append((tmp, os.path.join(BASE_DIR, nome)))
        for tmp, destino in temporarios:
            os.replace(tmp, destino)
    except Exception:
        for tmp, _ in temporarios:
            try:
                os.remove(tmp)
            except OSError:
                pass
        # volta os arquivos do backup: nunca deixar o sistema quebrado
        for nome in ARQUIVOS_SISTEMA:
            origem = os.path.join(backup_caminho, nome)
            if os.path.exists(origem):
                try:
                    shutil.copy2(origem, os.path.join(BASE_DIR, nome))
                except OSError:
                    pass
        raise


def _registrar_atualizacao(conn, usuario, de_versao, para_versao, backup, status):
    conn.execute(
        "CREATE TABLE IF NOT EXISTS atualizacoes("
        "id INTEGER PRIMARY KEY AUTOINCREMENT, quando TEXT, usuario TEXT,"
        " de_versao TEXT, para_versao TEXT, backup TEXT, status TEXT)")
    conn.execute(
        "INSERT INTO atualizacoes(quando,usuario,de_versao,para_versao,backup,status)"
        " VALUES(?,?,?,?,?,?)",
        (agora(), usuario, de_versao, para_versao, backup, status))
    conn.commit()


def _listar_backups_atualizacao():
    pasta = os.path.join(BASE_DIR, "backups")
    lista = []
    if os.path.isdir(pasta):
        for nome in sorted(os.listdir(pasta), reverse=True):
            caminho = os.path.join(pasta, nome)
            if not (nome.startswith("atualizacao-") and os.path.isdir(caminho)):
                continue
            info = {}
            try:
                with open(os.path.join(caminho, "info.json"), encoding="utf-8") as f:
                    info = json.load(f)
            except Exception:
                pass
            lista.append({"nome": nome, "versao": info.get("versao", ""),
                          "quando": info.get("quando", "")})
    return lista[:10]


def _reiniciar_sistema():
    """Relanca o processo com o codigo novo (Windows e Linux). A tela
    aguarda e recarrega sozinha. BAR_SEM_REINICIO=1 desliga (testes)."""
    if os.environ.get("BAR_SEM_REINICIO"):
        return False

    def _relancar():
        time.sleep(1.0)
        try:
            sys.stdout.flush()
        except Exception:
            pass
        os.execv(sys.executable,
                 [sys.executable, os.path.join(BASE_DIR, "app.py")] + sys.argv[1:])

    threading.Thread(target=_relancar, daemon=True).start()
    return True


# Auto-atualizacao via GitHub: baixa o manifesto, valida estrutura,
# dominio e sha256, e so aplica com o bar fechado ou sem mesas abertas
# (com mesas abertas guarda pendente e aplica ao fechar). Falha de rede
# nunca trava o bar: registra o erro p/ o admin e tenta de novo depois.
URL_MANIFESTO_PADRAO = ("https://raw.githubusercontent.com/"
                       "Hakanter/bar-comandas/main/atualizacao.json")
PREFIXO_ARQUIVOS_PERMITIDO = ("https://raw.githubusercontent.com/"
                              "Hakanter/bar-comandas/")
TIMEOUT_ATUALIZACAO = 10               # segundos por download
INTERVALO_VERIFICACAO_AUTO = 6 * 60 * 60   # a cada 6 horas
LIMITE_MANIFESTO = 64 * 1024
_auto_lock = threading.Lock()          # uma verificacao por vez


def _url_manifesto():
    # BAR_ATUALIZACAO_URL: sobrescrita so para teste/suporte. Sem ela,
    # vale sempre o endereco oficial fixo acima.
    return os.environ.get("BAR_ATUALIZACAO_URL", "").strip() or URL_MANIFESTO_PADRAO


def _comparar_versoes(a, b):
    """-1/0/1 por componentes ("26.0" == 1.26 < 1.27 < 1.28)."""
    ta, tb = _versao_chave(a), _versao_chave(b)
    n = max(len(ta), len(tb))
    ta += (0,) * (n - len(ta))
    tb += (0,) * (n - len(tb))
    return (ta > tb) - (ta < tb)


def _auto_ligada(conn):
    return str(config(conn).get("atualizacao_automatica", "1")) != "0"


_ESTADO_AUTO_PADRAO = {
    "ultima_verificacao": "", "resultado": "", "erro": "",
    "versao_disponivel": "", "notas": "", "pendente_versao": "",
    "aplicada_versao": "", "aplicada_em": "",
}


def _auto_estado(conn):
    estado = dict(_ESTADO_AUTO_PADRAO)
    try:
        bruto = config(conn).get("auto_atualizacao_estado") or "{}"
        guardado = json.loads(bruto)
        if isinstance(guardado, dict):
            for chave in estado:
                if isinstance(guardado.get(chave), str):
                    estado[chave] = guardado[chave]
    except (ValueError, TypeError):
        pass
    return estado


def _salvar_auto_estado(conn, **mudancas):
    estado = _auto_estado(conn)
    for chave, valor in mudancas.items():
        if chave in estado:
            estado[chave] = str(valor or "")
    _set_config(conn, "auto_atualizacao_estado",
                json.dumps(estado, ensure_ascii=False))
    conn.commit()
    return estado


def _auto_publico(conn):
    """Estado da auto-atualizacao para a tela do admin (so admin)."""
    return {"ligada": _auto_ligada(conn), "versao_atual": VERSAO,
            "fonte": _url_manifesto(), **_auto_estado(conn)}


def _aviso_atualizacao_admin(conn, user):
    """Aviso visual para o admin: pendente aguardando fechar o bar, ou
    aplicada recentemente. Garcom nunca recebe (nem erro de rede)."""
    if not user or user["perfil"] != "admin":
        return None
    estado = _auto_estado(conn)
    pendente = estado["pendente_versao"]
    if pendente and _comparar_versoes(pendente, VERSAO) > 0:
        return {"tipo": "pendente", "versao": pendente,
                "notas": estado["notas"]}
    if (_comparar_versoes(estado["aplicada_versao"], VERSAO) == 0
            and estado["aplicada_em"]):
        try:
            quando = datetime.strptime(estado["aplicada_em"],
                                       "%Y-%m-%d %H:%M:%S")
        except ValueError:
            quando = None
        if quando and datetime.now() - quando <= timedelta(days=7):
            return {"tipo": "aplicada", "versao": VERSAO,
                    "quando": estado["aplicada_em"],
                    "notas": estado["notas"]}
    return None


def _url_arquivo_permitida(url, nome):
    """Producao: so https em raw.githubusercontent.com/Hakanter/
    bar-comandas/, com o nome do arquivo no fim do caminho. Com
    BAR_ATUALIZACAO_URL (teste/suporte), so a mesma origem e a mesma
    pasta do manifesto sobrescrito."""
    if not isinstance(url, str) or len(url) > 500:
        return False
    p = urlparse(url)
    if p.username or p.password or p.fragment or p.query:
        return False
    if p.path.rsplit("/", 1)[-1] != nome:
        return False
    sobrescrita = os.environ.get("BAR_ATUALIZACAO_URL", "").strip()
    if not sobrescrita:
        return (p.scheme == "https"
                and p.netloc == "raw.githubusercontent.com"
                and url.startswith(PREFIXO_ARQUIVOS_PERMITIDO))
    m = urlparse(sobrescrita)
    pasta = m.path.rsplit("/", 1)[0] + "/"
    return (p.scheme == m.scheme and p.netloc == m.netloc
            and p.path.startswith(pasta))


def _url_manifesto_permitida(url):
    if not isinstance(url, str) or len(url) > 500:
        return False
    p = urlparse(url)
    if p.username or p.password or p.fragment or p.query:
        return False
    if p.path.rsplit("/", 1)[-1] != "atualizacao.json":
        return False
    sobrescrita = os.environ.get("BAR_ATUALIZACAO_URL", "").strip()
    if not sobrescrita:
        return (p.scheme == "https"
                and p.netloc == "raw.githubusercontent.com"
                and url.startswith(PREFIXO_ARQUIVOS_PERMITIDO))
    m = urlparse(sobrescrita)
    pasta = m.path.rsplit("/", 1)[0] + "/"
    return (p.scheme == m.scheme and p.netloc == m.netloc
            and p.path.startswith(pasta))


class _RedirecionamentoSeguro(urllib.request.HTTPRedirectHandler):
    """Redirecionamento so para endereco tambem permitido: um 302 para
    fora do repositorio oficial e recusado, nao seguido."""

    def __init__(self, validar):
        super().__init__()
        self._validar = validar

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not self._validar(newurl):
            raise ValueError("O servidor de atualizacao tentou "
                             "redirecionar para um endereco nao "
                             "permitido; atualizacao recusada.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _baixar_atualizacao(url, limite, validar):
    if not validar(url):
        raise ValueError("Endereco de atualizacao nao permitido; "
                         "atualizacao recusada.")
    pedido = urllib.request.Request(url, headers={
        "User-Agent": f"bar-comandas/{VERSAO} (auto-atualizacao)",
        "Accept": "application/json, text/plain, */*",
    })
    abridor = urllib.request.build_opener(
        _RedirecionamentoSeguro(validar),
        urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    with abridor.open(pedido, timeout=TIMEOUT_ATUALIZACAO) as resp:
        if not validar(resp.geturl()):
            raise ValueError("Endereco final de atualizacao nao "
                             "permitido; atualizacao recusada.")
        dados = resp.read(limite + 1)
    if len(dados) > limite:
        raise ValueError("Arquivo de atualizacao grande demais; "
                         "atualizacao recusada.")
    return dados


def _validar_manifesto(dados):
    """Estrutura estrita: versao numerica, notas opcionais e exatamente
    os 4 arquivos do programa, cada um com URL permitida e sha256."""
    try:
        manifesto = json.loads(dados.decode("utf-8"))
    except Exception:
        raise ValueError("O manifesto de atualizacao veio invalido; "
                         "nada foi alterado.")
    if not isinstance(manifesto, dict):
        raise ValueError("O manifesto de atualizacao veio invalido; "
                         "nada foi alterado.")
    versao = manifesto.get("versao")
    if not isinstance(versao, str) or not re.fullmatch(
            r"\d+(\.\d+){0,3}", versao):
        raise ValueError("O manifesto de atualizacao nao declara uma "
                         "versao valida; nada foi alterado.")
    notas = manifesto.get("notas", "")
    if not isinstance(notas, str):
        raise ValueError("O manifesto de atualizacao veio invalido; "
                         "nada foi alterado.")
    lista = manifesto.get("arquivos")
    if not isinstance(lista, list) or len(lista) != len(ARQUIVOS_SISTEMA):
        raise ValueError("O manifesto de atualizacao nao lista os "
                         "arquivos esperados; nada foi alterado.")
    itens = {}
    for item in lista:
        if not isinstance(item, dict):
            raise ValueError("O manifesto de atualizacao veio invalido; "
                             "nada foi alterado.")
        nome = item.get("nome")
        url = item.get("url")
        sha = item.get("sha256")
        if nome not in ARQUIVOS_SISTEMA or nome in itens:
            raise ValueError("O manifesto de atualizacao lista um "
                             "arquivo inesperado; nada foi alterado.")
        if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{64}", sha):
            raise ValueError(f"O manifesto nao traz a assinatura "
                             f"(sha256) valida de {nome}; nada foi alterado.")
        if not _url_arquivo_permitida(url, nome):
            raise ValueError(f"O endereco do arquivo {nome} esta fora "
                             "do repositorio oficial; atualizacao recusada.")
        itens[nome] = {"url": url, "sha256": sha}
    if set(itens) != set(ARQUIVOS_SISTEMA):
        raise ValueError("O manifesto de atualizacao nao lista os "
                         "arquivos esperados; nada foi alterado.")
    return {"versao": versao, "notas": notas.strip()[:2000],
            "arquivos": itens}


def _pasta_pendente():
    # fica dentro de backups/ (preservada nas atualizacoes, fora do zip)
    return os.path.join(BASE_DIR, "backups", "pendente-automatica")


def _guardar_pendente(arquivos, manifesto):
    """Guarda os arquivos ja validados para aplicar ao fechar o bar ou
    na proxima inicializacao, mesmo se a internet cair depois."""
    pasta = _pasta_pendente()
    os.makedirs(os.path.dirname(pasta), exist_ok=True)
    temporaria = f"{pasta}.tmp-{secrets.token_hex(4)}"
    os.makedirs(temporaria)
    try:
        for nome, conteudo in arquivos.items():
            with open(os.path.join(temporaria, nome), "wb") as f:
                f.write(conteudo)
        with open(os.path.join(temporaria, "manifesto.json"), "w",
                  encoding="utf-8") as f:
            json.dump({
                "versao": manifesto["versao"],
                "notas": manifesto.get("notas", ""),
                "quando": agora(),
                "sha256": {nome: hashlib.sha256(conteudo).hexdigest()
                           for nome, conteudo in arquivos.items()},
            }, f, ensure_ascii=False)
        if os.path.isdir(pasta):
            shutil.rmtree(pasta)
        os.rename(temporaria, pasta)
    except Exception:
        shutil.rmtree(temporaria, ignore_errors=True)
        raise


def _limpar_pendente():
    shutil.rmtree(_pasta_pendente(), ignore_errors=True)


def _ler_pendente():
    """(pendente, erro): revalida assinatura e conteudo do que ficou
    guardado; pendente danificada e descartada, nunca aplicada."""
    pasta = _pasta_pendente()
    if not os.path.isdir(pasta):
        return None, ""
    try:
        with open(os.path.join(pasta, "manifesto.json"),
                  encoding="utf-8") as f:
            guardado = json.load(f)
        versao = guardado["versao"]
        if not re.fullmatch(r"\d+(\.\d+){0,3}", str(versao)):
            raise ValueError("versao pendente invalida")
        arquivos = {}
        total = 0
        for nome in ARQUIVOS_SISTEMA:
            with open(os.path.join(pasta, nome), "rb") as f:
                conteudo = f.read(LIMITE_ARQUIVO + 1)
            if len(conteudo) > LIMITE_ARQUIVO:
                raise ValueError("arquivo pendente grande demais")
            total += len(conteudo)
            esperado = (guardado.get("sha256") or {}).get(nome, "")
            if not hmac.compare_digest(
                    hashlib.sha256(conteudo).hexdigest(), str(esperado)):
                raise ValueError("assinatura da pendente nao confere")
            arquivos[nome] = conteudo
        if total > LIMITE_TOTAL:
            raise ValueError("pendente grande demais")
        if _validar_arquivos_sistema(arquivos) != versao:
            raise ValueError("versao da pendente nao confere")
        return {"versao": versao,
                "notas": str(guardado.get("notas") or "")[:2000],
                "arquivos": arquivos}, ""
    except Exception:
        _limpar_pendente()
        return None, "A atualizacao pendente guardada estava danificada e foi descartada."


def _seguro_para_auto(conn):
    """Regra de seguranca: so aplica com o bar FECHADO ou sem mesas/
    comandas abertas. Nunca no meio da operacao."""
    if not bar_sessao_atual(conn):
        return True, "bar fechado"
    abertas = conn.execute(
        "SELECT COUNT(*) c FROM comandas WHERE status='aberta'"
    ).fetchone()["c"]
    if abertas == 0:
        return True, "sem mesas abertas"
    return False, f"{abertas} mesa(s)/comanda(s) aberta(s)"


def _aplicar_auto(conn, arquivos, versao, notas=""):
    """Backup (mecanismo v18) + troca so dos arquivos do programa +
    registro como usuario "automatico". Pressupoe o lock principal
    segurado por quem chama. Se falhar no meio, _aplicar_arquivos
    restaura o backup e o erro sobe."""
    backup_nome, backup_caminho = _backup_pre_atualizacao(conn, rotulo="auto")
    try:
        _aplicar_arquivos(arquivos, backup_caminho)
    except Exception:
        _registrar_atualizacao(conn, "automático", VERSAO, versao,
                               backup_nome, "falhou")
        raise
    _registrar_atualizacao(conn, "automático", VERSAO, versao,
                           backup_nome, "ok")
    _limpar_pendente()
    _salvar_auto_estado(
        conn, ultima_verificacao=agora(), erro="", pendente_versao="",
        versao_disponivel="", notas=notas, aplicada_versao=versao,
        aplicada_em=agora(),
        resultado=(f"Atualização v{_versao_exibicao(versao)} aplicada "
                   "automaticamente; o sistema reinicia sozinho."))
    return backup_nome


def _resultado_auto(status, mensagem, versao_disponivel="",
                    reiniciando=False, backup=""):
    return {"ok": status != "erro", "status": status,
            "mensagem": mensagem, "versao_atual": VERSAO,
            "versao_disponivel": versao_disponivel,
            "reiniciando": reiniciando, "backup": backup}


def _erro_rede(e):
    if isinstance(e, ValueError):
        return str(e)
    return ("Não consegui acessar o servidor de atualização "
            "(sem internet ou servidor fora do ar). "
            "Tento de novo no próximo ciclo.")


def verificar_atualizacao_auto(origem="manual"):
    """Um ciclo completo: manifesto -> valida -> baixa -> aplica se
    seguro, senao deixa pendente. Nunca levanta excecao para quem
    chama (thread de fundo, botao do admin ou fechamento do bar)."""
    if not _auto_lock.acquire(blocking=False):
        return _resultado_auto(
            "em_andamento",
            "Uma verificação de atualização já está em andamento.")
    try:
        return _verificar_auto(origem)
    except Exception:
        # ultima linha de defesa: auto-atualizacao nunca derruba o bar
        try:
            with _lock, db() as conn:
                _salvar_auto_estado(
                    conn, ultima_verificacao=agora(),
                    erro="Erro inesperado na verificação automática; "
                         "nada foi alterado.",
                    resultado="A verificação automática falhou; "
                              "tento de novo no próximo ciclo.")
        except Exception:
            pass
        return _resultado_auto(
            "erro", "A verificação automática falhou; nada foi alterado.")
    finally:
        _auto_lock.release()


def _verificar_auto(origem):
    with _lock, db() as conn:
        if not _auto_ligada(conn):
            return _resultado_auto(
                "desligada",
                "Atualização automática desligada. Ligue a chave em "
                "Configurações para verificar e aplicar sozinho.")
    # rede fora do lock principal: o bar continua operando
    try:
        manifesto = _validar_manifesto(_baixar_atualizacao(
            _url_manifesto(), LIMITE_MANIFESTO, _url_manifesto_permitida))
    except Exception as e:
        erro = _erro_rede(e)
        # sem rede, uma pendente ja baixada/validada ainda pode entrar
        # se for seguro (ex.: reiniciou sem internet com o bar fechado)
        pendente, _ = _ler_pendente()
        if pendente and _comparar_versoes(pendente["versao"], VERSAO) > 0:
            with _lock, db() as conn:
                if _auto_ligada(conn):
                    seguro, motivo = _seguro_para_auto(conn)
                    if seguro:
                        try:
                            backup = _aplicar_auto(
                                conn, pendente["arquivos"],
                                pendente["versao"], pendente["notas"])
                        except Exception:
                            _salvar_auto_estado(
                                conn, ultima_verificacao=agora(), erro=erro,
                                pendente_versao=pendente["versao"],
                                resultado="A atualização pendente falhou "
                                          "ao aplicar; os arquivos "
                                          "anteriores foram restaurados.")
                            return _resultado_auto(
                                "erro",
                                "A atualização pendente falhou ao aplicar; "
                                "os arquivos anteriores foram restaurados.",
                                pendente["versao"])
                        reiniciando = _reiniciar_sistema()
                        return _resultado_auto(
                            "aplicada",
                            f"Atualização v{_versao_exibicao(pendente['versao'])} "
                            "que estava pendente foi aplicada; o sistema "
                            "reinicia sozinho.",
                            pendente["versao"], reiniciando, backup)
                    _salvar_auto_estado(
                        conn, ultima_verificacao=agora(), erro=erro,
                        pendente_versao=pendente["versao"],
                        versao_disponivel=pendente["versao"],
                        notas=pendente["notas"],
                        resultado=(f"Atualização v{_versao_exibicao(pendente['versao'])} "
                                   f"pendente ({motivo}); será aplicada "
                                   "automaticamente ao fechar o bar."))
                    return _resultado_auto(
                        "pendente",
                        f"Atualização v{_versao_exibicao(pendente['versao'])} "
                        "pendente: será aplicada automaticamente ao "
                        "fechar o bar.",
                        pendente["versao"])
        with _lock, db() as conn:
            _salvar_auto_estado(
                conn, ultima_verificacao=agora(), erro=erro,
                resultado="Não consegui verificar atualizações agora; "
                          "tento de novo no próximo ciclo.")
        return _resultado_auto("erro", erro)
    versao = manifesto["versao"]
    notas = manifesto["notas"]
    if _comparar_versoes(versao, VERSAO) <= 0:
        _limpar_pendente()
        if _comparar_versoes(versao, VERSAO) == 0:
            mensagem = (f"Você já está na versão mais recente "
                        f"(v{_versao_exibicao(VERSAO)}).")
        else:
            mensagem = (f"O servidor oferece a v{_versao_exibicao(versao)}, "
                        f"mais antiga que a instalada "
                        f"(v{_versao_exibicao(VERSAO)}); nada a fazer.")
        with _lock, db() as conn:
            _salvar_auto_estado(
                conn, ultima_verificacao=agora(), erro="",
                versao_disponivel="", pendente_versao="", notas="",
                resultado=mensagem)
        return _resultado_auto("sem_atualizacao", mensagem, versao)
    # versao mais nova: reaproveita a pendente se for a mesma, senao baixa
    pendente, _ = _ler_pendente()
    if pendente and pendente["versao"] == versao:
        arquivos = pendente["arquivos"]
    else:
        try:
            arquivos = {}
            total = 0
            for nome in ARQUIVOS_SISTEMA:
                item = manifesto["arquivos"][nome]
                conteudo = _baixar_atualizacao(
                    item["url"], LIMITE_ARQUIVO,
                    lambda u, n=nome: _url_arquivo_permitida(u, n))
                if not hmac.compare_digest(
                        hashlib.sha256(conteudo).hexdigest(), item["sha256"]):
                    raise ValueError(
                        f"A assinatura (sha256) de {nome} não confere; "
                        "atualização recusada, nada foi alterado.")
                total += len(conteudo)
                if total > LIMITE_TOTAL:
                    raise ValueError("A atualização é grande demais; "
                                     "nada foi alterado.")
                arquivos[nome] = conteudo
            if _validar_arquivos_sistema(arquivos) != versao:
                raise ValueError(
                    "A versão do app.py baixado não confere com o "
                    "manifesto; atualização recusada, nada foi alterado.")
            _guardar_pendente(arquivos, manifesto)
        except Exception as e:
            erro = _erro_rede(e)
            with _lock, db() as conn:
                _salvar_auto_estado(
                    conn, ultima_verificacao=agora(), erro=erro,
                    versao_disponivel=versao, notas=notas,
                    pendente_versao=(pendente["versao"] if pendente
                                     and _comparar_versoes(
                                         pendente["versao"], VERSAO) > 0
                                     else ""),
                    resultado=(f"Há uma atualização v{_versao_exibicao(versao)}, "
                               "mas ela não passou na validação/download; "
                               "nada foi alterado. Tento de novo no "
                               "próximo ciclo."))
            return _resultado_auto("erro", erro, versao)
    with _lock, db() as conn:
        if not _auto_ligada(conn):
            _salvar_auto_estado(
                conn, ultima_verificacao=agora(), erro="",
                versao_disponivel=versao, notas=notas,
                pendente_versao=versao,
                resultado=(f"Atualização v{_versao_exibicao(versao)} baixada, "
                           "mas a atualização automática foi desligada; "
                           "nada foi aplicado."))
            return _resultado_auto(
                "desligada",
                "Atualização automática desligada; nada foi aplicado.",
                versao)
        seguro, motivo = _seguro_para_auto(conn)
        if not seguro:
            _salvar_auto_estado(
                conn, ultima_verificacao=agora(), erro="",
                versao_disponivel=versao, notas=notas,
                pendente_versao=versao,
                resultado=(f"Atualização v{_versao_exibicao(versao)} baixada e "
                           f"validada; aguardando fechar o bar ({motivo}). "
                           "Será aplicada automaticamente ao fechar."))
            return _resultado_auto(
                "pendente",
                f"Atualização v{_versao_exibicao(versao)} baixada e validada. "
                "Como há mesas abertas, ela será aplicada "
                "automaticamente ao fechar o bar.",
                versao)
        try:
            backup = _aplicar_auto(conn, arquivos, versao, notas)
        except Exception:
            _salvar_auto_estado(
                conn, ultima_verificacao=agora(),
                erro="A atualização falhou ao aplicar; os arquivos "
                     "anteriores foram restaurados do backup.",
                versao_disponivel=versao, notas=notas,
                pendente_versao=versao,
                resultado="A atualização falhou ao aplicar; o sistema "
                          "continua na versão atual.")
            return _resultado_auto(
                "erro",
                "A atualização falhou ao aplicar; os arquivos "
                "anteriores foram restaurados do backup.",
                versao)
    reiniciando = _reiniciar_sistema()
    return _resultado_auto(
        "aplicada",
        f"Atualização v{_versao_exibicao(versao)} aplicada; o sistema "
        "reinicia sozinho e a tela recarrega.",
        versao, reiniciando, backup)


def aplicar_pendente_ao_fechar_bar():
    """Hook do fechamento do bar: aplica a pendente (se houver e a
    chave estiver ligada) numa thread, depois da resposta do
    fechamento. Reconfere a seguranca: se o bar reabriu com mesas
    abertas no meio tempo, nao aplica."""
    def _rodar():
        time.sleep(0.5)
        with _auto_lock:
            try:
                pendente, _ = _ler_pendente()
                if not pendente:
                    return
                if _comparar_versoes(pendente["versao"], VERSAO) <= 0:
                    _limpar_pendente()
                    with _lock, db() as conn:
                        _salvar_auto_estado(conn, pendente_versao="",
                                            versao_disponivel="")
                    return
                with _lock, db() as conn:
                    if not _auto_ligada(conn):
                        return
                    seguro, _motivo = _seguro_para_auto(conn)
                    if not seguro:
                        return
                    _aplicar_auto(conn, pendente["arquivos"],
                                  pendente["versao"], pendente["notas"])
                _reiniciar_sistema()
            except Exception:
                try:
                    with _lock, db() as conn:
                        _salvar_auto_estado(
                            conn,
                            erro="A atualização pendente falhou ao "
                                 "aplicar no fechamento do bar; os "
                                 "arquivos anteriores foram restaurados.",
                            resultado="A atualização pendente falhou ao "
                                      "aplicar; tento de novo no próximo "
                                      "ciclo.")
                except Exception:
                    pass
    threading.Thread(target=_rodar, daemon=True).start()


def _thread_auto_atualizacao():
    """Verifica ao iniciar (apos subir, sem bloquear) e a cada 6h."""
    time.sleep(5)
    origem = "inicialização"
    while True:
        try:
            verificar_atualizacao_auto(origem)
        except Exception:
            pass
        origem = "periódica"
        time.sleep(INTERVALO_VERIFICACAO_AUTO)


def agora():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _centavos(valor):
    return int(round(float(valor or 0) * 100))


def _partes_centavos(total_cent, pessoas):
    """Divide centavos entre pessoas sem perder nem criar centavo:
    os que sobram vao para as primeiras partes (10000 em 3 =
    3334 + 3333 + 3333)."""
    base, resto = divmod(int(total_cent), int(pessoas))
    return [base + (1 if i < resto else 0) for i in range(pessoas)]


def _alocar_total_itens(itens, total_cent):
    """Rateia o total da comanda (subtotal + taxa - desconto) entre os
    itens, proporcional ao valor de cada um, em centavos exatos cuja
    soma e o total. E o valor 'a pagar' de cada item ja com a taxa de
    servico proporcional."""
    bases = [_centavos(i["preco"]) * i["qtd"] for i in itens]
    subtotal_cent = sum(bases)
    if not itens or subtotal_cent <= 0 or total_cent <= 0:
        return [0] * len(itens)
    brutos = [total_cent * b / subtotal_cent for b in bases]
    aloc = [int(b) for b in brutos]
    sobra = total_cent - sum(aloc)
    ordem = sorted(range(len(itens)),
                   key=lambda k: (-(brutos[k] - aloc[k]), k))
    for k in ordem[:sobra]:
        aloc[k] += 1
    return aloc


def _hash_conferencia(c):
    """Assinatura do conteudo que sai na conferencia (itens, pagamentos,
    taxa, mesa/grupo, dados de entrega). Se algo mudar depois da
    impressao, a assinatura muda e a conferencia fica desatualizada:
    a mesa so fecha apos imprimir uma nova."""
    dados = {
        "mesa": c.get("mesa"), "tipo": c.get("tipo") or "salao",
        "mesas_grupo": c.get("mesas_grupo") or [c.get("mesa")],
        "garcom": c.get("garcom") or "",
        "cliente_nome": c.get("cliente_nome") or "",
        "cliente_telefone": c.get("cliente_telefone") or "",
        "entrega_obs": c.get("entrega_obs") or "",
        "taxa_percent": c.get("taxa_percent"),
        "desconto": c.get("desconto") or 0,
        "itens": [[i["id"], i.get("produto_id"), i["nome"], i["preco"],
                   i["qtd"], i.get("meia") or 0, i.get("obs") or "",
                   i.get("produto2_id"), i.get("nome2") or "",
                   i.get("pago_cent") or 0]
                  for i in c.get("itens") or []],
        "pagamentos": [[pg["id"], pg["valor"]]
                       for pg in c.get("pagamentos") or []],
        "total": c.get("total_calculado"), "saldo": c.get("saldo"),
    }
    bruto = json.dumps(dados, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(bruto.encode()).hexdigest()


def comanda_dict(conn, row, taxa=None):
    # vai_cozinha = o item tem destino de impressao (foto gravada no
    # lancamento; mudar a categoria depois nao muda item ja lancado)
    itens = [dict(r) for r in conn.execute(
        "SELECT i.*, CASE WHEN i.impressora_id IS NOT NULL"
        " OR COALESCE(i.impressora_nome,'')<>'' THEN 1 ELSE 0 END"
        " AS vai_cozinha FROM itens i"
        " WHERE i.comanda_id=? ORDER BY i.id", (row["id"],))]
    pagamentos = [dict(r) for r in conn.execute(
        "SELECT * FROM pagamentos_parciais WHERE comanda_id=? ORDER BY id", (row["id"],))]
    subtotal = sum(i["preco"] * i["qtd"] for i in itens)
    d = dict(row)
    # comanda aberta usa sempre a taxa padrao atual das Configuracoes
    if taxa is not None and d["status"] == "aberta":
        d["taxa_percent"] = taxa
    d["itens"] = itens
    d["pagamentos"] = pagamentos
    d["total_pago"] = round(sum(pg["valor"] for pg in pagamentos), 2)
    d["subtotal"] = round(subtotal, 2)
    d["taxa_valor"] = round(subtotal * d["taxa_percent"] / 100.0, 2)
    d["total_calculado"] = max(0.0, round(subtotal + d["taxa_valor"] - d["desconto"], 2))
    d["saldo"] = max(0.0, round(d["total_calculado"] - d["total_pago"], 2))
    # v1.28: valor a pagar de cada item (com taxa proporcional), quanto
    # ja foi pago dele e quanto resta — tudo em centavos exatos
    d["total_cent"] = _centavos(d["total_calculado"])
    d["saldo_cent"] = _centavos(d["saldo"])
    for item, aloc in zip(itens, _alocar_total_itens(itens, d["total_cent"])):
        pago = min(max(int(item.get("pago_cent") or 0), 0), aloc)
        item["valor_total_cent"] = aloc
        item["pago_cent"] = pago
        item["restante_cent"] = aloc - pago
        item["valor_total"] = aloc / 100.0
        item["pago_valor"] = pago / 100.0
        item["restante_valor"] = (aloc - pago) / 100.0
    # v23: ultimo lancamento, para o tempo de mesa na grade
    d["ultimo_item_em"] = max((i["criado_em"] for i in itens), default=None)
    d["pendentes_cozinha"] = sum(
        1 for i in itens if not i["enviado_cozinha"] and i["vai_cozinha"])
    juntadas = []
    try:
        juntadas = [r["mesa"] for r in conn.execute(
            "SELECT mesa FROM mesas_juntadas WHERE comanda_id=? ORDER BY mesa", (row["id"],))]
    except Exception:
        juntadas = []
    d["mesas_juntadas"] = juntadas
    d["mesas_grupo"] = sorted([d["mesa"]] + juntadas)
    d["tipo"] = d.get("tipo") or "salao"
    d["rotulo"] = rotulo_mesa(d["mesa"], d["tipo"])
    d["grupo_rotulos"] = [rotulo_mesa(m, d["tipo"]) for m in d["mesas_grupo"]]
    # v7: conferencia impressa e ainda valendo para o conteudo atual?
    guardado = d.pop("conferencia_hash", "") or ""
    d["conferencia_atualizada"] = bool(guardado) and guardado == _hash_conferencia(d)
    d["conferencia_pendente"] = not d["conferencia_atualizada"]
    return d


def rotulo_mesas(c):
    if c.get("grupo_rotulos"):
        return " + ".join(c["grupo_rotulos"])
    grupo = c.get("mesas_grupo") or [c["mesa"]]
    return " + ".join(rotulo_mesa(m, c.get("tipo") or "salao") for m in grupo)


def _sessoes_bar(conn):
    return [dict(x) for x in conn.execute(
        "SELECT abertura, fechamento FROM bar_sessoes ORDER BY abertura")]


def dia_negocio(sessoes, ts):
    """Dia de faturamento: da abertura ao fechamento do bar, mesmo
    passando da meia-noite (abriu 21/12 18h, fechou 22/12 1h -> tudo
    conta para 21/12). Fora de sessao (dados antigos/sem sessao),
    vale a data do calendario."""
    if not ts:
        return ""
    for s in sessoes:
        if s["abertura"] <= ts and (not s["fechamento"] or ts <= s["fechamento"]):
            return s["abertura"][:10]
    return ts[:10]


def dia_negocio_atual(conn):
    atual = bar_sessao_atual(conn)
    if atual:
        return atual["abertura"][:10]
    ultima = conn.execute(
        "SELECT abertura, fechamento FROM bar_sessoes"
        " WHERE status='fechado' ORDER BY id DESC").fetchone()
    agora = datetime.now()
    if (ultima and ultima["fechamento"]
            and ultima["fechamento"][:10] == agora.date().isoformat()
            and agora.hour < 12):
        return ultima["abertura"][:10]
    return agora.date().isoformat()


def _pico_cozinha(conn, sessoes, inicio, fim):
    por_hora = {}
    for i in conn.execute(
            "SELECT comanda_id, qtd, criado_em FROM itens"
            " WHERE impressora_nome='Cozinha'"):
        if not inicio <= dia_negocio(sessoes, i["criado_em"]) <= fim:
            continue
        hora = (i["criado_em"] or "")[11:13] + "h"
        d = por_hora.setdefault(hora, {"hora": hora, "pedidos": set(), "itens": 0})
        d["pedidos"].add(i["comanda_id"])
        d["itens"] += i["qtd"]
    return [{"hora": h, "pedidos": len(por_hora[h]["pedidos"]),
             "itens": por_hora[h]["itens"]} for h in sorted(por_hora)]


def recebido_por_forma(conn, inicio=None, fim=None, desde=None):
    """Valor recebido, sem duplicar: pagamentos parciais contam no dia em
    que foram feitos; no fechamento conta so o saldo restante
    (total - parciais). Pagamentos novos nao tem forma (controle pela
    maquininha) e agrupam em ROTULO_RECEBIDO; formas antigas ja gravadas
    continuam aparecendo separadas nos relatorios historicos."""
    por_forma = {}
    if desde is not None:
        parciais = conn.execute(
            "SELECT forma_pagamento, SUM(valor) v FROM pagamentos_parciais"
            " WHERE criado_em>=? GROUP BY forma_pagamento", (desde,))
        fechadas = conn.execute(
            "SELECT c.total, c.forma_pagamento,"
            " COALESCE((SELECT SUM(valor) FROM pagamentos_parciais p"
            "           WHERE p.comanda_id=c.id),0) AS pago"
            " FROM comandas c WHERE c.status='fechada' AND c.fechamento>=?", (desde,))
    else:
        sessoes = _sessoes_bar(conn)
        parciais = [
            {"forma_pagamento": x["forma_pagamento"], "v": x["valor"]}
            for x in conn.execute(
                "SELECT forma_pagamento, valor, criado_em"
                " FROM pagamentos_parciais")
            if inicio <= dia_negocio(sessoes, x["criado_em"]) <= fim]
        fechadas = [
            x for x in conn.execute(
                "SELECT c.total, c.forma_pagamento, c.fechamento,"
                " COALESCE((SELECT SUM(valor) FROM pagamentos_parciais p"
                "           WHERE p.comanda_id=c.id),0) AS pago"
                " FROM comandas c WHERE c.status='fechada'")
            if inicio <= dia_negocio(sessoes, x["fechamento"]) <= fim]
    for r in parciais:
        f = (r["forma_pagamento"] or "").strip() or ROTULO_RECEBIDO
        por_forma[f] = round(por_forma.get(f, 0) + (r["v"] or 0), 2)
    for r in fechadas:
        restante = round(max(0.0, r["total"] - r["pago"]), 2)
        if restante:
            f = (r["forma_pagamento"] or "").strip() or ROTULO_RECEBIDO
            por_forma[f] = round(por_forma.get(f, 0) + restante, 2)
    return por_forma


def movimentar_estoque(conn, produto, delta, tipo, obs="", usuario="", comanda_id=None):
    novo = round((produto["estoque"] or 0) + delta, 3)
    conn.execute("UPDATE produtos SET estoque=? WHERE id=?", (novo, produto["id"]))
    conn.execute(
        "INSERT INTO estoque_mov(produto_id,nome,tipo,qtd,saldo_apos,obs,usuario,comanda_id,criado_em)"
        " VALUES(?,?,?,?,?,?,?,?,?)",
        (produto["id"], produto["nome"], tipo, delta, novo, obs, usuario, comanda_id, agora()))
    return novo


def situacao_estoque(produto):
    """Situacao visual do item: nao_controla/negativo/zerado/baixo/ok."""
    if not produto.get("controla_estoque"):
        return "nao_controla"
    estoque = produto.get("estoque") or 0
    minimo = produto.get("estoque_minimo") or 0
    if estoque < 0:
        return "negativo"
    if estoque == 0:
        return "zerado"
    if minimo > 0 and estoque <= minimo:
        return "baixo"
    return "ok"


def valor_estoque_item(produto):
    """Valor em estoque pelo custo (None sem custo cadastrado)."""
    custo = produto.get("custo") or 0
    if not custo:
        return None
    return round(max(produto.get("estoque") or 0, 0) * custo, 2)


def resumo_estoque(produtos):
    controlados = [p for p in produtos if p.get("controla_estoque")]
    return {
        "total_itens": len(produtos),
        "controlados": len(controlados),
        "baixos": sum(1 for p in controlados if situacao_estoque(p) == "baixo"),
        "zerados": sum(1 for p in controlados if situacao_estoque(p) == "zerado"),
        "negativos": sum(1 for p in controlados if situacao_estoque(p) == "negativo"),
        "alertas": sum(1 for p in controlados
                       if situacao_estoque(p) in ("baixo", "zerado", "negativo")),
        "valor_estoque": round(sum(valor_estoque_item(p) or 0
                                   for p in controlados), 2),
        "itens_com_custo": sum(1 for p in controlados if p.get("custo")),
        "vencendo_3d": sum(1 for p in produtos if p.get("validade")
                           and p["validade"] <= (date.today()
                           + timedelta(days=3)).isoformat()),
    }


def gerar_relatorio_estoque(conn, sessao, fechamento, usuario_fechamento):
    """Relatorio de estoque do periodo da sessao do bar (v8).

    Saldo inicial = saldo final - movimentacoes do periodo, calculado a
    partir do historico (estoque_mov). Se a abertura nao foi no mesmo
    dia do fechamento, a referencia passa a ser o inicio do dia do
    fechamento e isso fica registrado no relatorio."""
    abertura = sessao["abertura"]
    if abertura[:10] == fechamento[:10]:
        referencia, referencia_tipo = abertura, "abertura"
    else:
        referencia = fechamento[:10] + " 00:00:00"
        referencia_tipo = "inicio_do_dia"
    produtos = [dict(r) for r in conn.execute(
        "SELECT p.* FROM produtos p" + _JOIN_CATEGORIA
        + " WHERE p.ativo=1 AND p.controla_estoque=1"
        + _ORDEM_PRODUTOS_SQL)]
    movs = {}
    marco_id = sessao["estoque_mov_id_abertura"] \
        if "estoque_mov_id_abertura" in sessao.keys() else None
    if referencia_tipo == "abertura" and marco_id is not None:
        consulta = ("SELECT produto_id, tipo, SUM(qtd) AS total FROM estoque_mov"
                    " WHERE id>? AND criado_em<=? AND produto_id IS NOT NULL"
                    " GROUP BY produto_id, tipo")
        parametros = (marco_id, fechamento)
    else:
        consulta = ("SELECT produto_id, tipo, SUM(qtd) AS total FROM estoque_mov"
                    " WHERE criado_em>=? AND criado_em<=? AND produto_id IS NOT NULL"
                    " GROUP BY produto_id, tipo")
        parametros = (referencia, fechamento)
    for r in conn.execute(consulta, parametros):
        movs.setdefault(r["produto_id"], {})[r["tipo"]] = round(r["total"] or 0, 3)
    itens = []
    for p in produtos:
        m = movs.get(p["id"], {})
        entradas = round(m.get("entrada", 0), 3)
        saidas = round(abs(m.get("saida_venda", 0)), 3)
        ajustes = round(m.get("ajuste", 0), 3)
        outros = round(sum(v for t, v in m.items()
                           if t not in ("entrada", "saida_venda", "ajuste")), 3)
        delta = round(entradas - saidas + ajustes + outros, 3)
        saldo_final = round(p["estoque"] or 0, 3)
        itens.append({
            "produto_id": p["id"], "nome": p["nome"],
            "categoria": p["categoria"],
            "saldo_inicial": round(saldo_final - delta, 3),
            "entradas": entradas, "saidas_venda": saidas,
            "ajustes": ajustes, "outros": outros,
            "saldo_final": saldo_final,
            "estoque_minimo": p["estoque_minimo"] or 0,
            "situacao": situacao_estoque(p),
            "custo": p["custo"] or 0,
            "valor_final": valor_estoque_item(p),
            "movimentou": bool(m),
        })
    ordem_alerta = {"negativo": 0, "zerado": 1, "baixo": 2, "ok": 3}
    itens.sort(key=lambda i: (ordem_alerta.get(i["situacao"], 3),
                              not i["movimentou"], -i["saidas_venda"],
                              i["nome"].lower()))
    resumo = resumo_estoque(produtos)
    return {
        "data": abertura[:10],
        "abertura": abertura, "fechamento": fechamento,
        "referencia": referencia, "referencia_tipo": referencia_tipo,
        "usuario_fechamento": usuario_fechamento,
        "itens": itens,
        "sem_movimentacao": [i["nome"] for i in itens if not i["movimentou"]],
        "totais": {
            **resumo,
            "movimentados": sum(1 for i in itens if i["movimentou"]),
            "entradas": round(sum(i["entradas"] for i in itens), 3),
            "saidas_venda": round(sum(i["saidas_venda"] for i in itens), 3),
            "ajustes": round(sum(i["ajustes"] for i in itens), 3),
        },
    }


def _qtd(v):
    return f"{v:g}".replace(".", ",")


def texto_relatorio_estoque(cfg, rel):
    """Relatorio de estoque em texto de bobina (32 colunas)."""
    L = 32
    linhas = ["=" * L]
    nome_bar = _nome_bar(cfg)
    for parte in textwrap.wrap(nome_bar, L):
        linhas.append(parte.center(L))
    linhas.append("RELATORIO DE ESTOQUE".center(L))
    linhas.append("Fechamento do bar".center(L))
    linhas.append("=" * L)
    linhas.append(_linha_valor("Data", _fmt_data_hora(rel["abertura"])[:10], L))
    if rel["referencia_tipo"] == "abertura":
        linhas.append(_linha_valor("Saldo inicial em",
                                   _fmt_data_hora(rel["referencia"])[11:], L))
        linhas.append("(abertura do bar)")
    else:
        linhas.append("Sem abertura registrada hoje:")
        linhas.append("saldo inicial = inicio do dia")
        linhas.append(_linha_valor("Referencia",
                                   _fmt_data_hora(rel["referencia"]), L))
    linhas.append(_linha_valor("Fechamento",
                               _fmt_data_hora(rel["fechamento"])[11:], L))
    if rel.get("usuario_fechamento"):
        linhas.append(f"Fechou: {rel['usuario_fechamento']}")
    t = rel["totais"]
    linhas.append("-" * L)
    linhas.append(_linha_valor("Itens controlados", str(t["controlados"]), L))
    linhas.append(_linha_valor("Movimentados no dia", str(t["movimentados"]), L))
    linhas.append(_linha_valor("Baixos / zerados / neg.",
                               f"{t['baixos']} / {t['zerados']} / {t['negativos']}", L))
    if t["itens_com_custo"]:
        linhas.append(_linha_valor("Valor em estoque (custo)",
                                   _reais(t["valor_estoque"]), L))
    else:
        linhas.append("Valor em estoque: sem custo")
        linhas.append("cadastrado nos produtos.")
    linhas.append("-" * L)
    linhas.append("MOVIMENTACAO DO DIA")
    rotulo_situacao = {"negativo": " *** NEGATIVO", "zerado": " *** ZERADO",
                       "baixo": " * BAIXO"}
    detalhados = [i for i in rel["itens"] if i["movimentou"]]
    if detalhados:
        for i in detalhados:
            for parte in textwrap.wrap(
                    i["nome"] + rotulo_situacao.get(i["situacao"], ""), L):
                linhas.append(parte)
            linhas.append(_linha_valor(
                "  inicial -> final",
                f"{_qtd(i['saldo_inicial'])} -> {_qtd(i['saldo_final'])}", L))
            partes = []
            if i["entradas"]:
                partes.append(f"+{_qtd(i['entradas'])} entrada")
            if i["saidas_venda"]:
                partes.append(f"-{_qtd(i['saidas_venda'])} venda")
            if i["ajustes"]:
                sinal = "+" if i["ajustes"] > 0 else ""
                partes.append(f"{sinal}{_qtd(i['ajustes'])} ajuste")
            if i["outros"]:
                sinal = "+" if i["outros"] > 0 else ""
                partes.append(f"{sinal}{_qtd(i['outros'])} outro")
            if partes:
                for parte in textwrap.wrap("  " + " · ".join(partes), L,
                                           subsequent_indent="  "):
                    linhas.append(parte)
            if i["estoque_minimo"]:
                linhas.append(_linha_valor("  minimo",
                                           _qtd(i["estoque_minimo"]), L))
            if i["valor_final"] is not None:
                linhas.append(_linha_valor("  valor (custo)",
                                           _reais(i["valor_final"]), L))
    else:
        linhas.append("Nenhuma movimentacao no dia.")
    alertas = [i for i in rel["itens"] if i["situacao"] != "ok"]
    if alertas:
        linhas.append("-" * L)
        linhas.append(f"ALERTAS ({len(alertas)} itens)")
        for i in alertas:
            rotulo = {"negativo": "NEGATIVO", "zerado": "ZERADO",
                      "baixo": "BAIXO"}[i["situacao"]]
            for parte in textwrap.wrap(
                    f"{i['nome']}: {_qtd(i['saldo_final'])}"
                    f" (min {_qtd(i['estoque_minimo'])}) {rotulo}", L):
                linhas.append(parte)
    sem_mov = [i for i in rel["itens"]
               if not i["movimentou"] and i["situacao"] == "ok"]
    if sem_mov:
        linhas.append("-" * L)
        linhas.append(f"SEM MOVIMENTACAO ({len(sem_mov)} itens)")
        for i in sem_mov:
            linhas.append(_linha_valor(
                "  " + i["nome"][:20], _qtd(i["saldo_final"]), L))
    linhas.append("=" * L)
    if t["alertas"]:
        linhas.append(f"ATENCAO: {t['alertas']} item(ns) em alerta.".center(L))
    else:
        linhas.append("Estoque sem alertas.".center(L))
    linhas += ["", ""]
    return "\n".join(linhas) + "\n"


def _enviar_bytes(cfg, dados, impressora=None):
    """Envia bytes ESC/POS para uma impressora termica de rede do
    cadastro (v1.45); sem impressora informada, usa o IP legado das
    configuracoes. Retorna True se imprimiu; False se nao ha IP ou
    ela nao respondeu."""
    if impressora is not None:
        ip = (impressora.get("ip") or "").strip()
        porta_bruta = impressora.get("porta") or 9100
    else:
        ip = (cfg.get("impressora_ip") or "").strip()
        porta_bruta = cfg.get("impressora_porta") or 9100
    if not ip:
        return False
    try:
        porta = int(porta_bruta)
    except (TypeError, ValueError):
        porta = 9100
    try:
        with socket.create_connection((ip, porta), timeout=5) as s:
            s.sendall(dados)
        return True
    except OSError:
        return False


def imprimir_texto(cfg, texto, impressora=None):
    """Envia texto para a impressora termica de rede (ESC/POS, bobina).
    Retorna True se imprimiu; False se nao ha IP ou ela nao respondeu."""
    dados = b"\x1b\x40" + texto.encode("cp850", errors="replace") + b"\x1d\x56\x00"
    return _enviar_bytes(cfg, dados, impressora)


def _imprimir_principal(conn, cfg, texto):
    """Relatorio do dia sai na impressora principal (a do caixa).
    Retorna (impresso, tem_ip): tem_ip sem imprimir = nao respondeu."""
    principal = impressora_principal(conn)
    if principal:
        return (imprimir_texto(cfg, texto, principal),
                bool((principal.get("ip") or "").strip()))
    return (imprimir_texto(cfg, texto),
            bool((cfg.get("impressora_ip") or "").strip()))


def _imprimir_conferencia(conn, cfg, texto):
    """Conferencia sai na impressora escolhida em Configuracoes
    (v1.46); sem escolha (ou impressora excluida), na principal."""
    imp_id = (cfg.get("conferencia_impressora_id") or "").strip()
    if imp_id:
        row = conn.execute("SELECT * FROM impressoras WHERE id=?",
                           (imp_id,)).fetchone()
        if row:
            imp = dict(row)
            return (imprimir_texto(cfg, texto, imp),
                    bool((imp.get("ip") or "").strip()))
    return _imprimir_principal(conn, cfg, texto)


def _rotulo_mesa_cozinha(mesa, delivery=False):
    """'1' -> 'MESA 1'; '6 + 7' -> 'MESAS 6 + 7'; delivery 'D1' -> 'DELIVERY D1'."""
    mesa = str(mesa)
    if delivery:
        return "DELIVERY " + mesa
    return ("MESAS " if "+" in mesa else "MESA ") + mesa


def _linhas_cliente(cliente, largura=32):
    linhas = []
    if not cliente:
        return linhas
    if cliente.get("nome"):
        linhas += textwrap.wrap(f"Cliente: {cliente['nome']}", largura)
    if cliente.get("telefone"):
        linhas += textwrap.wrap(f"Telefone: {cliente['telefone']}", largura)
    if cliente.get("entrega_obs"):
        linhas += textwrap.wrap(f"Entrega: {cliente['entrega_obs']}", largura)
    return linhas


def _rodape_cozinha(quando):
    return quando.strftime("%d/%m %H:%M")


def nome_item(i):
    """Nome exibido: combinacao meia+meia como um item so; meia antiga
    (v9-v14, sem segunda metade) continua identificada como antes."""
    if i.get("nome2"):
        return f"Meia {i['nome']} + Meia {i['nome2']}"
    return f"Meia porção — {i['nome']}" if i.get("meia") else i["nome"]


def nome_item_cozinha(i):
    """Nome do item no pedido da cozinha, em maiusculas e com a meia
    porcao destacada no inicio: 'MEIA CALABRESA ACEBOLADA'."""
    nome = i["nome"].upper()
    if i.get("nome2"):
        return f"MEIA {nome} + MEIA {i['nome2'].upper()}"
    return "MEIA " + nome if i.get("meia") else nome


def texto_pedido(cfg, mesa, garcom, itens, quando=None, delivery=False, cliente=None, destino="Cozinha"):
    """Pedido da cozinha em texto de bobina (32 colunas), no modelo:
    nome do bar e 'Cozinha' centralizados, MESA em destaque, itens em
    maiusculas espacados, separadores '='. E o texto do fallback e a
    referencia do layout impresso na termica."""
    L = 32
    quando = quando or datetime.now()
    nome_bar = _nome_bar(cfg)
    linhas = ["=" * L]
    for parte in textwrap.wrap(nome_bar, L):
        linhas.append(parte.center(L))
    linhas.append(str(destino).center(L))
    linhas.append("=" * L)
    if delivery:
        linhas.append("*** DELIVERY ***".center(L))
        linhas.append("*** PARA ENTREGA ***".center(L))
    linhas.append(_rotulo_mesa_cozinha(mesa, delivery).center(L))
    if garcom:
        for parte in textwrap.wrap(f"Garçom: {garcom}", L):
            linhas.append(parte.center(L))
    for parte in _linhas_cliente(cliente, L):
        linhas.append(parte.center(L))
    linhas.append("=" * L)
    linhas.append("")
    for i in itens:
        # itens dentro da margem: 1 espaco de recuo e quebra alinhada
        # sob o nome (depois do "1x "), sem estourar os separadores
        for parte in textwrap.wrap(f"{i['qtd']}x {nome_item_cozinha(i)}", L - 1,
                                   subsequent_indent="    "):
            linhas.append(" " + parte)
        if i.get("obs"):
            for parte in textwrap.wrap(f"   OBS: {i['obs']}", L):
                linhas.append(parte)
        linhas.append("")
    linhas.append("=" * L)
    for parte in textwrap.wrap(_rodape_cozinha(quando), L):
        linhas.append(parte.center(L))
    linhas += ["", ""]
    return "\n".join(linhas) + "\n"


def bytes_pedido(cfg, mesa, garcom, itens, quando=None, delivery=False, cliente=None, destino="Cozinha"):
    """Mesmo layout de texto_pedido, com comandos ESC/POS: centralizacao,
    nome do bar e 'Cozinha' em tamanho normal, informativo de delivery e
    MESA/DELIVERY Dn em tamanho normal negrito (mesmo tamanho), itens em
    altura dupla."""
    L = 32
    quando = quando or datetime.now()
    nome_bar = _nome_bar(cfg)
    rotulo = _rotulo_mesa_cozinha(mesa, delivery)
    CENTER, LEFT = b"\x1ba\x01", b"\x1ba\x00"
    BOLD_ON, BOLD_OFF = b"\x1bE\x01", b"\x1bE\x00"
    ALTURA_DUPLA, TAMANHO_NORMAL = b"\x1d!\x01", b"\x1d!\x00"
    dados = bytearray(b"\x1b\x40")  # inicializa

    def linha(texto=""):
        dados.extend(texto.encode("cp850", errors="replace") + b"\n")

    dados.extend(CENTER)
    linha("=" * L)
    for parte in textwrap.wrap(nome_bar, L):
        linha(parte)
    # destino (Cozinha/Bar/...) em tamanho normal: mesmo tamanho do nome do bar
    linha(str(destino))
    linha("=" * L)
    if delivery:
        # DELIVERY, PARA ENTREGA e DELIVERY Dn todos em tamanho
        # normal negrito (mesmo tamanho), cada um em uma linha so
        dados.extend(BOLD_ON + TAMANHO_NORMAL)
        linha("*** DELIVERY ***")
        linha("*** PARA ENTREGA ***")
    dados.extend(BOLD_ON + TAMANHO_NORMAL)
    linha(rotulo)
    dados.extend(TAMANHO_NORMAL + BOLD_OFF)
    if garcom:
        # nome do garcom logo abaixo da mesa, tamanho normal
        for parte in textwrap.wrap(f"Garçom: {garcom}", L):
            linha(parte)
    for parte in _linhas_cliente(cliente, L):
        linha(parte)
    linha("=" * L)
    dados.extend(LEFT)
    linha()
    for i in itens:
        dados.extend(BOLD_ON + ALTURA_DUPLA)
        # itens dentro da margem: recuo de 1 espaco e quebra alinhada
        for parte in textwrap.wrap(f"{i['qtd']}x {nome_item_cozinha(i)}", L - 1,
                                   subsequent_indent="    "):
            linha(" " + parte)
        dados.extend(TAMANHO_NORMAL + BOLD_OFF)
        if i.get("obs"):
            for parte in textwrap.wrap(f"   OBS: {i['obs']}", L):
                linha(parte)
        linha()
    linha("=" * L)
    dados.extend(CENTER)
    for parte in textwrap.wrap(_rodape_cozinha(quando), L):
        linha(parte)
    dados.extend(LEFT)
    dados.extend(b"\n\n\x1d\x56\x00")  # avanca e corta o papel
    return bytes(dados)


def imprimir_pedido(cfg, mesa, garcom, itens, impressora=None,
                    delivery=False, cliente=None, destino="Cozinha"):
    return _enviar_bytes(cfg, bytes_pedido(cfg, mesa, garcom, itens,
                                           delivery=delivery, cliente=cliente,
                                           destino=destino), impressora)


def enviar_itens_impressoras(conn, cfg, row, itens):
    """Imprime os itens agrupados pela impressora de destino de cada
    um (foto gravada no lancamento: Cozinha, Bar, Churrascaria...).
    Cada grupo que imprime (rede) ou sai pela tela do navegador
    (impressora sem IP) e marcado como enviado; grupo cuja impressora
    nao responde continua pendente, sem segurar os outros destinos."""
    c = comanda_dict(conn, row, taxa_padrao(cfg))
    rotulo = rotulo_mesas(c)
    delivery = c["tipo"] == "delivery"
    cliente = {"nome": c.get("cliente_nome") or "",
               "telefone": c.get("cliente_telefone") or "",
               "entrega_obs": c.get("entrega_obs") or ""} if delivery else None
    grupos = {}
    for i in itens:
        chave = (i.get("impressora_id"), i.get("impressora_nome") or "Cozinha")
        grupos.setdefault(chave, []).append(i)
    enviados, falhas, grupos_resp = [], [], []
    for (imp_id, imp_nome), grupo in grupos.items():
        impressora = None
        if imp_id:
            r = conn.execute("SELECT * FROM impressoras WHERE id=?",
                             (imp_id,)).fetchone()
            impressora = dict(r) if r else None
        destino = (impressora or {}).get("nome") or imp_nome
        texto = texto_pedido(cfg, rotulo, row["garcom"], grupo,
                             delivery=delivery, cliente=cliente, destino=destino)
        tem_ip = bool(impressora and (impressora.get("ip") or "").strip())
        try:
            impresso = imprimir_pedido(cfg, rotulo, row["garcom"], grupo,
                                       impressora=impressora, delivery=delivery,
                                       cliente=cliente, destino=destino)
        except Exception:
            impresso = False
        if tem_ip and not impresso:
            falhas.append(destino)
            continue
        ids = [i["id"] for i in grupo]
        conn.execute(
            "UPDATE itens SET enviado_cozinha=1 WHERE id IN (%s)"
            % ",".join("?" * len(ids)), ids)
        itens_resp = [dict(i, nome_cozinha=nome_item_cozinha(i)) for i in grupo]
        enviados += itens_resp
        grupos_resp.append({
            "nome": destino, "impresso": impresso, "texto": texto,
            "itens": itens_resp, "delivery": delivery, "cliente": cliente,
            "mesa": row["mesa"], "garcom": row["garcom"],
            "nome_bar": _nome_bar(cfg),
            "rotulo_mesa": _rotulo_mesa_cozinha(rotulo, delivery),
            "data_hora": datetime.now().strftime("%d/%m %H:%M")})
    conn.commit()
    mensagem = ""
    if falhas:
        mensagem = ("A impressora " + ", ".join(falhas) + " nao respondeu. "
                    "Confira se ela esta ligada e toque em \"Enviar pendentes "
                    "para impressao\" — o pedido continua pendente.")
    return {
        "ok": not falhas, "impresso": bool(grupos_resp) and all(
            g["impresso"] for g in grupos_resp),
        "erro_impressora": bool(falhas), "falhas": falhas,
        "mensagem": mensagem, "delivery": delivery, "cliente": cliente,
        "mesa": row["mesa"], "garcom": row["garcom"], "itens": enviados,
        "grupos": grupos_resp,
        "texto": "\n".join(g["texto"] for g in grupos_resp),
        "nome_bar": _nome_bar(cfg),
        "rotulo_mesa": _rotulo_mesa_cozinha(rotulo, delivery),
        "data_hora": datetime.now().strftime("%d/%m %H:%M")}

def _reais(v):
    return f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _linha_valor(rotulo, valor, largura=32):
    valor = str(valor)
    espaco = largura - len(rotulo) - len(valor)
    if espaco < 1:
        return rotulo + "\n" + valor.rjust(largura)
    return rotulo + " " * espaco + valor


def texto_conferencia(cfg, c):
    """Pre-conta para o cliente conferir, em texto de bobina (32 colunas)."""
    L = 32
    linhas = ["=" * L]
    nome_bar = _nome_bar(cfg)
    for parte in textwrap.wrap(nome_bar, L):
        linhas.append(parte.center(L))
    linhas.append("CONFERENCIA".center(L))
    if c.get("tipo") == "delivery":
        linhas.append("*** DELIVERY - PARA ENTREGA ***".center(L))
    linhas.append("Nao e documento fiscal".center(L))
    linhas.append("=" * L)
    if c.get("tipo") == "delivery":
        rotulo_conf = f"Delivery {rotulo_mesas(c)}"
    elif len(c.get("mesas_grupo") or []) > 1:
        rotulo_conf = f"Mesas {rotulo_mesas(c)}"
    else:
        rotulo_conf = f"Mesa {c['mesa']}"
    linhas.append(_linha_valor(rotulo_conf,
                               datetime.now().strftime("%d/%m/%Y %H:%M"), L))
    if c.get("garcom"):
        linhas.append(f"Garcom: {c['garcom']}")
    if c.get("tipo") == "delivery":
        cliente = {"nome": c.get("cliente_nome") or "",
                   "telefone": c.get("cliente_telefone") or "",
                   "entrega_obs": c.get("entrega_obs") or ""}
        linhas += _linhas_cliente(cliente, L)
    linhas.append("-" * L)
    if c["itens"]:
        agrupados = {}
        for i in c["itens"]:
            chave = (nome_item(i), i["preco"], i.get("obs") or "")
            agrupados[chave] = agrupados.get(chave, 0) + i["qtd"]
        for (nome, preco, obs), qtd in agrupados.items():
            for parte in textwrap.wrap(f"{qtd}x {nome}", L):
                linhas.append(parte)
            linhas.append(_linha_valor(
                f"   {qtd} x {_reais(preco)}", _reais(preco * qtd), L))
            if obs:
                for parte in textwrap.wrap(f"   OBS: {obs}", L):
                    linhas.append(parte)
    else:
        linhas.append("Nenhum item lancado.")
    linhas.append("-" * L)
    linhas.append(_linha_valor("Subtotal", _reais(c["subtotal"]), L))
    taxa = c["taxa_percent"]
    taxa_txt = f"{taxa:g}".replace(".", ",")
    linhas.append(_linha_valor(f"Taxa de servico ({taxa_txt}%)",
                               _reais(c["taxa_valor"]), L))
    if c.get("desconto"):
        linhas.append(_linha_valor("Desconto", "-" + _reais(c["desconto"]), L))
    linhas.append(_linha_valor("TOTAL", _reais(c["total_calculado"]), L))
    if c["pagamentos"]:
        linhas.append("-" * L)
        linhas.append("Pagamentos ja feitos:")
        for pg in c["pagamentos"]:
            detalhe = (pg.get("detalhe") or "").strip()
            rotulo = "  Pagamento parcial"
            if detalhe:
                for parte in textwrap.wrap("  " + detalhe, L):
                    linhas.append(parte)
                rotulo = "  Pago"
            linhas.append(_linha_valor(rotulo,
                                       "-" + _reais(pg["valor"]), L))
        linhas.append(_linha_valor("Ja pago", "-" + _reais(c["total_pago"]), L))
    linhas.append("=" * L)
    linhas.append(_linha_valor("SALDO A PAGAR", _reais(c["saldo"]), L))
    linhas.append("=" * L)
    linhas.append("Confira os itens, por favor.".center(L))
    linhas.append("Obrigado pela preferencia!".center(L))
    linhas += ["", ""]
    return "\n".join(linhas) + "\n"



def bar_sessao_atual(conn):
    return conn.execute(
        "SELECT * FROM bar_sessoes WHERE status='aberto' ORDER BY id DESC").fetchone()


def bar_estado(conn):
    atual = bar_sessao_atual(conn)
    return {
        "aberto": atual is not None,
        "sessao": dict(atual) if atual else None,
    }


def _fmt_data_hora(s):
    try:
        return datetime.strptime(s, "%Y-%m-%d %H:%M:%S").strftime("%d/%m/%Y %H:%M")
    except (TypeError, ValueError):
        return s or "-"


def gerar_relatorio_dia(conn, cfg, sessao, fechamento, usuario_fechamento):
    """Relatorio do dia (periodo da sessao do bar) para conferencia."""
    abertura = sessao["abertura"]
    fechadas = [dict(r) for r in conn.execute(
        "SELECT * FROM comandas WHERE status='fechada'"
        " AND fechamento>=? AND fechamento<=? ORDER BY fechamento",
        (abertura, fechamento))]
    total_vendido = round(sum(c["total"] for c in fechadas), 2)
    # recebido sem duplicar: parciais no periodo + saldo restante das
    # fechadas (recebido_por_forma desde a abertura; o fechamento e agora)
    por_forma = recebido_por_forma(conn, desde=abertura)
    total_recebido = round(sum(por_forma.values()), 2)
    por_garcom = {}
    for c in fechadas:
        g = c["garcom"] or "(sem garcom)"
        d = por_garcom.setdefault(g, {"comandas": 0, "total": 0})
        d["comandas"] += 1
        d["total"] = round(d["total"] + c["total"], 2)
    top = [dict(r) for r in conn.execute(
        "SELECT i.nome, COALESCE(i.nome2,'') AS nome2, COALESCE(i.meia,0) AS meia,"
        " SUM(i.qtd) AS qtd, SUM(i.qtd*i.preco) AS valor"
        " FROM itens i JOIN comandas c ON c.id=i.comanda_id"
        " WHERE c.status='fechada' AND c.fechamento>=? AND c.fechamento<=?"
        " GROUP BY i.nome, COALESCE(i.nome2,''), COALESCE(i.meia,0)"
        " ORDER BY qtd DESC, valor DESC LIMIT 15",
        (abertura, fechamento))]
    for t in top:
        t["nome"] = nome_item(t)
        t["valor"] = round(t["valor"] or 0, 2)
    mesas_abertas = []
    for r in conn.execute(
            "SELECT * FROM comandas WHERE status='aberta' ORDER BY tipo, mesa"):
        c = comanda_dict(conn, r, taxa_padrao(cfg))
        mesas_abertas.append({
            "mesa": c["mesa"], "mesas_grupo": c["mesas_grupo"],
            "tipo": c["tipo"], "rotulo": rotulo_mesas(c),
            "garcom": c["garcom"], "total": c["total_calculado"],
            "ja_pago": c["total_pago"], "saldo": c["saldo"],
        })
    por_tipo = {"salao": {"comandas": 0, "total": 0.0},
                "delivery": {"comandas": 0, "total": 0.0}}
    for c in fechadas:
        t = c.get("tipo") if c.get("tipo") in por_tipo else "salao"
        por_tipo[t]["comandas"] += 1
        por_tipo[t]["total"] = round(por_tipo[t]["total"] + c["total"], 2)
    estoque_baixo = [dict(r) for r in conn.execute(
        "SELECT nome, estoque, estoque_minimo FROM produtos"
        " WHERE ativo=1 AND controla_estoque=1"
        " AND ((estoque_minimo>0 AND estoque<=estoque_minimo) OR estoque<0)"
        " ORDER BY nome")]
    # caixa do dia: o aberto agora ou o ultimo fechado que se sobrepoe
    # ao periodo da sessao do bar
    caixa = None
    cx = conn.execute(
        "SELECT * FROM caixa WHERE abertura<=?"
        " AND (fechamento IS NULL OR fechamento>=?) ORDER BY id DESC",
        (fechamento, abertura)).fetchone()
    if cx:
        movs = [dict(r) for r in conn.execute(
            "SELECT * FROM caixa_mov WHERE caixa_id=? ORDER BY id", (cx["id"],))]
        sangrias = round(sum(m["valor"] for m in movs if m["tipo"] == "sangria"), 2)
        suprimentos = round(sum(m["valor"] for m in movs if m["tipo"] == "suprimento"), 2)
        if cx["status"] == "fechado":
            esperado = cx["esperado_dinheiro"]
            contado, diferenca = cx["contado"], cx["diferenca"]
            total_caixa = cx["total_vendas"]
        else:
            total_caixa = total_recebido
            esperado = round(cx["fundo"] + total_recebido + suprimentos - sangrias, 2)
            contado = diferenca = None
        caixa = {
            "status": cx["status"], "abertura": cx["abertura"],
            "fechamento": cx["fechamento"], "fundo": cx["fundo"],
            "sangrias": sangrias, "suprimentos": suprimentos,
            "total_recebido": round(total_caixa or 0, 2),
            "esperado": round(esperado or 0, 2),
            "contado": contado, "diferenca": diferenca,
        }
    rel = {
        "data": abertura[:10],
        "abertura": abertura, "fechamento": fechamento,
        "usuario_abertura": sessao["usuario_abertura"],
        "usuario_fechamento": usuario_fechamento,
        "total_vendido": total_vendido,
        "comandas_fechadas": len(fechadas),
        "ticket_medio": round(total_vendido / len(fechadas), 2) if fechadas else 0,
        "total_recebido": total_recebido,
        "por_tipo": por_tipo,
        "por_forma_pagamento": por_forma,
        "mais_vendidos": top,
        "por_garcom": por_garcom,
        "caixa": caixa,
        "mesas_abertas": mesas_abertas,
        "estoque_baixo": estoque_baixo,
        # v8: relatorio de estoque completo do periodo, guardado junto
        "estoque": gerar_relatorio_estoque(conn, sessao, fechamento,
                                           usuario_fechamento),
    }
    return rel


def texto_relatorio_dia(cfg, rel):
    """Relatorio do dia em texto de bobina (32 colunas)."""
    L = 32
    linhas = ["=" * L]
    nome_bar = _nome_bar(cfg)
    for parte in textwrap.wrap(nome_bar, L):
        linhas.append(parte.center(L))
    linhas.append("RELATORIO DO DIA".center(L))
    linhas.append("Fechamento do bar".center(L))
    linhas.append("=" * L)
    linhas.append(_linha_valor("Data", _fmt_data_hora(rel["abertura"])[:10], L))
    linhas.append(_linha_valor("Abertura", _fmt_data_hora(rel["abertura"])[11:], L))
    linhas.append(_linha_valor("Fechamento", _fmt_data_hora(rel["fechamento"])[11:], L))
    if rel.get("usuario_abertura"):
        linhas.append(f"Abriu: {rel['usuario_abertura']}")
    if rel.get("usuario_fechamento"):
        linhas.append(f"Fechou: {rel['usuario_fechamento']}")
    linhas.append("-" * L)
    linhas.append(_linha_valor("Total vendido", _reais(rel["total_vendido"]), L))
    linhas.append(_linha_valor("Comandas fechadas", str(rel["comandas_fechadas"]), L))
    linhas.append(_linha_valor("Ticket medio", _reais(rel["ticket_medio"]), L))
    linhas.append(_linha_valor("Total recebido", _reais(rel["total_recebido"]), L))
    if rel.get("maquininha"):
        mq = rel["maquininha"]
        linhas.append(_linha_valor("Maquininha (informado)", _reais(mq["informado"]), L))
        linhas.append(_linha_valor("Diferenca maquininha", _reais(mq["diferenca"]), L))
    por_tipo = rel.get("por_tipo") or {}
    if por_tipo:
        salao = por_tipo.get("salao") or {"comandas": 0, "total": 0}
        delivery = por_tipo.get("delivery") or {"comandas": 0, "total": 0}
        linhas.append(_linha_valor(
            f"Salao ({salao['comandas']} comandas)", _reais(salao["total"]), L))
        linhas.append(_linha_valor(
            f"Delivery ({delivery['comandas']} comandas)", _reais(delivery["total"]), L))
    linhas.append("-" * L)
    linhas.append("MAIS VENDIDOS")
    if rel["mais_vendidos"]:
        for t in rel["mais_vendidos"]:
            for parte in textwrap.wrap(f"{t['qtd']}x {t['nome']}", L):
                linhas.append(parte)
            linhas.append(_linha_valor("   valor", _reais(t["valor"]), L))
    else:
        linhas.append("Nenhuma venda no dia.")
    linhas.append("-" * L)
    linhas.append("VENDAS POR GARCOM")
    if rel["por_garcom"]:
        for g, v in sorted(rel["por_garcom"].items(),
                           key=lambda kv: -kv[1]["total"]):
            for parte in textwrap.wrap(
                    f"{g} ({v['comandas']} comandas)", L):
                linhas.append(parte)
            linhas.append(_linha_valor("   total", _reais(v["total"]), L))
    else:
        linhas.append("Sem vendas por garcom.")
    linhas.append("-" * L)
    linhas.append("CAIXA DO DIA")
    cx = rel.get("caixa")
    if cx:
        linhas.append(_linha_valor("Situacao", cx["status"], L))
        linhas.append(_linha_valor("Fundo de troco", _reais(cx["fundo"]), L))
        linhas.append(_linha_valor("Suprimentos", _reais(cx["suprimentos"]), L))
        linhas.append(_linha_valor("Sangrias", "-" + _reais(cx["sangrias"]), L))
        linhas.append(_linha_valor("Esperado", _reais(cx["esperado"]), L))
        if cx.get("contado") is not None:
            linhas.append(_linha_valor("Contado", _reais(cx["contado"]), L))
            linhas.append(_linha_valor("Diferenca", _reais(cx["diferenca"] or 0), L))
        else:
            linhas.append("Caixa ainda nao conferido.")
    else:
        linhas.append("Nenhum caixa no dia.")
    linhas.append("-" * L)
    linhas.append("MESAS QUE FICARAM ABERTAS")
    if rel["mesas_abertas"]:
        for m in rel["mesas_abertas"]:
            rotulo = m.get("rotulo") or " + ".join(str(x) for x in m["mesas_grupo"])
            prefixo = "Delivery" if m.get("tipo") == "delivery" else "Mesa"
            linhas.append(_linha_valor(f"{prefixo} {rotulo} saldo", _reais(m["saldo"]), L))
            if m.get("garcom"):
                linhas.append(f"   Garcom: {m['garcom']}")
    else:
        linhas.append("Nenhuma. Todas fechadas.")
    linhas.append("-" * L)
    linhas.append("ESTOQUE BAIXO")
    if rel["estoque_baixo"]:
        for p in rel["estoque_baixo"]:
            for parte in textwrap.wrap(
                    f"{p['nome']}: {p['estoque']:g} (min {p['estoque_minimo']:g})", L):
                linhas.append(parte)
    else:
        linhas.append("Nenhum item em alerta.")
    linhas.append("=" * L)
    linhas.append("Confira os valores, por favor.".center(L))
    linhas += ["", ""]
    return "\n".join(linhas) + "\n"


ROTAS_ADMIN = (
    "/api/estoque", "/api/usuarios", "/api/caixa", "/api/relatorio",
    "/api/config", "/api/categorias",
    "/api/impressoras",
    "/api/bar", "/api/atualizacao", "/api/painel",
    "/api/comandas/cancelar",  # v2.16: cancelar comanda e so do admin
)


class Handler(BaseHTTPRequestHandler):
    server_version = "Bar"
    sys_version = ""

    def log_message(self, *args):
        pass

    def _headers_seguranca(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", "no-store")

    def send_json(self, obj, status=200, cookie=None):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self._headers_seguranca()
        self.send_header("Content-Length", str(len(body)))
        if cookie:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(body)

    def body_json(self):
        # limite de tamanho: corpo gigante nao pode travar o servidor
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise ValueError("requisicao invalida")
        if n < 0 or n > 262144:
            raise ValueError("requisicao muito grande")
        if not n:
            return {}
        try:
            dados = json.loads(self.rfile.read(n).decode("utf-8"))
        except Exception:
            raise ValueError("requisicao invalida")
        if not isinstance(dados, dict):
            raise ValueError("requisicao invalida")
        return dados

    def token(self):
        auth = self.headers.get("Authorization") or ""
        if auth.startswith("Bearer "):
            return auth[7:].strip()
        for parte in (self.headers.get("Cookie") or "").split(";"):
            parte = parte.strip()
            if parte.startswith("sessao="):
                return parte[len("sessao="):]
        return ""

    def usuario(self, conn):
        tok = self.token()
        if not tok:
            return None
        row = conn.execute(
            "SELECT u.*, s.criado_em AS sessao_criado_em,"
            " s.ultimo_acesso AS sessao_ultimo_acesso FROM sessoes s"
            " JOIN usuarios u ON u.id=s.usuario_id"
            " WHERE s.token=? AND u.ativo=1", (_hash_token(tok),)).fetchone()
        if not row:
            return None
        # sessao expira no servidor apos SESSAO_DIAS (nao so no cookie)
        try:
            criada = datetime.strptime(row["sessao_criado_em"], "%Y-%m-%d %H:%M:%S")
        except (TypeError, ValueError):
            criada = None
        if criada and datetime.now() - criada > timedelta(days=SESSAO_DIAS):
            conn.execute("DELETE FROM sessoes WHERE token=?", (_hash_token(tok),))
            conn.commit()
            return None
        # v2.10: marca atividade (no maximo 1 escrita por minuto)
        ultimo = row["sessao_ultimo_acesso"]
        try:
            ultimo_dt = datetime.strptime(ultimo, "%Y-%m-%d %H:%M:%S")
        except (TypeError, ValueError):
            ultimo_dt = None
        if not ultimo_dt or datetime.now() - ultimo_dt > timedelta(seconds=60):
            conn.execute("UPDATE sessoes SET ultimo_acesso = ? WHERE token = ?",
                         (agora(), _hash_token(tok)))
            conn.commit()
        return row

    def exige_login(self, conn, path):
        """Retorna (usuario, erro_ja_enviado)."""
        user = self.usuario(conn)
        if not user:
            self.send_json({"erro": "Faca login para continuar."}, 401)
            return None, True
        admin_only = path.startswith(ROTAS_ADMIN) or (
            path.startswith("/api/produtos") and self.command == "POST")
        if admin_only and user["perfil"] != "admin":
            self.send_json({"erro": "Acesso restrito ao administrador."}, 403)
            return None, True
        return user, False

    @staticmethod
    def user_dict(u):
        return {"id": u["id"], "nome": u["nome"], "login": u["login"], "perfil": u["perfil"]}

    def do_GET(self):
        try:
            self._do_GET()
        except (ValueError, BrokenPipeError, ConnectionResetError) as e:
            self._erro_seguro(e)

    def _erro_seguro(self, e):
        # nunca vaza detalhe interno; entrada invalida = 400 claro
        try:
            if isinstance(e, ValueError):
                self.send_json({"erro": str(e) or "requisicao invalida"}, 400)
            else:
                self.send_json({"erro": "erro interno"}, 500)
        except Exception:
            pass

    def _do_GET(self):
        parsed = urlparse(self.path)
        path, qs = parsed.path, parse_qs(parsed.query)
        if path in ("/", "/index.html"):
            html_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "index.html")
            with open(html_path, "rb") as f:
                body = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            # sem cache: atualizar o sistema nao pode ficar preso numa
            # pagina antiga guardada no navegador do celular/computador
            self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
            self._headers_seguranca()
            self.send_header("Content-Security-Policy",
                             "default-src 'self'; script-src 'unsafe-inline'; "
                             "style-src 'unsafe-inline'; img-src 'self' data:; "
                             "frame-ancestors 'none'; base-uri 'none'; "
                             "form-action 'self'")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        with _lock, db() as conn:
            if path == "/api/eu":
                user = self.usuario(conn)
                if not user:
                    return self.send_json({"erro": "sem login",
                                           "versao": VERSAO}, 401)
                return self.send_json({"usuario": self.user_dict(user),
                                       "config": _config_publica(conn, user),
                                       "versao": VERSAO,
                                       "aviso_senha_padrao": _aviso_senha_padrao(user),
                                       "atualizacao_aviso": _aviso_atualizacao_admin(conn, user),
                                       "bar": bar_estado(conn)})
            user, erro = self.exige_login(conn, path)
            if erro:
                return
            cfg = config(conn)
            if path == "/api/painel":
                # v2.0: painel inicial do admin (cards do dia)
                hoje = dia_negocio_atual(conn)
                faturamento = round(sum(recebido_por_forma(
                    conn, inicio=hoje, fim=hoje).values()), 2)
                _sessoes = _sessoes_bar(conn)
                comandas_hoje = sum(
                    1 for x in conn.execute("SELECT abertura FROM comandas")
                    if dia_negocio(_sessoes, x["abertura"]) == hoje)
                abertas = [dict(x) for x in conn.execute(
                    "SELECT * FROM comandas WHERE status='aberta'")]
                mesas_ocupadas = len(abertas)
                fila = conn.execute(
                    "SELECT COUNT(*) c FROM itens i JOIN comandas c"
                    " ON c.id=i.comanda_id WHERE c.status='aberta'"
                    " AND i.enviado_cozinha=0 AND i.impressora_id IS NOT NULL"
                ).fetchone()["c"]
                saldo_aberto = round(sum(
                    comanda_dict(conn, c, taxa=float(cfg.get("taxa_servico") or 0))["saldo"]
                    for c in abertas), 2)
                estoque_baixo = sum(
                    1 for p in conn.execute("SELECT * FROM produtos WHERE ativo=1")
                    if situacao_estoque(dict(p)) in ("baixo", "zerado", "negativo"))
                # v2.10: equipe = usuarios logados (atividade nos ultimos 15 min)
                limite = (datetime.now() - timedelta(minutes=15)).strftime(
                    "%Y-%m-%d %H:%M:%S")
                equipe_nomes = [r["nome"] for r in conn.execute(
                    "SELECT DISTINCT u.nome FROM sessoes s"
                    " JOIN usuarios u ON u.id=s.usuario_id"
                    " WHERE s.ultimo_acesso>=? ORDER BY u.nome", (limite,))]
                equipe = len(equipe_nomes)
                # v2.2: parte de baixo do painel (graficos e listas)
                from datetime import timedelta as _td
                serie = []
                for i in range(13, -1, -1):
                    dia = (date.today() - _td(days=i)).isoformat()
                    serie.append({
                        "dia": dia,
                        "receita": round(sum(recebido_por_forma(
                            conn, inicio=dia, fim=dia).values()), 2),
                        "comandas": sum(
                            1 for x in conn.execute(
                                "SELECT abertura FROM comandas")
                            if dia_negocio(_sessoes, x["abertura"]) == dia)})
                fila_estados = {
                    "aguardando": conn.execute(
                        "SELECT COUNT(*) c FROM itens i JOIN comandas c"
                        " ON c.id=i.comanda_id WHERE c.status='aberta'"
                        " AND i.pronto_em IS NULL"
                        " AND COALESCE(i.impressora_nome,'')<>''").fetchone()["c"],
                    "prontos_hoje": sum(
                        1 for x in conn.execute(
                            "SELECT pronto_em FROM itens"
                            " WHERE pronto_em IS NOT NULL")
                        if dia_negocio(_sessoes, x["pronto_em"]) == hoje)}
                pedidos = []
                for c in [x for x in conn.execute(
                        "SELECT * FROM comandas ORDER BY id DESC")
                        if dia_negocio(_sessoes, x["abertura"]) == hoje][:5]:
                    d = comanda_dict(conn, c, taxa=float(cfg.get("taxa_servico") or 0))
                    pedidos.append({
                        "id": c["id"], "rotulo": rotulo_mesa(c["mesa"], c["tipo"] or "salao"),
                        "tipo": c["tipo"] or "salao", "status": c["status"],
                        "total": d["total_calculado"], "saldo": d["saldo"]})
                producao_pendentes = []
                _tickets = {}
                for i in conn.execute(
                        "SELECT i.comanda_id, i.nome, i.nome2, i.qtd,"
                        " i.impressora_nome, i.criado_em, i.pronto_em, i.lote,"
                        " c.mesa, c.tipo FROM itens i"
                        " JOIN comandas c ON c.id=i.comanda_id"
                        " WHERE c.status='aberta' AND i.entregue_em IS NULL"
                        " AND COALESCE(i.impressora_nome,'')<>''"
                        " ORDER BY i.criado_em, i.id"):
                    chave = (i["comanda_id"], i["impressora_nome"], i["lote"] or i["criado_em"])
                    t = _tickets.setdefault(chave, {
                        "comanda_id": i["comanda_id"], "destino": i["impressora_nome"],
                        "rotulo": rotulo_mesa(i["mesa"], i["tipo"] or "salao"),
                        "tipo": i["tipo"] or "salao", "desde": i["lote"] or i["criado_em"], "quando": i["criado_em"],
                        "pronto": True, "itens": []})
                    if not i["pronto_em"]:
                        t["pronto"] = False
                    t["itens"].append(f'{i["qtd"]}x {i["nome"]}'
                                      + ((" + " + i["nome2"]) if i["nome2"] else ""))
                producao_pendentes = list(_tickets.values())
                canais = {t: sum(
                    1 for x in conn.execute(
                        "SELECT abertura, tipo FROM comandas")
                    if dia_negocio(_sessoes, x["abertura"]) == hoje
                    and (x["tipo"] or "salao") == t)
                    for t in ("salao", "delivery")}
                return self.send_json({
                    "serie_14d": serie, "fila_estados": fila_estados,
                    "pedidos_recentes": pedidos, "canais_hoje": canais,
                    "producao_pendentes": producao_pendentes,
                    "conta_pedida": conn.execute(
                        "SELECT COUNT(*) c FROM comandas WHERE status='aberta'"
                        " AND conta_pedida_em IS NOT NULL").fetchone()["c"],
                    "faturamento_hoje": faturamento,
                    "comandas_hoje": comandas_hoje,
                    "mesas_ocupadas": mesas_ocupadas,
                    "mesas_total": int(cfg.get("num_mesas") or 50)
                        + int(cfg.get("num_mesas_delivery") or 0),
                    "fila_impressao": fila,
                    "pagamentos_pendentes": mesas_ocupadas,
                    "saldo_aberto": round(saldo_aberto, 2),
                    "estoque_baixo": estoque_baixo,
                    "equipe_ativa": equipe, "equipe_nomes": equipe_nomes,
                    "bar": bar_estado(conn)})
            if path == "/api/producao":
                # v2.1: fila de producao por destino (itens lancados
                # com destino e ainda nao prontos, comandas abertas)
                rows = [dict(x) for x in conn.execute(
                    "SELECT i.id, i.comanda_id, i.nome, i.nome2, i.qtd, i.obs,"
                    " i.enviado_cozinha, i.impressora_nome, i.criado_em, i.lote,"
                    " c.mesa, c.tipo, c.garcom, c.cliente_nome"
                    " FROM itens i JOIN comandas c ON c.id=i.comanda_id"
                    " WHERE c.status='aberta' AND i.pronto_em IS NULL AND i.entregue_em IS NULL"
                    " AND COALESCE(i.impressora_nome,'')<>''"
                    " ORDER BY i.criado_em, i.id")]
                tickets = {}
                for i in rows:
                    chave = (i["comanda_id"], i["impressora_nome"], i["lote"] or i["criado_em"])
                    t = tickets.setdefault(chave, {
                        "comanda_id": i["comanda_id"],
                        "destino": i["impressora_nome"],
                        "mesa": i["mesa"], "tipo": i["tipo"],
                        "rotulo": rotulo_mesa(i["mesa"], i["tipo"] or "salao"),
                        "garcom": i["garcom"], "cliente": i["cliente_nome"],
                        "desde": i["lote"] or i["criado_em"], "quando": i["criado_em"], "itens": []})
                    nome = i["nome"] + ((" + " + i["nome2"]) if i["nome2"] else "")
                    t["itens"].append({"id": i["id"], "nome": nome,
                                       "qtd": i["qtd"], "obs": i["obs"],
                                       "impresso": bool(i["enviado_cozinha"])})
                return self.send_json({"tickets": list(tickets.values()),
                                       "agora": agora()})
            if path == "/api/mesas":
                def grade(tipo, total):
                    abertas = {}
                    for r in conn.execute(
                            "SELECT * FROM comandas WHERE status='aberta'"
                            " AND COALESCE(tipo,'salao')=?", (tipo,)):
                        abertas[r["mesa"]] = comanda_dict(conn, r, taxa_padrao(cfg))
                    juntada_com = {}
                    for r in conn.execute(
                            "SELECT j.mesa, c.mesa AS principal"
                            " FROM mesas_juntadas j JOIN comandas c ON c.id=j.comanda_id"
                            " WHERE c.status='aberta' AND j.tipo=?", (tipo,)):
                        juntada_com[r["mesa"]] = r["principal"]
                    lista = []
                    for m in range(1, total + 1):
                        base = {"mesa": m, "tipo": tipo,
                                "rotulo": rotulo_mesa(m, tipo)}
                        if m in abertas:
                            lista.append({**base, "ocupada": True, "principal": True,
                                          "juntada_com": None, "comanda": abertas[m]})
                        elif m in juntada_com:
                            principal = juntada_com[m]
                            lista.append({**base, "ocupada": True, "principal": False,
                                          "juntada_com": rotulo_mesa(principal, tipo),
                                          "comanda": abertas.get(principal)})
                        else:
                            lista.append({**base, "ocupada": False, "principal": False,
                                          "juntada_com": None, "comanda": None})
                    return lista
                return self.send_json({
                    # v23: relogio do servidor p/ o tempo de mesa na
                    # grade nao depender do relogio/fuso do celular
                    "agora": agora(),
                    "mesas": grade("salao", num_mesas(cfg)),
                    "delivery": grade("delivery", num_mesas_delivery(cfg)),
                    "taxa_padrao": taxa_padrao(cfg),
                    "bar": bar_estado(conn),
                    "impressora": bool(conn.execute(
                        "SELECT 1 FROM impressoras WHERE trim(ip)<>''"
                    ).fetchone())})
            if path == "/api/produtos":
                rows = [dict(r) for r in conn.execute(
                    "SELECT p.* FROM produtos p" + _ORDEM_PRODUTOS)]
                if user["perfil"] != "admin":
                    # garcom nao ve custo/estoque (margem e controle interno)
                    for r in rows:
                        for campo in ("custo", "estoque", "estoque_minimo",
                                      "controla_estoque"):
                            r.pop(campo, None)
                return self.send_json({
                    "produtos": rows, "categorias": categorias_list(conn),
                    # IPs das impressoras so para o admin (garcom nao ve)
                    "impressoras": (impressoras_list(conn)
                                    if user["perfil"] == "admin" else [])})
            if path == "/api/categorias":
                return self.send_json({"categorias": categorias_list(conn)})
            if path == "/api/impressoras":
                return self.send_json({"impressoras": impressoras_list(conn)})
            if path == "/api/estoque":
                rows = [dict(r) for r in conn.execute(
                    "SELECT p.* FROM produtos p" + _JOIN_CATEGORIA
                    + " WHERE p.ativo=1" + _ORDEM_PRODUTOS_SQL)]
                # vendidos nos ultimos 30 dias (ordenacao "mais vendidos")
                # meia+meia conta 0,5 para cada metade (v15)
                vendidos = {r["produto_id"]: r["qtd"] for r in conn.execute(
                    "SELECT produto_id, SUM(qtd) AS qtd FROM ("
                    " SELECT i.produto_id AS produto_id,"
                    "  i.qtd * CASE WHEN COALESCE(i.meia,0) THEN 0.5 ELSE 1 END AS qtd"
                    "  FROM itens i JOIN comandas c ON c.id=i.comanda_id"
                    "  WHERE c.status='fechada' AND i.produto_id IS NOT NULL"
                    "  AND c.fechamento>=date('now','-30 days')"
                    " UNION ALL"
                    " SELECT i.produto2_id, i.qtd * 0.5"
                    "  FROM itens i JOIN comandas c ON c.id=i.comanda_id"
                    "  WHERE c.status='fechada' AND i.produto2_id IS NOT NULL"
                    "  AND c.fechamento>=date('now','-30 days')"
                    ") GROUP BY produto_id")}
                for r in rows:
                    r["situacao"] = situacao_estoque(r)
                    r["estoque_baixo"] = r["situacao"] in ("baixo", "zerado", "negativo")
                    r["valor_estoque"] = valor_estoque_item(r)
                    r["vendidos_30d"] = round(vendidos.get(r["id"], 0) or 0, 3)
                # v25: 300 recentes p/ cobrir varios dias agrupados
                # por data na tela, sem pesar a resposta
                movs = [dict(r) for r in conn.execute(
                    "SELECT * FROM estoque_mov ORDER BY id DESC LIMIT 300")]
                resumo = resumo_estoque(rows)
                return self.send_json({
                    "produtos": rows, "movimentacoes": movs,
                    "hoje": date.today().isoformat(),
                    "alertas": resumo["alertas"], "resumo": resumo,
                    "categorias": categorias_list(conn)})
            if path == "/api/estoque/movimentacoes":
                pid = (qs.get("produto_id") or [""])[0]
                prod = conn.execute("SELECT id, nome FROM produtos WHERE id=?",
                                    (pid,)).fetchone()
                if not prod:
                    return self.send_json({"erro": "produto nao encontrado"}, 404)
                movs = [dict(r) for r in conn.execute(
                    "SELECT * FROM estoque_mov WHERE produto_id=?"
                    " ORDER BY id DESC LIMIT 100", (pid,))]
                return self.send_json({"produto": dict(prod),
                                       "hoje": date.today().isoformat(),
                                       "movimentacoes": movs})
            if path == "/api/usuarios":
                rows = [dict(r) for r in conn.execute(
                    "SELECT id,nome,login,perfil,ativo,criado_em FROM usuarios ORDER BY perfil,nome")]
                return self.send_json({"usuarios": rows})
            if path == "/api/config":
                return self.send_json({"config": cfg, "versao": VERSAO})
            if path == "/api/atualizacao":
                historico = [dict(r) for r in conn.execute(
                    "SELECT * FROM atualizacoes ORDER BY id DESC LIMIT 20")]
                return self.send_json({
                    "versao": VERSAO, "historico": historico,
                    "automatica": _auto_publico(conn),
                    "backups": _listar_backups_atualizacao()})
            if path == "/api/caixa":
                return self.send_json(self.caixa_estado(conn))
            if path == "/api/bar":
                historico = []
                for r in conn.execute(
                        "SELECT * FROM bar_sessoes WHERE status='fechado'"
                        " ORDER BY id DESC LIMIT 1000"):
                    d = dict(r)
                    try:
                        d["relatorio"] = json.loads(d.pop("relatorio_json") or "{}")
                    except ValueError:
                        d["relatorio"] = {}
                    historico.append(d)
                return self.send_json({"bar": bar_estado(conn),
                                       "historico": historico,
                                       "versao": VERSAO})
            if path == "/api/relatorio":
                hoje = date.today()
                inicio = (qs.get("inicio") or [hoje.isoformat()])[0]
                fim = (qs.get("fim") or [hoje.isoformat()])[0]
                return self.send_json(self.relatorio(conn, inicio, fim))
        return self.send_json({"erro": "rota nao encontrada"}, 404)

    def vendas_periodo(self, conn, inicio, fim):
        sessoes = _sessoes_bar(conn)
        return [dict(r) for r in conn.execute(
            "SELECT * FROM comandas WHERE status='fechada'"
            " ORDER BY fechamento")
            if inicio <= dia_negocio(sessoes, r["fechamento"]) <= fim]

    def relatorio(self, conn, inicio, fim):
        fechadas = self.vendas_periodo(conn, inicio, fim)
        por_forma = recebido_por_forma(conn, inicio, fim)
        total = round(sum(por_forma.values()), 2)
        total_fechadas = round(sum(c["total"] for c in fechadas), 2)
        por_garcom = {}
        por_tipo = {"salao": {"comandas": 0, "total": 0.0},
                    "delivery": {"comandas": 0, "total": 0.0}}
        for c in fechadas:
            g = c["garcom"] or "(sem garcom)"
            d = por_garcom.setdefault(g, {"comandas": 0, "total": 0})
            d["comandas"] += 1
            d["total"] = round(d["total"] + c["total"], 2)
            t = c.get("tipo") if c.get("tipo") in por_tipo else "salao"
            por_tipo[t]["comandas"] += 1
            por_tipo[t]["total"] = round(por_tipo[t]["total"] + c["total"], 2)
        ids = [c["id"] for c in fechadas] or [0]
        marcadores = ",".join("?" * len(ids))
        top = [dict(r) for r in conn.execute(
            "SELECT i.nome, COALESCE(i.nome2,'') AS nome2, COALESCE(i.meia,0) AS meia,"
            " SUM(i.qtd) AS qtd, SUM(i.qtd*i.preco) AS valor"
            " FROM itens i JOIN comandas c ON c.id=i.comanda_id"
            f" WHERE c.id IN ({marcadores})"
            " GROUP BY i.nome, COALESCE(i.nome2,''), COALESCE(i.meia,0)"
            " ORDER BY qtd DESC LIMIT 15",
            ids)]
        for t in top:
            t["nome"] = nome_item(t)
        # v2.18: relatorios no layout do Cardapio
        sessoes = _sessoes_bar(conn)
        diarias = {}
        horarios = {}
        for c in fechadas:
            dia = dia_negocio(sessoes, c["fechamento"])
            d = diarias.setdefault(dia, {"dia": dia, "comandas": 0, "total": 0.0})
            d["comandas"] += 1
            d["total"] = round(d["total"] + c["total"], 2)
            hora = (c["abertura"] or "")[11:13]
            if hora:
                hh = horarios.setdefault(hora, {"hora": hora + "h",
                                                "comandas": 0, "total": 0.0})
                hh["comandas"] += 1
                hh["total"] = round(hh["total"] + c["total"], 2)
        por_item = [dict(x) for x in conn.execute(
            "SELECT i.nome, COALESCE(i.nome2,'') AS nome2,"
            " COALESCE(i.meia,0) AS meia, SUM(i.qtd) AS qtd,"
            " SUM(i.qtd*i.preco) AS valor FROM itens i"
            " JOIN comandas c ON c.id=i.comanda_id"
            f" WHERE c.id IN ({marcadores})"
            " GROUP BY i.nome, COALESCE(i.nome2,''), COALESCE(i.meia,0)"
            " ORDER BY valor DESC", ids)]
        for t in por_item:
            t["nome"] = nome_item(t)
            t["valor"] = round(t["valor"], 2)
        por_categoria = [dict(x) for x in conn.execute(
            "SELECT COALESCE(p.categoria,'(sem categoria)') AS categoria,"
            " SUM(i.qtd) AS qtd, SUM(i.qtd*i.preco) AS valor FROM itens i"
            " JOIN comandas c ON c.id=i.comanda_id"
            " LEFT JOIN produtos p ON p.id=i.produto_id"
            f" WHERE c.id IN ({marcadores})"
            " GROUP BY categoria ORDER BY valor DESC", ids)]
        for t in por_categoria:
            t["valor"] = round(t["valor"], 2)
        vendidos = {t["nome"]: t["qtd"] for t in por_item}
        pouca_saida = sorted(
            ({"nome": p["nome"], "categoria": p["categoria"],
              "qtd": vendidos.get(p["nome"], 0)}
             for p in conn.execute(
                 "SELECT nome, categoria FROM produtos WHERE ativo=1")),
            key=lambda x: (x["qtd"], x["nome"]))[:15]
        return {
            "vendas_diarias": [diarias[k] for k in sorted(diarias)],
            "por_item": por_item, "por_categoria": por_categoria,
            "populares": sorted(por_item, key=lambda x: -x["qtd"])[:10],
            "pouca_saida": pouca_saida,
            "horarios_pico": [horarios[k] for k in sorted(horarios)],
            "inventarios": [
                {"id": inv["id"], "criado_em": inv["criado_em"],
                 "usuario": inv["usuario"],
                 "itens": [dict(x) for x in conn.execute(
                     "SELECT nome, categoria, sistema, contado, diferenca"
                     " FROM inventario_itens WHERE inventario_id=?"
                     " ORDER BY categoria, nome", (inv["id"],))]}
                for inv in conn.execute(
                    "SELECT * FROM inventarios WHERE EXISTS (SELECT 1 FROM"
                    " inventario_itens WHERE inventario_id=inventarios.id)"
                    " AND substr(criado_em,1,10)"
                    " BETWEEN ? AND ? ORDER BY id DESC LIMIT 60",
                    (inicio, fim))],
            "custo_estoque": [
                {"nome": p["nome"], "categoria": p["categoria"],
                 "estoque": p["estoque"], "custo": p["custo"] or 0,
                 "valor": round(max(p["estoque"] or 0, 0) * (p["custo"] or 0), 2)}
                for p in conn.execute(
                    "SELECT nome, categoria, estoque, custo FROM produtos"
                    " WHERE ativo=1 ORDER BY categoria, nome")],
            "movimentacoes_estoque": [dict(x) for x in conn.execute(
                "SELECT * FROM estoque_mov ORDER BY id DESC LIMIT 5000")
                if inicio <= dia_negocio(sessoes, x["criado_em"]) <= fim][:1000],
            "hoje": date.today().isoformat(),
            "horarios_pico_cozinha": _pico_cozinha(conn, sessoes, inicio, fim),
            "inicio": inicio, "fim": fim,
            "comandas_fechadas": len(fechadas), "total_vendido": total,
            "ticket_medio": round(total_fechadas / len(fechadas), 2) if fechadas else 0,
            "por_forma_pagamento": por_forma, "por_garcom": por_garcom,
            "por_tipo": por_tipo,
            "mais_vendidos": top, "comandas": fechadas[-100:],
        }

    def caixa_estado(self, conn):
        atual = conn.execute(
            "SELECT * FROM caixa WHERE status='aberto' ORDER BY id DESC").fetchone()
        historico = []
        for r in conn.execute(
                "SELECT * FROM caixa WHERE status='fechado' ORDER BY id DESC LIMIT 1000"):
            d = dict(r)
            movs_h = conn.execute(
                "SELECT tipo, COALESCE(SUM(valor),0) s FROM caixa_mov"
                " WHERE caixa_id=? GROUP BY tipo", (r["id"],)).fetchall()
            d["suprimentos"] = round(next((m["s"] for m in movs_h
                                           if m["tipo"] == "suprimento"), 0), 2)
            d["sangrias"] = round(next((m["s"] for m in movs_h
                                        if m["tipo"] == "sangria"), 0), 2)
            historico.append(d)
        estado = {"atual": None, "historico": historico}
        if atual:
            movs = [dict(r) for r in conn.execute(
                "SELECT * FROM caixa_mov WHERE caixa_id=? ORDER BY id", (atual["id"],))]
            vendas = [dict(r) for r in conn.execute(
                "SELECT * FROM comandas WHERE status='fechada' AND fechamento>=?",
                (atual["abertura"],))]
            por_forma = recebido_por_forma(conn, desde=atual["abertura"])
            sangrias = sum(m["valor"] for m in movs if m["tipo"] == "sangria")
            suprimentos = sum(m["valor"] for m in movs if m["tipo"] == "suprimento")
            # sem separacao por forma: conferencia pelo total recebido
            # (a quebra por forma e pelo relatorio da maquininha)
            esperado = round(atual["fundo"] + sum(por_forma.values())
                             + suprimentos - sangrias, 2)
            estado["atual"] = {
                **dict(atual), "movimentacoes": movs, "por_forma_pagamento": por_forma,
                "total_vendas": round(sum(por_forma.values()), 2),
                "comandas_fechadas": len(vendas),
                "sangrias": round(sangrias, 2), "suprimentos": round(suprimentos, 2),
                "esperado_dinheiro": esperado,
            }
        return estado

    def do_POST(self):
        try:
            self._do_POST()
        except (ValueError, BrokenPipeError, ConnectionResetError) as e:
            self._erro_seguro(e)
        except Exception:
            self._erro_seguro(RuntimeError())

    def _ler_corpo_zip(self):
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise ValueError("requisicao invalida")
        if n <= 0:
            raise ValueError("Nenhum arquivo foi enviado. Escolha o .zip da nova versao.")
        if n > LIMITE_ZIP:
            raise ValueError("O arquivo e grande demais para ser o pacote do sistema "
                             "(limite de 10 MB).")
        return self.rfile.read(n)

    def _do_POST(self):
        path = urlparse(self.path).path
        # v18: atualizador recebe o .zip cru (admin apenas). Content-Type
        # proprio (application/zip) mantem a protecao anti-CSRF: formulario
        # de outro site nao consegue enviar esse tipo sem preflight.
        if path in ("/api/atualizacao/verificar", "/api/atualizacao/aplicar"):
            if "application/zip" not in (self.headers.get("Content-Type") or ""):
                return self.send_json({"erro": "requisicao invalida"}, 400)
            with _lock, db() as conn:
                user, erro = self.exige_login(conn, path)
                if erro:
                    return
                pacote = _validar_pacote(self._ler_corpo_zip())
                versao_pacote = pacote["versao"]
                mais_nova = _comparar_versoes(versao_pacote, VERSAO) > 0
                if path == "/api/atualizacao/verificar":
                    aviso = ""
                    if not mais_nova:
                        aviso = (f"Este pacote e da versao v{_versao_exibicao(versao_pacote)}, "
                                 f"igual ou mais antiga que a instalada "
                                 f"(v{_versao_exibicao(VERSAO)}). Normalmente nao se atualiza "
                                 "para tras.")
                    return self.send_json({
                        "versao_atual": _versao_exibicao(VERSAO),
                        "versao_pacote": _versao_exibicao(versao_pacote),
                        "arquivos": sorted(pacote["arquivos"]),
                        "pode_atualizar": mais_nova, "aviso": aviso})
                forcar = (parse_qs(urlparse(self.path).query).get("forcar")
                          or [""])[0] == "1"
                if not mais_nova and not forcar:
                    return self.send_json(
                        {"erro": f"O pacote e da versao v{_versao_exibicao(versao_pacote)}, "
                                 f"igual ou mais antiga que a instalada "
                                 f"(v{_versao_exibicao(VERSAO)}), e nao foi aplicado."}, 400)
                backup_nome, backup_caminho = _backup_pre_atualizacao(conn)
                try:
                    _aplicar_arquivos(pacote["arquivos"], backup_caminho)
                except Exception:
                    _registrar_atualizacao(conn, user["nome"], VERSAO,
                                           versao_pacote, backup_nome, "falhou")
                    return self.send_json(
                        {"erro": "A atualizacao falhou no meio e os arquivos anteriores "
                                 "foram restaurados do backup. O sistema continua na "
                                 f"versao v{_versao_exibicao(VERSAO)}."}, 500)
                _registrar_atualizacao(conn, user["nome"], VERSAO,
                                       versao_pacote, backup_nome, "ok")
                reiniciando = _reiniciar_sistema()
                return self.send_json({
                    "ok": True, "de_versao": _versao_exibicao(VERSAO),
                    "para_versao": _versao_exibicao(versao_pacote),
                    "backup": backup_nome, "reiniciando": reiniciando})
        # v19: "Verificar agora" (admin) baixa da internet; roda fora do
        # lock principal para nao travar mesas/comandas durante a rede.
        # A rota comeca com /api/atualizacao, entao exige_login ja
        # devolve 403 para garcom.
        if path == "/api/atualizacao/verificar-agora":
            if "application/json" not in (self.headers.get("Content-Type") or ""):
                return self.send_json({"erro": "requisicao invalida"}, 400)
            self.body_json()
            with _lock, db() as conn:
                user, erro = self.exige_login(conn, path)
                if erro:
                    return
            return self.send_json(verificar_atualizacao_auto("manual"))
        # POST da API so em JSON: formulario de outro site nao consegue
        # disparar acao com o cookie do garcom/admin (anti-CSRF junto
        # com o SameSite=Lax do cookie)
        if "application/json" not in (self.headers.get("Content-Type") or ""):
            return self.send_json({"erro": "requisicao invalida"}, 400)
        dados = self.body_json()
        with _lock, db() as conn:
            # ---- login / logout ----
            if path == "/api/login":
                login = _txt(dados.get("login"), 60).lower()
                chave_tent = (self.client_address[0], login)
                falhas, bloqueado_ate = _tentativas_login.get(chave_tent, (0, 0))
                if time.time() < bloqueado_ate:
                    espera = int(bloqueado_ate - time.time()) + 1
                    return self.send_json(
                        {"erro": f"Muitas tentativas. Aguarde {espera} segundos "
                                 "e tente de novo."}, 429)
                user = conn.execute(
                    "SELECT * FROM usuarios WHERE lower(login)=? AND ativo=1",
                    (login,)).fetchone()
                senha_ok = confere_senha(
                    str(dados.get("senha") or "")[:200],
                    user["senha_hash"] if user else _HASH_DUMMY)
                if not user or not senha_ok:
                    falhas += 1
                    # 5 erros seguidos: trava 1 min; depois, 5 min
                    bloqueio = 0
                    if falhas >= 10:
                        bloqueio = time.time() + 300
                    elif falhas >= 5:
                        bloqueio = time.time() + 60
                    _tentativas_login[chave_tent] = (falhas, bloqueio)
                    return self.send_json(
                        {"erro": "Usuario ou senha incorretos."}, 401)
                _tentativas_login.pop(chave_tent, None)
                token = secrets.token_urlsafe(32)
                conn.execute(
                    "INSERT INTO sessoes(token,usuario_id,criado_em) VALUES(?,?,?)",
                    (_hash_token(token), user["id"], agora()))
                conn.commit()
                return self.send_json(
                    {"usuario": self.user_dict(user),
                     "config": _config_publica(conn, user),
                     "versao": VERSAO,
                     "aviso_senha_padrao": _aviso_senha_padrao(user),
                     "atualizacao_aviso": _aviso_atualizacao_admin(conn, user),
                     "bar": bar_estado(conn)},
                    cookie=(f"sessao={token}; Path=/; HttpOnly; "
                            f"SameSite=Lax; Max-Age={SESSAO_DIAS * 86400}"))
            if path == "/api/logout":
                conn.execute("DELETE FROM sessoes WHERE token=?", (_hash_token(self.token()),))
                conn.commit()
                return self.send_json({"ok": True},
                                      cookie="sessao=; Path=/; HttpOnly; Max-Age=0")
            user, erro = self.exige_login(conn, path)
            if erro:
                return
            cfg = config(conn)
            nome_user = user["nome"]

            # ---- impressoras (admin) ----
            def _dados_impressora():
                nome = _txt(dados.get("nome"), 60)
                ip = _txt(dados.get("ip"), 60)
                if not nome:
                    return None, "Informe o nome da impressora (ex.: Cozinha, Bar)."
                if ip and not all(ch.isalnum() or ch in ".-" for ch in ip):
                    return None, "IP da impressora invalido."
                try:
                    porta = int(dados.get("porta") or 9100)
                except (TypeError, ValueError):
                    return None, "Porta da impressora invalida."
                if not 1 <= porta <= 65535:
                    return None, "Porta da impressora invalida."
                return (nome, ip, porta, 1 if dados.get("principal") else 0), None

            if path == "/api/impressoras":
                vals, erro_imp = _dados_impressora()
                if erro_imp:
                    return self.send_json({"erro": erro_imp}, 400)
                if conn.execute("SELECT 1 FROM impressoras WHERE nome=?"
                                " COLLATE NOCASE", (vals[0],)).fetchone():
                    return self.send_json(
                        {"erro": "Ja existe uma impressora com esse nome."}, 400)
                if vals[3]:
                    conn.execute("UPDATE impressoras SET principal=0")
                cur = conn.execute(
                    "INSERT INTO impressoras(nome,ip,porta,principal)"
                    " VALUES(?,?,?,?)", vals)
                if not conn.execute("SELECT 1 FROM impressoras"
                                    " WHERE principal=1").fetchone():
                    conn.execute("UPDATE impressoras SET principal=1 WHERE id=?",
                                 (cur.lastrowid,))
                conn.commit()
                return self.send_json({"ok": True, "id": cur.lastrowid,
                                       "impressoras": impressoras_list(conn)})
            if path == "/api/impressoras/editar":
                imp = conn.execute("SELECT * FROM impressoras WHERE id=?",
                                   (dados.get("id"),)).fetchone()
                if not imp:
                    return self.send_json({"erro": "impressora nao encontrada"}, 404)
                vals, erro_imp = _dados_impressora()
                if erro_imp:
                    return self.send_json({"erro": erro_imp}, 400)
                existente = conn.execute(
                    "SELECT id FROM impressoras WHERE nome=? COLLATE NOCASE",
                    (vals[0],)).fetchone()
                if existente and existente["id"] != imp["id"]:
                    return self.send_json(
                        {"erro": "Ja existe uma impressora com esse nome."}, 400)
                if vals[3]:
                    conn.execute("UPDATE impressoras SET principal=0")
                conn.execute(
                    "UPDATE impressoras SET nome=?, ip=?, porta=?, principal=?"
                    " WHERE id=?", (*vals, imp["id"]))
                if not conn.execute("SELECT 1 FROM impressoras"
                                    " WHERE principal=1").fetchone():
                    conn.execute("UPDATE impressoras SET principal=1 WHERE id=?",
                                 (imp["id"],))
                conn.commit()
                return self.send_json({"ok": True,
                                       "impressoras": impressoras_list(conn)})
            if path == "/api/impressoras/principal":
                imp = conn.execute("SELECT * FROM impressoras WHERE id=?",
                                   (dados.get("id"),)).fetchone()
                if not imp:
                    return self.send_json({"erro": "impressora nao encontrada"}, 404)
                conn.execute("UPDATE impressoras SET principal=0")
                conn.execute("UPDATE impressoras SET principal=1 WHERE id=?",
                             (imp["id"],))
                conn.commit()
                return self.send_json({"ok": True,
                                       "impressoras": impressoras_list(conn)})
            if path == "/api/impressoras/excluir":
                imp = conn.execute("SELECT * FROM impressoras WHERE id=?",
                                   (dados.get("id"),)).fetchone()
                if not imp:
                    return self.send_json({"erro": "impressora nao encontrada"}, 404)
                # categorias dela passam a nao imprimir; itens pendentes
                # vao para a principal restante (nada se perde)
                conn.execute(
                    "UPDATE categorias SET impressora_id=NULL, enviar_cozinha=0"
                    " WHERE impressora_id=?", (imp["id"],))
                conn.execute(
                    "UPDATE produtos SET impressora_id=NULL WHERE impressora_id=?",
                    (imp["id"],))
                conn.execute("DELETE FROM impressoras WHERE id=?", (imp["id"],))
                if (config(conn).get("conferencia_impressora_id") or "") == str(imp["id"]):
                    _set_config(conn, "conferencia_impressora_id", "")
                if imp["principal"]:
                    conn.execute(
                        "UPDATE impressoras SET principal=1 WHERE id="
                        "(SELECT MIN(id) FROM impressoras)")
                principal = impressora_principal(conn)
                if principal:
                    conn.execute(
                        "UPDATE itens SET impressora_id=?, impressora_nome=?"
                        " WHERE impressora_id=? AND enviado_cozinha=0",
                        (principal["id"], principal["nome"], imp["id"]))
                else:
                    conn.execute(
                        "UPDATE itens SET impressora_id=NULL"
                        " WHERE impressora_id=? AND enviado_cozinha=0",
                        (imp["id"],))
                conn.commit()
                return self.send_json({"ok": True,
                                       "impressoras": impressoras_list(conn)})
            if path == "/api/impressoras/testar":
                imp = conn.execute("SELECT * FROM impressoras WHERE id=?",
                                   (dados.get("id"),)).fetchone()
                if not imp:
                    return self.send_json({"erro": "impressora nao encontrada"}, 404)
                imp = dict(imp)
                texto = ("=" * 32 + "\n" + _nome_bar(cfg).center(32) + "\n"
                         + imp["nome"].center(32) + "\n" + "=" * 32 + "\n"
                         + "TESTE DE IMPRESSAO".center(32) + "\n"
                         + datetime.now().strftime("%d/%m %H:%M").center(32)
                         + "\n" + "=" * 32 + "\n\n\n")
                impresso = imprimir_texto(cfg, texto, imp)
                tem_ip = bool((imp.get("ip") or "").strip())
                return self.send_json({
                    "ok": impresso or not tem_ip, "impresso": impresso,
                    "texto": texto, "nome": imp["nome"],
                    "mensagem": (f"Teste impresso em {imp['nome']}! 🖨️" if impresso
                                 else f"A impressora {imp['nome']} nao respondeu. "
                                      "Confira o IP, se ela esta ligada e na "
                                      "mesma rede." if tem_ip else
                                      f"{imp['nome']} esta sem IP: o teste "
                                      "saiu pela tela de impressao do navegador.")})

            # ---- categorias (admin) ----
            if path == "/api/categorias":
                nome = _txt(dados.get("nome"), 60)
                if not nome:
                    return self.send_json({"erro": "Informe o nome da categoria."}, 400)
                if categoria_canonica(conn, nome):
                    return self.send_json({"erro": "Ja existe uma categoria com esse nome."}, 400)
                imp_id = dados.get("impressora_id")
                if imp_id in (None, "", 0, "0"):
                    imp_id = None
                elif not conn.execute("SELECT 1 FROM impressoras WHERE id=?",
                                      (imp_id,)).fetchone():
                    return self.send_json({"erro": "impressora nao encontrada"}, 400)
                proxima = conn.execute(
                    "SELECT COALESCE(MAX(ordem),0)+1 n FROM categorias"
                ).fetchone()["n"]
                cur = conn.execute(
                    "INSERT INTO categorias(nome,enviar_cozinha,ordem,impressora_id)"
                    " VALUES(?,?,?,?)",
                    (nome, 1 if imp_id else 0, proxima, imp_id))
                conn.commit()
                return self.send_json({"id": cur.lastrowid, "nome": nome,
                                       "impressora_id": imp_id})
            if path == "/api/categorias/editar":
                cat = conn.execute("SELECT * FROM categorias WHERE id=?",
                                   (dados.get("id"),)).fetchone()
                if not cat:
                    return self.send_json({"erro": "categoria nao encontrada"}, 404)
                nome = (dados.get("nome") or "").strip()
                if not nome:
                    return self.send_json({"erro": "Informe o nome da categoria."}, 400)
                existente = categoria_canonica(conn, nome)
                if existente and existente.lower() != cat["nome"].lower():
                    return self.send_json({"erro": "Ja existe uma categoria com esse nome."}, 400)
                imp_id = cat["impressora_id"]
                if "impressora_id" in dados:
                    imp_id = dados.get("impressora_id")
                    if imp_id in (None, "", 0, "0"):
                        imp_id = None
                    elif not conn.execute(
                            "SELECT 1 FROM impressoras WHERE id=?",
                            (imp_id,)).fetchone():
                        return self.send_json(
                            {"erro": "impressora nao encontrada"}, 400)
                conn.execute(
                    "UPDATE categorias SET nome=?, enviar_cozinha=?,"
                    " impressora_id=? WHERE id=?",
                    (nome, 1 if imp_id else 0, imp_id, cat["id"]))
                conn.execute("UPDATE produtos SET categoria=?"
                             " WHERE categoria=? COLLATE NOCASE", (nome, cat["nome"]))
                conn.commit()
                return self.send_json({"ok": True, "nome": nome,
                                       "impressora_id": imp_id})
            if path == "/api/produtos/impressora":
                prod = conn.execute("SELECT * FROM produtos WHERE id=?",
                                    (dados.get("id"),)).fetchone()
                if not prod:
                    return self.send_json({"erro": "produto nao encontrado"}, 404)
                imp_id = dados.get("impressora_id")
                imp_nome = None
                if imp_id in (None, "", 0, "0"):
                    imp_id = None
                else:
                    imp = conn.execute("SELECT nome FROM impressoras WHERE id=?",
                                       (imp_id,)).fetchone()
                    if not imp:
                        return self.send_json({"erro": "impressora nao encontrada"}, 400)
                    imp_nome = imp["nome"]
                conn.execute("UPDATE produtos SET impressora_id=? WHERE id=?",
                             (imp_id, prod["id"]))
                conn.commit()
                return self.send_json({"ok": True, "nome": prod["nome"],
                                       "impressora_nome": imp_nome})
            if path == "/api/categorias/impressora":
                cat = conn.execute("SELECT * FROM categorias WHERE id=?",
                                   (dados.get("id"),)).fetchone()
                if not cat:
                    return self.send_json({"erro": "categoria nao encontrada"}, 404)
                imp_id = dados.get("impressora_id")
                imp_nome = None
                if imp_id in (None, "", 0, "0"):
                    imp_id = None
                else:
                    imp = conn.execute(
                        "SELECT nome FROM impressoras WHERE id=?",
                        (imp_id,)).fetchone()
                    if not imp:
                        return self.send_json(
                            {"erro": "impressora nao encontrada"}, 400)
                    imp_nome = imp["nome"]
                conn.execute(
                    "UPDATE categorias SET impressora_id=?, enviar_cozinha=?"
                    " WHERE id=?", (imp_id, 1 if imp_id else 0, cat["id"]))
                conn.commit()
                return self.send_json({"ok": True, "id": cat["id"],
                                       "nome": cat["nome"],
                                       "impressora_id": imp_id,
                                       "impressora_nome": imp_nome})
            if path == "/api/categorias/ordenar":
                # v1.37: ordem das categorias no lancar das mesas.
                direcao = dados.get("direcao")
                if direcao not in (-1, 1):
                    return self.send_json({"erro": "direcao invalida"}, 400)
                if not _mover_na_ordem(conn, "categorias",
                                       dados.get("id"), direcao):
                    return self.send_json(
                        {"erro": "categoria nao encontrada"}, 404)
                conn.commit()
                return self.send_json({"ok": True})
            if path == "/api/categorias/excluir":
                cat = conn.execute("SELECT * FROM categorias WHERE id=?",
                                   (dados.get("id"),)).fetchone()
                if not cat:
                    return self.send_json({"erro": "categoria nao encontrada"}, 404)
                em_uso = conn.execute(
                    "SELECT COUNT(*) c FROM produtos WHERE categoria=? COLLATE NOCASE",
                    (cat["nome"],)).fetchone()["c"]
                if em_uso:
                    return self.send_json(
                        {"erro": f"A categoria '{cat['nome']}' tem {em_uso} produto(s) e nao"
                                 " pode ser excluida. Mude a categoria desses produtos antes."},
                        400)
                conn.execute("DELETE FROM categorias WHERE id=?", (cat["id"],))
                conn.commit()
                return self.send_json({"ok": True})

            # ---- produtos (admin) ----
            if path == "/api/produtos":
                nome = _txt(dados.get("nome"), 120)
                if not nome:
                    return self.send_json({"erro": "nome obrigatorio"}, 400)
                categoria = categoria_canonica(conn, dados.get("categoria"))
                if not categoria:
                    return self.send_json(
                        {"erro": "Escolha uma categoria cadastrada. Se ainda nao houver"
                                 " nenhuma, cadastre a categoria primeiro."}, 400)
                estoque_ini = _num(dados.get("estoque") or 0, 0, 1000000, "estoque")
                proxima = conn.execute(
                    "SELECT COALESCE(MAX(ordem),0)+1 n FROM produtos"
                    " WHERE categoria=? COLLATE NOCASE", (categoria,)
                ).fetchone()["n"]
                cat_row = conn.execute(
                    "SELECT impressora_id FROM categorias WHERE nome=? COLLATE NOCASE",
                    (categoria,)).fetchone()
                cur = conn.execute(
                    "INSERT INTO produtos(nome,preco,categoria,custo,estoque_minimo,"
                    "controla_estoque,permite_meia,ordem,impressora_id)"
                    " VALUES(?,?,?,?,?,?,?,?,?)",
                    (nome, _num(dados.get("preco") or 0, 0, 1000000, "preco"), categoria,
                     _num(dados.get("custo") or 0, 0, 1000000, "custo"),
                     _num(dados.get("estoque_minimo") or 0, 0, 1000000, "estoque minimo"),
                     1 if dados.get("controla_estoque", True) else 0,
                     1 if dados.get("permite_meia") else 0, proxima,
                     cat_row["impressora_id"] if cat_row else None))
                if estoque_ini:
                    prod = conn.execute("SELECT * FROM produtos WHERE id=?",
                                        (cur.lastrowid,)).fetchone()
                    movimentar_estoque(conn, prod, estoque_ini, "entrada",
                                       "estoque inicial", nome_user)
                conn.commit()
                return self.send_json({"id": cur.lastrowid})
            if path == "/api/produtos/editar":
                # v19: Produtos e so cadastro do cardapio (nome, preco,
                # categoria, meia, ativo). Custo/minimo/controla sao da
                # tela Estoque: se nao vierem no pedido, ficam como
                # estao (editar preco nunca zera o estoque).
                atual_prod = conn.execute(
                    "SELECT * FROM produtos WHERE id=?",
                    (dados.get("id"),)).fetchone()
                if not atual_prod:
                    return self.send_json({"erro": "produto nao encontrado"}, 404)
                categoria = categoria_canonica(conn, dados.get("categoria"))
                if not categoria:
                    return self.send_json(
                        {"erro": "Escolha uma categoria cadastrada. Se ainda nao houver"
                                 " nenhuma, cadastre a categoria primeiro."}, 400)
                nome_ed = _txt(dados.get("nome"), 120)
                if not nome_ed:
                    return self.send_json({"erro": "nome obrigatorio"}, 400)
                ordem_ed = atual_prod["ordem"]
                if categoria.lower() != (atual_prod["categoria"] or "").lower():
                    ordem_ed = conn.execute(
                        "SELECT COALESCE(MAX(ordem),0)+1 n FROM produtos"
                        " WHERE categoria=? COLLATE NOCASE", (categoria,)
                    ).fetchone()["n"]
                conn.execute(
                    "UPDATE produtos SET nome=?, preco=?, categoria=?, ativo=?, custo=?,"
                    " estoque_minimo=?, controla_estoque=?, permite_meia=?, ordem=? WHERE id=?",
                    (nome_ed, _num(dados.get("preco") or 0, 0, 1000000, "preco"),
                     categoria,
                     1 if dados.get("ativo", True) else 0,
                     _num(dados["custo"], 0, 1000000, "custo")
                     if "custo" in dados else atual_prod["custo"],
                     _num(dados["estoque_minimo"], 0, 1000000, "estoque minimo")
                     if "estoque_minimo" in dados
                     else atual_prod["estoque_minimo"],
                     (1 if dados.get("controla_estoque") else 0)
                     if "controla_estoque" in dados
                     else atual_prod["controla_estoque"],
                     1 if dados.get("permite_meia") else 0, ordem_ed,
                     dados.get("id")))
                conn.commit()
                return self.send_json({"ok": True})
            if path == "/api/produtos/ordenar":
                # v1.37: ordem do produto dentro da categoria, que e a
                # sequencia de lancar nas mesas. Rota POST /api/produtos/*
                # ja e admin-only (exige_login).
                direcao = dados.get("direcao")
                if direcao not in (-1, 1):
                    return self.send_json({"erro": "direcao invalida"}, 400)
                prod = conn.execute("SELECT * FROM produtos WHERE id=?",
                                    (dados.get("id"),)).fetchone()
                if not prod:
                    return self.send_json(
                        {"erro": "produto nao encontrado"}, 404)
                _mover_na_ordem(conn, "produtos", prod["id"], direcao,
                                "WHERE categoria=? COLLATE NOCASE",
                                (prod["categoria"],))
                conn.commit()
                return self.send_json({"ok": True})
            if path == "/api/produtos/excluir":
                conn.execute("DELETE FROM produtos WHERE id=?", (dados.get("id"),))
                conn.commit()
                return self.send_json({"ok": True})
            if path == "/api/produtos/esgotado-hoje":
                # v23: "acabou hoje" — admin marca/desmarca o item como
                # esgotado do dia (Cadastros > Produtos e tela Estoque).
                # Nao desativa o cadastro nem mexe no estoque; volta
                # sozinho ao fechar o bar. Rota POST /api/produtos/* ja
                # e admin-only (exige_login).
                prod = conn.execute("SELECT * FROM produtos WHERE id=?",
                                    (dados.get("id"),)).fetchone()
                if not prod:
                    return self.send_json({"erro": "produto nao encontrado"}, 404)
                esgotado = 1 if dados.get("esgotado") else 0
                conn.execute("UPDATE produtos SET esgotado_hoje=? WHERE id=?",
                             (esgotado, prod["id"]))
                conn.commit()
                return self.send_json({"ok": True, "id": prod["id"],
                                       "nome": prod["nome"],
                                       "esgotado_hoje": esgotado})

            # ---- estoque (admin) ----
            if path == "/api/estoque/inventario/iniciar":
                cur = conn.execute(
                    "INSERT INTO inventarios(criado_em, usuario) VALUES(?,?)",
                    (agora(), nome_user))
                conn.commit()
                return self.send_json({"ok": True, "inventario_id": cur.lastrowid})
            if path == "/api/estoque/inventario/item":
                prod = conn.execute("SELECT * FROM produtos WHERE id=?",
                                    (dados.get("produto_id"),)).fetchone()
                inv = conn.execute("SELECT * FROM inventarios WHERE id=?",
                                   (dados.get("inventario_id"),)).fetchone()
                if not prod or not inv:
                    return self.send_json({"erro": "inventario ou produto nao encontrado"}, 404)
                contado = _num(dados.get("contado"), 0, 1000000, "contado")
                anterior = conn.execute(
                    "SELECT * FROM inventario_itens WHERE inventario_id=?"
                    " AND produto_id=?", (inv["id"], prod["id"])).fetchone()
                sistema = anterior["sistema"] if anterior else (prod["estoque"] or 0)
                conn.execute(
                    "INSERT INTO inventario_itens(inventario_id, produto_id,"
                    " nome, categoria, sistema, contado, diferenca, criado_em)"
                    " VALUES(?,?,?,?,?,?,?,?)"
                    " ON CONFLICT(inventario_id, produto_id) DO UPDATE SET"
                    " contado=excluded.contado, diferenca=excluded.diferenca,"
                    " criado_em=excluded.criado_em",
                    (inv["id"], prod["id"], prod["nome"], prod["categoria"],
                     sistema, contado, round(contado - sistema, 3), agora()))
                movimentar_estoque(conn, prod, round(contado - (prod["estoque"] or 0), 3),
                                   "ajuste", f"inventario #{inv['id']}", nome_user)
                conn.commit()
                return self.send_json({"ok": True, "estoque": contado,
                                       "diferenca": round(contado - sistema, 3)})
            if path == "/api/estoque/editar":
                # v19: dados de quantidade ficam na tela Estoque (custo,
                # minimo, controla ou nao). Nao mexe em preco/categoria.
                prod = conn.execute("SELECT * FROM produtos WHERE id=?",
                                    (dados.get("produto_id"),)).fetchone()
                if not prod:
                    return self.send_json({"erro": "produto nao encontrado"}, 404)
                conn.execute(
                    "UPDATE produtos SET custo=?, estoque_minimo=?,"
                    " controla_estoque=?, validade=? WHERE id=?",
                    (_num(dados["custo"], 0, 1000000, "custo")
                     if "custo" in dados else prod["custo"],
                     _num(dados["estoque_minimo"], 0, 1000000, "estoque minimo")
                     if "estoque_minimo" in dados else prod["estoque_minimo"],
                     (1 if dados.get("controla_estoque") else 0)
                     if "controla_estoque" in dados
                     else prod["controla_estoque"],
                     (dados.get("validade") or None)
                     if "validade" in dados else prod["validade"],
                     prod["id"]))
                conn.commit()
                return self.send_json({"ok": True})
            if path == "/api/estoque/movimentar":
                prod = conn.execute("SELECT * FROM produtos WHERE id=?",
                                    (dados.get("produto_id"),)).fetchone()
                if not prod:
                    return self.send_json({"erro": "produto nao encontrado"}, 404)
                tipo = dados.get("tipo") or "entrada"
                qtd = _num(dados.get("qtd") or 0, 0, 1000000, "quantidade")
                if tipo == "entrada":
                    if qtd <= 0:
                        return self.send_json({"erro": "quantidade deve ser positiva"}, 400)
                    delta = qtd
                elif tipo == "ajuste":
                    delta = round(qtd - (prod["estoque"] or 0), 3)  # qtd = saldo correto
                else:
                    return self.send_json({"erro": "tipo invalido"}, 400)
                saldo = movimentar_estoque(conn, prod, delta, tipo,
                                           _txt(dados.get("obs"), 200), nome_user)
                conn.commit()
                return self.send_json({"ok": True, "estoque": saldo})

            if path == "/api/produtos/reajustar":
                # v2.4: reajuste percentual de precos (tudo ou categoria)
                pct = _num(dados.get("percentual") or 0, -90, 500, "percentual")
                if not pct:
                    return self.send_json({"erro": "informe o percentual"}, 400)
                categoria = _txt(dados.get("categoria"), 80)
                sql = "UPDATE produtos SET preco=ROUND(preco*(1+?/100.0),2)"
                params = [pct]
                if categoria:
                    sql += " WHERE categoria=?"
                    params.append(categoria)
                cur = conn.execute(sql, params)
                conn.commit()
                return self.send_json({"ok": True, "atualizados": cur.rowcount})

            # ---- usuarios (admin) ----
            if path == "/api/usuarios":
                login = _txt(dados.get("login"), 60).lower()
                if not login or not dados.get("senha"):
                    return self.send_json({"erro": "login e senha obrigatorios"}, 400)
                erro_senha = _senha_valida(dados.get("senha"))
                if erro_senha:
                    return self.send_json({"erro": erro_senha}, 400)
                perfil = dados.get("perfil") if dados.get("perfil") in ("admin", "garcom") else "garcom"
                try:
                    cur = conn.execute(
                        "INSERT INTO usuarios(nome,login,senha_hash,perfil,criado_em)"
                        " VALUES(?,?,?,?,?)",
                        ((dados.get("nome") or login).strip(), login,
                         hash_senha(dados["senha"]), perfil, agora()))
                except sqlite3.IntegrityError:
                    return self.send_json({"erro": "ja existe usuario com esse login"}, 400)
                conn.commit()
                return self.send_json({"id": cur.lastrowid})
            if path == "/api/usuarios/editar":
                alvo = conn.execute("SELECT * FROM usuarios WHERE id=?",
                                    (dados.get("id"),)).fetchone()
                if not alvo:
                    return self.send_json({"erro": "usuario nao encontrado"}, 404)
                perfil = dados.get("perfil") if dados.get("perfil") in ("admin", "garcom") else alvo["perfil"]
                if alvo["id"] == user["id"] and perfil != "admin":
                    return self.send_json(
                        {"erro": "Voce nao pode rebaixar o proprio usuario."}, 400)
                # v1.50: sem desativar; quem sai e excluido (rota abaixo)
                conn.execute("UPDATE usuarios SET nome=?, perfil=? WHERE id=?",
                             ((dados.get("nome") or alvo["nome"]).strip(), perfil, alvo["id"]))
                if dados.get("senha"):
                    erro_senha = _senha_valida(dados.get("senha"))
                    if erro_senha:
                        return self.send_json({"erro": erro_senha}, 400)
                    conn.execute("UPDATE usuarios SET senha_hash=? WHERE id=?",
                                 (hash_senha(dados["senha"]), alvo["id"]))
                    conn.execute("DELETE FROM sessoes WHERE usuario_id=? AND token<>?",
                                 (alvo["id"], _hash_token(self.token())))
                conn.commit()
                return self.send_json({"ok": True})
            if path == "/api/usuarios/excluir":
                # v1.50: excluir substitui desativar (mais seguro: o
                # login deixa de existir e as sessoes caem na hora).
                # Historico de comandas guarda o nome do garcom.
                alvo = conn.execute("SELECT * FROM usuarios WHERE id=?",
                                    (dados.get("id"),)).fetchone()
                if not alvo:
                    return self.send_json({"erro": "usuario nao encontrado"}, 404)
                if alvo["login"] == "admin":
                    return self.send_json(
                        {"erro": "O admin principal nao pode ser excluido."}, 400)
                if alvo["id"] == user["id"]:
                    return self.send_json(
                        {"erro": "Voce nao pode excluir o proprio usuario."}, 400)
                if alvo["perfil"] == "admin":
                    admins = conn.execute(
                        "SELECT COUNT(*) c FROM usuarios WHERE perfil='admin' AND ativo=1"
                    ).fetchone()["c"]
                    if admins <= 1:
                        return self.send_json(
                            {"erro": "Este e o unico administrador; crie outro antes de excluir."}, 400)
                conn.execute("DELETE FROM sessoes WHERE usuario_id=?", (alvo["id"],))
                conn.execute("DELETE FROM usuarios WHERE id=?", (alvo["id"],))
                conn.commit()
                return self.send_json({"ok": True})

            if path == "/api/producao/entregue":
                # v2.3: baixa do painel inicial (entregue na mesa)
                cur = conn.execute(
                    "UPDATE itens SET entregue_em=?,"
                    " pronto_em=COALESCE(pronto_em, ?) WHERE comanda_id=?"
                    " AND impressora_nome=? AND entregue_em IS NULL"
                    + (" AND COALESCE(lote, criado_em)=?" if dados.get("desde") else ""),
                    (agora(), agora(), dados.get("comanda_id"),
                     dados.get("destino"))
                    + ((dados.get("desde"),) if dados.get("desde") else ()))
                conn.commit()
                return self.send_json({"ok": True, "entregues": cur.rowcount})
            if path == "/api/producao/pronto":
                cur = conn.execute(
                    "UPDATE itens SET pronto_em=? WHERE comanda_id=?"
                    " AND impressora_nome=? AND pronto_em IS NULL"
                    + (" AND COALESCE(lote, criado_em)=?" if dados.get("desde") else ""),
                    (agora(), dados.get("comanda_id"), dados.get("destino"))
                    + ((dados.get("desde"),) if dados.get("desde") else ()))
                conn.commit()
                return self.send_json({"ok": True, "prontos": cur.rowcount})

            # ---- caixa (admin) ----
            if path == "/api/caixa/abrir":
                if conn.execute("SELECT 1 FROM caixa WHERE status='aberto'").fetchone():
                    return self.send_json({"erro": "Ja existe um caixa aberto."}, 400)
                conn.execute(
                    "INSERT INTO caixa(abertura,fundo,usuario_abertura) VALUES(?,?,?)",
                    (agora(), _num(dados.get("fundo") or 0, 0, 10000000, "fundo"), nome_user))
                conn.commit()
                return self.send_json(self.caixa_estado(conn))
            if path == "/api/caixa/movimentar":
                if dados.get("tipo") == "sangria" and not dados.get("confirmar"):
                    cx_atual = self.caixa_estado(conn)["atual"]
                    if cx_atual and _num(dados.get("valor") or 0, 0, 1000000, "valor") > cx_atual["esperado_dinheiro"]:
                        return self.send_json({"precisa_confirmacao": True,
                            "mensagem": "A sangria e maior que o dinheiro esperado no caixa ("
                            + _reais(cx_atual["esperado_dinheiro"]) + "). Registrar mesmo assim?"})
                atual = conn.execute(
                    "SELECT * FROM caixa WHERE status='aberto'").fetchone()
                tipo = dados.get("tipo")
                valor = _num(dados.get("valor") or 0, 0, 10000000, "valor")
                if not atual:
                    return self.send_json({"erro": "Nenhum caixa aberto."}, 400)
                if tipo not in ("sangria", "suprimento") or valor <= 0:
                    return self.send_json({"erro": "tipo ou valor invalido"}, 400)
                conn.execute(
                    "INSERT INTO caixa_mov(caixa_id,tipo,valor,obs,usuario,criado_em)"
                    " VALUES(?,?,?,?,?,?)",
                    (atual["id"], tipo, valor, _txt(dados.get("obs"), 200),
                     nome_user, agora()))
                conn.commit()
                return self.send_json(self.caixa_estado(conn))
            if path == "/api/caixa/fechar":
                estado = self.caixa_estado(conn)
                if not estado["atual"]:
                    return self.send_json({"erro": "Nenhum caixa aberto."}, 400)
                atual = estado["atual"]
                contado = dados.get("contado")
                contado = (_num(contado, 0, 10000000, "valor contado")
                           if contado not in (None, "") else None)
                diferenca = (round(contado - atual["esperado_dinheiro"], 2)
                             if contado is not None else None)
                conn.execute(
                    "UPDATE caixa SET status='fechado', fechamento=?, usuario_fechamento=?,"
                    " total_vendas=?, esperado_dinheiro=?, contado=?, diferenca=?, obs=?"
                    " WHERE id=?",
                    (agora(), nome_user, atual["total_vendas"], atual["esperado_dinheiro"],
                     contado, diferenca, _txt(dados.get("obs"), 200), atual["id"]))
                conn.commit()
                backup_diario()
                return self.send_json(self.caixa_estado(conn))

            # ---- v19: chave da auto-atualizacao (admin) ----
            if path == "/api/atualizacao/automatica":
                ligada = bool(dados.get("ligada"))
                _set_config(conn, "atualizacao_automatica",
                            "1" if ligada else "0")
                conn.commit()
                if ligada:
                    # ligar ja dispara uma verificacao em segundo plano
                    threading.Thread(
                        target=verificar_atualizacao_auto,
                        args=("ao ligar",), daemon=True).start()
                return self.send_json({"ok": True,
                                       "automatica": _auto_publico(conn)})

            # ---- atualizador: restaurar backup (admin) ----
            if path == "/api/atualizacao/restaurar":
                nome_backup = _txt(dados.get("backup"), 120)
                if not re.fullmatch(r"atualizacao-[A-Za-z0-9_.-]+", nome_backup):
                    return self.send_json({"erro": "backup invalido"}, 400)
                pasta_backups = os.path.realpath(os.path.join(BASE_DIR, "backups"))
                origem = os.path.realpath(os.path.join(pasta_backups, nome_backup))
                if os.path.dirname(origem) != pasta_backups or not os.path.isdir(origem):
                    return self.send_json({"erro": "backup nao encontrado"}, 404)
                arquivos = {}
                for arq in ARQUIVOS_SISTEMA:
                    caminho = os.path.join(origem, arq)
                    if os.path.isfile(caminho):
                        with open(caminho, "rb") as f:
                            arquivos[arq] = f.read()
                if not all(a in arquivos for a in ARQUIVOS_OBRIGATORIOS):
                    return self.send_json(
                        {"erro": "Esse backup esta incompleto e nao pode ser restaurado."},
                        400)
                try:
                    app_txt = arquivos["app.py"].decode("utf-8")
                    compile(app_txt, "app.py", "exec")
                except Exception:
                    return self.send_json(
                        {"erro": "Esse backup esta com o programa danificado e nao "
                                 "foi restaurado."}, 400)
                m = re.search(r'^VERSAO\s*=\s*"(\d+(?:\.\d+)*)"', app_txt, re.M)
                versao_backup = m.group(1) if m else "?"
                # backup do estado atual antes de restaurar (da para voltar)
                backup_nome, backup_caminho = _backup_pre_atualizacao(
                    conn, "antes-de-restaurar")
                try:
                    _aplicar_arquivos(arquivos, backup_caminho)
                except Exception:
                    _registrar_atualizacao(conn, nome_user, VERSAO,
                                           versao_backup, backup_nome,
                                           "restauracao falhou")
                    return self.send_json(
                        {"erro": "A restauracao falhou e os arquivos atuais foram "
                                 "mantidos."}, 500)
                _registrar_atualizacao(conn, nome_user, VERSAO, versao_backup,
                                       backup_nome, "restaurado")
                reiniciando = _reiniciar_sistema()
                return self.send_json({
                    "ok": True, "de_versao": _versao_exibicao(VERSAO),
                    "para_versao": _versao_exibicao(versao_backup),
                    "backup": backup_nome, "reiniciando": reiniciando,
                    "obs": "So os arquivos do programa foram restaurados; "
                           "o banco de dados atual foi mantido."})

            # ---- configuracoes (admin) ----
            if path == "/api/config":
                limites = {"num_mesas": (1, 500), "num_mesas_delivery": (0, 200),
                           "taxa_servico": (0, 100), "impressora_porta": (1, 65535)}
                if "nome_bar" in dados and not _txt(dados["nome_bar"], 120):
                    return self.send_json(
                        {"erro": "Informe o nome do bar."}, 400)
                for chave in CONFIG_PADRAO:
                    if chave in dados:
                        valor = _txt(dados[chave], 120)
                        if chave in limites:
                            lo, hi = limites[chave]
                            valor = str(_num(valor or 0, lo, hi, chave))
                            if chave != "taxa_servico":
                                valor = str(int(float(valor)))
                        if chave == "atualizacao_automatica":
                            valor = "1" if valor not in ("0", "", "false") else "0"
                        if chave == "impressora_ip" and valor and not all(
                                c.isalnum() or c in ".-" for c in valor):
                            return self.send_json(
                                {"erro": "IP da impressora invalido"}, 400)
                        _set_config(conn, chave, valor)
                conn.commit()
                return self.send_json({"config": config(conn)})

            # ---- abrir / fechar o bar (admin) ----
            if path == "/api/bar/abrir":
                if bar_sessao_atual(conn):
                    return self.send_json({"erro": "O bar ja esta aberto."}, 400)
                marco = conn.execute(
                    "SELECT COALESCE(MAX(id),0) m FROM estoque_mov").fetchone()["m"]
                cur = conn.execute(
                    "INSERT INTO bar_sessoes(abertura,usuario_abertura,status,"
                    "estoque_mov_id_abertura) VALUES(?,?,'aberto',?)",
                    (agora(), nome_user, marco))
                conn.commit()
                return self.send_json({"ok": True, "bar": bar_estado(conn),
                                       "sessao_id": cur.lastrowid})
            if path == "/api/bar/fechar":
                sessao = bar_sessao_atual(conn)
                if not sessao:
                    return self.send_json({"erro": "O bar ja esta fechado."}, 400)
                abertas = []
                for r in conn.execute(
                        "SELECT * FROM comandas WHERE status='aberta' ORDER BY tipo, mesa"):
                    c = comanda_dict(conn, r, taxa_padrao(cfg))
                    abertas.append({"mesa": c["mesa"], "tipo": c["tipo"],
                                    "mesas_grupo": c["mesas_grupo"],
                                    "rotulo": rotulo_mesas(c),
                                    "garcom": c["garcom"],
                                    "saldo": c["saldo"]})
                if abertas and not dados.get("confirmar"):
                    rotulos = ", ".join(a["rotulo"] for a in abertas)
                    return self.send_json({
                        "precisa_confirmacao": True,
                        "mesas_abertas": abertas,
                        "mensagem": (f"Ainda ha mesa(s) aberta(s): {rotulos}. "
                                     "Fechar o bar mesmo assim? As comandas "
                                     "continuam abertas para o proximo dia."),
                    })
                fechamento = agora()
                rel = gerar_relatorio_dia(conn, cfg, sessao, fechamento, nome_user)
                if dados.get("maquininha") is not None:
                    maq = _num(dados["maquininha"], 0, 10000000, "maquininha")
                    rel["maquininha"] = {"informado": maq,
                        "total_recebido": rel["total_recebido"],
                        "diferenca": round(maq - rel["total_recebido"], 2)}
                rel_estoque = rel["estoque"]
                texto_estoque = texto_relatorio_estoque(cfg, rel_estoque)
                # impressao e historico levam os dois relatorios juntos
                texto = texto_relatorio_dia(cfg, rel) + "\n" + texto_estoque
                # v23: "acabou hoje" vale so para o dia: ao fechar o
                # bar, todos os itens voltam a ficar disponiveis
                conn.execute("UPDATE produtos SET esgotado_hoje=0"
                             " WHERE esgotado_hoje<>0")
                conn.execute(
                    "UPDATE bar_sessoes SET status='fechado', fechamento=?,"
                    " usuario_fechamento=?, relatorio_json=?, relatorio_texto=?,"
                    " relatorio_estoque_json=?, relatorio_estoque_texto=?"
                    " WHERE id=? AND status='aberto'",
                    (fechamento, nome_user,
                     json.dumps(rel, ensure_ascii=False), texto,
                     json.dumps(rel_estoque, ensure_ascii=False), texto_estoque,
                     sessao["id"]))
                conn.commit()
                backup_diario()
                # v19: atualizacao pendente entra agora que o bar fechou
                # (thread apos a resposta; reconfere a seguranca la)
                estado_auto = _auto_estado(conn)
                pendente_auto = estado_auto["pendente_versao"]
                aplicar_pendente = bool(
                    pendente_auto
                    and _comparar_versoes(pendente_auto, VERSAO) > 0
                    and _auto_ligada(conn)
                    and os.path.isdir(_pasta_pendente()))
                impresso, tem_ip = _imprimir_principal(conn, cfg, texto)
                erro_impressora = bool(tem_ip and not impresso)
                if aplicar_pendente:
                    aplicar_pendente_ao_fechar_bar()
                return self.send_json({
                    "ok": True, "bar": bar_estado(conn),
                    "atualizacao": {
                        "pendente_versao": pendente_auto,
                        "aplicando": aplicar_pendente,
                    },
                    "relatorio": rel, "texto": texto,
                    "relatorio_estoque": rel_estoque,
                    "texto_estoque": texto_estoque,
                    "impresso": impresso, "erro_impressora": erro_impressora,
                    "mensagem": ("Bar fechado, mas a impressora nao respondeu. "
                                 "O relatorio ficou guardado e pode ser "
                                 "impresso pelo navegador."
                                 if erro_impressora else "Bar fechado."),
                })

            # ---- comandas (admin e garcom) ----
            if path == "/api/comandas/abrir":
                mesa = int(dados.get("mesa") or 0)
                tipo = dados.get("tipo") if dados.get("tipo") in ("salao", "delivery") else "salao"
                limite = num_mesas_delivery(cfg) if tipo == "delivery" else num_mesas(cfg)
                if not 1 <= mesa <= limite:
                    return self.send_json({"erro": "mesa invalida"}, 400)
                existente = conn.execute(
                    "SELECT * FROM comandas WHERE mesa=? AND COALESCE(tipo,'salao')=?"
                    " AND status='aberta'", (mesa, tipo)).fetchone()
                if not existente:
                    existente = conn.execute(
                        "SELECT c.* FROM mesas_juntadas j JOIN comandas c ON c.id=j.comanda_id"
                        " WHERE j.mesa=? AND j.tipo=? AND c.status='aberta'",
                        (mesa, tipo)).fetchone()
                if existente:
                    return self.send_json({"comanda": comanda_dict(conn, existente, taxa_padrao(cfg))})
                if not bar_sessao_atual(conn):
                    return self.send_json(
                        {"erro": "Bar fechado. Peca ao administrador para "
                                 "abrir o bar antes de abrir mesas."}, 400)
                cur = conn.execute(
                    "INSERT INTO comandas(mesa,tipo,garcom,usuario_id,abertura,taxa_percent,"
                    "cliente_nome,cliente_telefone,entrega_obs)"
                    " VALUES(?,?,?,?,?,?,?,?,?)",
                    (mesa, tipo, nome_user, user["id"], agora(), taxa_padrao(cfg),
                     _txt(dados.get("cliente_nome"), 120),
                     _txt(dados.get("cliente_telefone"), 30),
                     _txt(dados.get("entrega_obs"), 300)))
                conn.commit()
                row = conn.execute("SELECT * FROM comandas WHERE id=?", (cur.lastrowid,)).fetchone()
                return self.send_json({"comanda": comanda_dict(conn, row, taxa_padrao(cfg))})
            if path == "/api/comandas/cliente":
                row = conn.execute("SELECT * FROM comandas WHERE id=?",
                                   (dados.get("comanda_id"),)).fetchone()
                if not row or row["status"] != "aberta":
                    return self.send_json({"erro": "comanda nao esta aberta"}, 400)
                conn.execute(
                    "UPDATE comandas SET cliente_nome=?, cliente_telefone=?,"
                    " entrega_obs=? WHERE id=?",
                    (_txt(dados.get("cliente_nome"), 120),
                     _txt(dados.get("cliente_telefone"), 30),
                     _txt(dados.get("entrega_obs"), 300), row["id"]))
                conn.commit()
                row = conn.execute("SELECT * FROM comandas WHERE id=?", (row["id"],)).fetchone()
                return self.send_json({"comanda": comanda_dict(conn, row, taxa_padrao(cfg))})
            if path == "/api/comandas/lancar":
                # v11: confirma a selecao inteira de uma vez — lanca os
                # itens na comanda E ja envia para a cozinha os de
                # categorias que enviam (so os recem-lancados; pendencias
                # antigas continuam no botao manual de pendentes). Se a
                # impressora falhar, os itens ficam lancados e pendentes.
                if not bar_sessao_atual(conn):
                    return self.send_json(
                        {"erro": "Bar fechado. Nao da para lancar itens; "
                                 "peca ao administrador para abrir o bar."}, 400)
                cid = dados.get("comanda_id")
                row = conn.execute(
                    "SELECT * FROM comandas WHERE id=? AND status='aberta'",
                    (cid,)).fetchone()
                if not row:
                    return self.send_json(
                        {"erro": "Esta comanda já foi fechada ou cancelada. "
                                 "Volte às mesas e abra a mesa de novo se precisar."}, 400)
                entradas = dados.get("itens") or []
                if not isinstance(entradas, list) or not entradas or len(entradas) > 200:
                    return self.send_json(
                        {"erro": "Selecione ao menos um item para lançar."}, 400)
                # valida tudo antes de gravar: ou lanca a selecao
                # inteira, ou nao lanca nada
                validados = []
                for e in entradas:
                    if not isinstance(e, dict):
                        return self.send_json({"erro": "item invalido"}, 400)
                    prod = conn.execute("SELECT * FROM produtos WHERE id=?",
                                        (e.get("produto_id"),)).fetchone()
                    if not prod:
                        return self.send_json(
                            {"erro": "produto nao encontrado"}, 404)
                    # v15: meia so em combinacao meia+meia (duas metades
                    # completam uma porcao); meia sozinha nao lanca mais
                    prod2 = None
                    if e.get("produto2_id") is not None:
                        prod2 = conn.execute(
                            "SELECT * FROM produtos WHERE id=?",
                            (e.get("produto2_id"),)).fetchone()
                        if not prod2:
                            return self.send_json(
                                {"erro": "produto nao encontrado"}, 404)
                    # v23: item marcado "acabou hoje" nao lanca, nem
                    # inteiro nem como metade do meia+meia (servidor
                    # barra mesmo com tela antiga/desatualizada)
                    for _p in (prod, prod2):
                        if _p is not None and _p["esgotado_hoje"]:
                            return self.send_json(
                                {"erro": f'"{_p["nome"]}" acabou hoje e '
                                         "nao pode ser lancado. Avise o "
                                         "administrador se voltou."}, 400)
                    meia = 1 if (e.get("meia") or prod2) else 0
                    if meia and not prod2:
                        return self.send_json(
                            {"erro": "Meia porção precisa da outra metade: "
                                     "monte meia + meia para completar uma "
                                     "porção inteira."}, 400)
                    if meia and not (prod["permite_meia"]
                                     and prod2["permite_meia"]):
                        return self.send_json(
                            {"erro": "Este produto não permite meia porção."}, 400)
                    try:
                        qtd = int(e.get("qtd") or 1)
                    except (TypeError, ValueError):
                        return self.send_json({"erro": "quantidade invalida"}, 400)
                    preco = (round(round(prod["preco"] / 2, 2)
                                   + round(prod2["preco"] / 2, 2), 2)
                             if meia else prod["preco"])
                    validados.append((prod, preco, max(1, min(999, qtd)), meia,
                                      _txt(e.get("obs"), 200), prod2))
                chave_dup = ("lancar", user["id"], cid,
                             tuple(sorted((v[0]["id"], v[2], v[3],
                                           v[5]["id"] if v[5] else 0)
                                          for v in validados)))
                if _duplicado(chave_dup):
                    return self.send_json(
                        {"ok": True, "duplicado": True,
                         "comanda": comanda_dict(conn, row, taxa_padrao(cfg)),
                         "lancados": {"itens": 0, "valor": 0},
                         "impressao": {"ok": True, "impresso": False,
                                       "itens": [], "grupos": []}})
                novos_ids = []
                lote = secrets.token_hex(6)
                for prod, preco, qtd, meia, obs, prod2 in validados:
                    destino = _destino_item(conn, prod, prod2)
                    cur = conn.execute(
                        "INSERT INTO itens(comanda_id,produto_id,nome,preco,qtd,obs,meia,"
                        "produto2_id,nome2,criado_em,impressora_id,impressora_nome,lote)"
                        " VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        (cid, prod["id"], prod["nome"], preco, qtd, obs,
                         meia, prod2["id"] if prod2 else None,
                         prod2["nome"] if prod2 else "", agora(),
                         destino["id"] if destino else None,
                         destino["nome"] if destino else "", lote))
                    novos_ids.append(cur.lastrowid)
                conn.commit()  # lancado antes de imprimir: nada se perde
                novos = [dict(r) for r in conn.execute(
                    "SELECT i.*, CASE WHEN i.impressora_id IS NOT NULL"
                    " OR COALESCE(i.impressora_nome,'')<>'' THEN 1 ELSE 0 END"
                    " AS vai_cozinha FROM itens i"
                    " WHERE i.id IN (%s) ORDER BY i.id"
                    % ",".join("?" * len(novos_ids)), novos_ids)]
                para_imprimir = [i for i in novos if i["vai_cozinha"]]
                if para_imprimir:
                    impressao = enviar_itens_impressoras(
                        conn, cfg, row, para_imprimir)
                else:
                    impressao = {"ok": True, "impresso": False, "itens": [],
                                 "grupos": [], "sem_impressao": True}
                row = conn.execute("SELECT * FROM comandas WHERE id=?",
                                   (cid,)).fetchone()
                return self.send_json({
                    "ok": True,
                    "comanda": comanda_dict(conn, row, taxa_padrao(cfg)),
                    "lancados": {
                        "itens": sum(i["qtd"] for i in novos),
                        "valor": round(sum(i["preco"] * i["qtd"]
                                           for i in novos), 2)},
                    "impressao": impressao})
            if path == "/api/comandas/item/remover":
                if not conn.execute("SELECT 1 FROM comandas WHERE id=? AND status='aberta'",
                                    (dados.get("comanda_id"),)).fetchone():
                    return self.send_json({"erro": "Esta comanda já foi fechada ou cancelada."}, 400)
                row0 = conn.execute("SELECT * FROM comandas WHERE id=?",
                                    (dados.get("comanda_id"),)).fetchone()
                item = conn.execute("SELECT * FROM itens WHERE id=? AND comanda_id=?",
                                    (dados.get("item_id"), dados.get("comanda_id"))).fetchone()
                if item and (item["pago_cent"] or 0) > 0:
                    return self.send_json(
                        {"erro": "Este item ja tem pagamento registrado e nao "
                                 "pode ser removido da comanda."}, 400)
                if item:
                    antes = comanda_dict(conn, row0, taxa_padrao(cfg))
                    novo_sub = antes["subtotal"] - item["preco"] * item["qtd"]
                    novo_total = max(0.0, round(
                        novo_sub * (1 + taxa_padrao(cfg) / 100.0) - row0["desconto"], 2))
                    if novo_total < antes["total_pago"] - 0.005:
                        return self.send_json(
                            {"erro": "Nao da para remover: o total ficaria menor que o "
                                     "valor ja pago parcialmente nesta comanda."}, 400)
                conn.execute("DELETE FROM itens WHERE id=? AND comanda_id=?",
                             (dados.get("item_id"), dados.get("comanda_id")))
                conn.commit()
                row = conn.execute("SELECT * FROM comandas WHERE id=?",
                                   (dados.get("comanda_id"),)).fetchone()
                return self.send_json({"comanda": comanda_dict(conn, row, taxa_padrao(cfg))})
            if path == "/api/comandas/enviar-cozinha":
                cid = dados.get("comanda_id")
                row = conn.execute("SELECT * FROM comandas WHERE id=?", (cid,)).fetchone()
                if not row or row["status"] != "aberta":
                    return self.send_json({"erro": "Esta comanda já foi fechada ou cancelada."}, 400)
                # pendentes = itens com destino de impressao ainda nao
                # enviados (foto do lancamento, por impressora)
                pendentes = [dict(r) for r in conn.execute(
                    "SELECT i.* FROM itens i"
                    " WHERE i.comanda_id=? AND i.enviado_cozinha=0"
                    " AND (i.impressora_id IS NOT NULL"
                    "      OR COALESCE(i.impressora_nome,'')<>'')"
                    " ORDER BY i.id", (cid,))]
                if not pendentes:
                    tem_item = conn.execute(
                        "SELECT COUNT(*) c FROM itens WHERE comanda_id=?",
                        (cid,)).fetchone()["c"]
                    return self.send_json({
                        "ok": True, "impresso": False, "itens": [],
                        "grupos": [],
                        "mensagem": ("Não há itens para impressão nesta comanda."
                                     if tem_item else
                                     "nenhum item novo para enviar")})
                return self.send_json(
                    enviar_itens_impressoras(conn, cfg, row, pendentes))
            if path == "/api/comandas/conferencia":
                cid = dados.get("comanda_id")
                row = conn.execute("SELECT * FROM comandas WHERE id=?", (cid,)).fetchone()
                if not row or row["status"] not in ("aberta", "fechada"):
                    return self.send_json({"erro": "comanda nao encontrada ou encerrada"}, 400)
                c = comanda_dict(conn, row, taxa_padrao(cfg))
                if row["status"] == "aberta" and not c["itens"]:
                    return self.send_json(
                        {"erro": "Nada lancado na mesa ainda: lance um item "
                                 "antes de imprimir a conferencia."}, 400)
                texto = texto_conferencia(cfg, c)
                impresso, tem_ip = _imprimir_conferencia(conn, cfg, texto)
                if tem_ip and not impresso:
                    return self.send_json({
                        "ok": False, "impresso": False, "erro_impressora": True,
                        "texto": texto, "mesa": row["mesa"],
                        "mensagem": "A impressora da conferencia nao respondeu. "
                                    "Confira se ela esta ligada e tente de "
                                    "novo — a comanda continua aberta, sem "
                                    "alteracao."})
                # registra a conferencia realizada (termica impressa ou
                # tela de impressao do navegador aberta). Se a termica
                # configurada falhou, cai no retorno acima e NAO registra.
                if row["status"] == "aberta":
                    conn.execute(
                        "UPDATE comandas SET conferencia_em=?,"
                        " conferencia_usuario=?, conferencia_hash=? WHERE id=?",
                        (agora(), nome_user, _hash_conferencia(c), cid))
                    conn.commit()
                    row = conn.execute("SELECT * FROM comandas WHERE id=?",
                                       (cid,)).fetchone()
                    c = comanda_dict(conn, row, taxa_padrao(cfg))
                return self.send_json({"ok": True, "impresso": impresso,
                                       "texto": texto, "mesa": row["mesa"],
                                       "comanda": c})
            if path == "/api/comandas/conta-pedida":
                cid = dados.get("comanda_id")
                row = conn.execute("SELECT * FROM comandas WHERE id=?",
                                   (cid,)).fetchone()
                if not row or row["status"] != "aberta":
                    return self.send_json({"erro": "comanda nao esta aberta"}, 400)
                if not row["conta_pedida_em"] and not conn.execute(
                        "SELECT 1 FROM itens WHERE comanda_id=?",
                        (cid,)).fetchone():
                    return self.send_json(
                        {"erro": "Nada lancado na comanda ainda."}, 400)
                novo = None if row["conta_pedida_em"] else agora()
                conn.execute("UPDATE comandas SET conta_pedida_em=? WHERE id=?",
                             (novo, cid))
                conn.commit()
                row = conn.execute("SELECT * FROM comandas WHERE id=?",
                                   (cid,)).fetchone()
                return self.send_json({
                    "ok": True, "conta_pedida_em": novo,
                    "comanda": comanda_dict(conn, row, taxa_padrao(cfg))})
            if path == "/api/comandas/fechar":
                cid = dados.get("comanda_id")
                row = conn.execute("SELECT * FROM comandas WHERE id=?", (cid,)).fetchone()
                if not row or row["status"] != "aberta":
                    return self.send_json({"erro": "comanda nao esta aberta"}, 400)
                # v7: so fecha com a conferencia impressa e atualizada.
                # Lancamento/pagamento depois da impressao desatualiza a
                # conferencia (hash) e exige imprimir de novo. O bloqueio
                # e no servidor: tela antiga/outro aparelho nao fecha.
                c = comanda_dict(conn, row, taxa_padrao(cfg))
                if not c["itens"]:
                    return self.send_json(
                        {"erro": "Nada lancado na mesa ainda: lance um item "
                                 "antes de fechar, ou cancele a comanda."}, 400)
                if not c["conferencia_atualizada"]:
                    return self.send_json(
                        {"erro": "Imprima a conferência antes de fechar a mesa.",
                         "conferencia_pendente": True}, 400)
                # forma de pagamento nao e perguntada (controle pela
                # maquininha): grava vazio. Taxa padrao das Configuracoes;
                # desconto nao e perguntado
                # (fica o que ja estiver gravado, normalmente 0)
                conn.execute("UPDATE comandas SET taxa_percent=? WHERE id=?",
                             (taxa_padrao(cfg), cid))
                row = conn.execute("SELECT * FROM comandas WHERE id=?", (cid,)).fetchone()
                c = comanda_dict(conn, row, taxa_padrao(cfg))
                conn.execute(
                    "UPDATE comandas SET status='fechada', fechamento=?, forma_pagamento=?,"
                    " total=? WHERE id=? AND status='aberta'",
                    (agora(), "", c["total_calculado"], cid))
                conn.execute("DELETE FROM mesas_juntadas WHERE comanda_id=?", (cid,))
                # baixa automatica de estoque dos produtos vendidos
                vendidos = {}
                for i in c["itens"]:
                    if i.get("produto2_id"):
                        # meia+meia: baixa 0,5 de cada metade (v15)
                        for pid in (i["produto_id"], i["produto2_id"]):
                            if pid:
                                vendidos[pid] = (vendidos.get(pid, 0)
                                                 + i["qtd"] * 0.5)
                    elif i["produto_id"]:
                        vendidos[i["produto_id"]] = (vendidos.get(i["produto_id"], 0)
                                                     + i["qtd"] * (0.5 if i.get("meia") else 1))
                for pid, qtd in vendidos.items():
                    prod = conn.execute("SELECT * FROM produtos WHERE id=?", (pid,)).fetchone()
                    if prod and prod["controla_estoque"]:
                        movimentar_estoque(
                            conn, prod, -qtd, "saida_venda",
                            f"delivery {c['rotulo']}" if c["tipo"] == "delivery"
                            else f"mesa {row['mesa']}", nome_user, comanda_id=cid)
                conn.commit()
                backup_diario()
                valor_fechamento = c["saldo"]
                c["status"] = "fechada"
                c["total"] = c["total_calculado"]
                c["forma_pagamento"] = ""
                c["valor_fechamento"] = valor_fechamento
                c["saldo"] = 0.0
                # fechar nao imprime nada: a impressao para o cliente e
                # feita antes, pelo botao de conferencia
                return self.send_json({"comanda": c})
            if path == "/api/comandas/pagamento-parcial":
                cid = dados.get("comanda_id")
                row = conn.execute("SELECT * FROM comandas WHERE id=?", (cid,)).fetchone()
                if not row or row["status"] != "aberta":
                    return self.send_json({"erro": "comanda nao esta aberta"}, 400)
                # forma de pagamento nao e perguntada (maquininha)
                try:
                    valor = round(float(str(dados.get("valor")).replace(",", ".")), 2)
                except (TypeError, ValueError):
                    valor = 0.0
                c = comanda_dict(conn, row, taxa_padrao(cfg))
                if valor <= 0:
                    return self.send_json({"erro": "Informe um valor maior que zero."}, 400)
                if valor > c["saldo"] + 0.005:
                    return self.send_json(
                        {"erro": f"O valor e maior que o saldo da comanda "
                                 f"(R$ {c['saldo']:.2f})."}, 400)
                # v21: parte da divisao de conta — partes iguais (ex.: duas
                # de R$ 33,33) recebidas em seguida sao pagamentos distintos;
                # o duplo toque na MESMA parte continua deduplicado.
                divisao_id = str(dados.get("divisao_id") or "")[:40]
                try:
                    divisao_parte = int(dados.get("divisao_parte") or 0)
                except (TypeError, ValueError):
                    divisao_parte = 0
                if not 0 <= divisao_parte <= 20:
                    divisao_parte = 0
                if _duplicado(("pagamento", user["id"], cid, valor,
                               divisao_id, divisao_parte)):
                    return self.send_json(
                        {"duplicado": True,
                         "comanda": comanda_dict(conn, row, taxa_padrao(cfg))})
                conn.execute(
                    "INSERT INTO pagamentos_parciais(comanda_id,valor,forma_pagamento,usuario,criado_em)"
                    " VALUES(?,?,?,?,?)", (cid, valor, "", nome_user, agora()))
                conn.commit()
                row = conn.execute("SELECT * FROM comandas WHERE id=?", (cid,)).fetchone()
                return self.send_json({"comanda": comanda_dict(conn, row, taxa_padrao(cfg))})
            if path == "/api/comandas/pagamento-itens":
                # v1.28: pagamento parcial por item. O garcom seleciona
                # unidades de itens da comanda (ou uma parte da divisao
                # de um item entre pessoas) e o servidor calcula o valor
                # em centavos, com a taxa proporcional de cada item.
                # Registra um pagamento parcial comum (sem forma de
                # pagamento) e marca quanto de cada item ja foi pago.
                cid = dados.get("comanda_id")
                row = conn.execute("SELECT * FROM comandas WHERE id=?", (cid,)).fetchone()
                if not row or row["status"] != "aberta":
                    return self.send_json({"erro": "comanda nao esta aberta"}, 400)
                selecoes = dados.get("selecoes")
                if not isinstance(selecoes, list) or not 1 <= len(selecoes) <= 100:
                    return self.send_json(
                        {"erro": "Selecione ao menos um item para pagar."}, 400)
                c = comanda_dict(conn, row, taxa_padrao(cfg))
                por_id = {i["id"]: i for i in c["itens"]}
                vistos = set()
                calculadas = []  # (item, cobrar_cent, plano ou None, rotulo)
                for sel in selecoes:
                    if not isinstance(sel, dict):
                        return self.send_json({"erro": "Selecao invalida."}, 400)
                    try:
                        item_id = int(sel.get("item_id"))
                    except (TypeError, ValueError):
                        return self.send_json({"erro": "Item invalido."}, 400)
                    if item_id in vistos:
                        return self.send_json(
                            {"erro": "Item repetido na selecao."}, 400)
                    vistos.add(item_id)
                    item = por_id.get(item_id)
                    if item is None:
                        return self.send_json(
                            {"erro": "Item nao encontrado nesta comanda."}, 400)
                    restante = item["restante_cent"]
                    if restante <= 0:
                        return self.send_json(
                            {"erro": f'"{nome_item(item)}" ja esta pago.'}, 400)
                    aloc = item["valor_total_cent"]
                    plano = None
                    dividir = sel.get("dividir")
                    if dividir is not None:
                        if not isinstance(dividir, dict):
                            return self.send_json({"erro": "Divisao invalida."}, 400)
                        try:
                            pessoas = int(dividir.get("pessoas"))
                            partes = int(dividir.get("partes") or 1)
                            unidades = int(dividir.get("unidades") or 1)
                        except (TypeError, ValueError):
                            return self.send_json({"erro": "Divisao invalida."}, 400)
                        if not 2 <= pessoas <= 20:
                            return self.send_json(
                                {"erro": "Divida entre 2 e 20 pessoas."}, 400)
                        if not 1 <= unidades <= item["qtd"]:
                            return self.send_json(
                                {"erro": "Quantidade maior que a do item."}, 400)
                        plano_pessoas = int(item.get("divisao_pessoas") or 0)
                        plano_pagas = int(item.get("divisao_partes_pagas") or 0)
                        if plano_pessoas and plano_pagas < plano_pessoas:
                            # divisao ja comecada: segue o plano guardado,
                            # para as partes fecharem o valor dividido
                            if pessoas != plano_pessoas:
                                return self.send_json(
                                    {"erro": f'"{nome_item(item)}" ja esta '
                                             f"dividido entre {plano_pessoas} "
                                             "pessoas."}, 400)
                            if not 1 <= partes <= plano_pessoas - plano_pagas:
                                return self.send_json(
                                    {"erro": "Parte maior que o restante "
                                             "da divisao do item."}, 400)
                            base = int(item.get("divisao_total_cent") or 0)
                            lista = _partes_centavos(base, plano_pessoas)
                            cobrar = sum(lista[plano_pagas:plano_pagas + partes])
                            plano = (plano_pessoas, plano_pagas + partes, base)
                            rotulo = (f"{partes}/{plano_pessoas} de "
                                      f"{nome_item(item)}")
                        else:
                            if not 1 <= partes <= pessoas:
                                return self.send_json(
                                    {"erro": "Parte maior que a divisao "
                                             "do item."}, 400)
                            base = min(restante,
                                       round(aloc * unidades / item["qtd"]))
                            lista = _partes_centavos(base, pessoas)
                            cobrar = sum(lista[:partes])
                            plano = (pessoas, partes, base)
                            rotulo = f"{partes}/{pessoas} de {nome_item(item)}"
                    else:
                        try:
                            unidades = int(sel.get("unidades"))
                        except (TypeError, ValueError):
                            return self.send_json(
                                {"erro": "Quantidade invalida."}, 400)
                        if not 1 <= unidades <= item["qtd"]:
                            return self.send_json(
                                {"erro": "Quantidade maior que a do item."}, 400)
                        # selecionar unidades que completam o restante
                        # cobra exatamente o restante (ex.: a ultima
                        # parte de uma porcao dividida)
                        cobrar = min(restante,
                                     round(aloc * unidades / item["qtd"]))
                        rotulo = f"{unidades}x {nome_item(item)}"
                    cobrar = min(cobrar, restante)
                    if cobrar <= 0:
                        return self.send_json(
                            {"erro": "Valor selecionado invalido."}, 400)
                    calculadas.append((item, cobrar, plano, rotulo))
                total_cent = sum(x[1] for x in calculadas)
                saldo_cent = c["saldo_cent"]
                if saldo_cent <= 0:
                    return self.send_json(
                        {"erro": "Esta comanda ja esta sem saldo."}, 400)
                cobre_tudo = (sum(x[0]["restante_cent"] for x in calculadas)
                              >= sum(i["restante_cent"] for i in c["itens"]))
                # ja houve pagamento avulso (valor/dividir conta): pagar
                # todos os itens restantes cobra so o saldo, fechando
                # exatamente; selecao parcial acima do saldo e erro
                if total_cent > saldo_cent and not cobre_tudo:
                    return self.send_json(
                        {"erro": "O valor selecionado e maior que o saldo "
                                 f"da comanda (R$ {c['saldo']:.2f})."}, 400)
                cobrar_total = min(total_cent, saldo_cent)
                quitar_selecionados = cobrar_total >= saldo_cent
                pagamento_id = str(dados.get("pagamento_id") or "")[:60]
                if pagamento_id and _duplicado(
                        ("pagamento-itens", user["id"], cid, pagamento_id)):
                    return self.send_json(
                        {"duplicado": True,
                         "comanda": comanda_dict(conn, row, taxa_padrao(cfg))})
                detalhe = "Por item: " + "; ".join(x[3] for x in calculadas)
                itens_json = json.dumps([{
                    "item_id": x[0]["id"],
                    "antes": [int(x[0].get("pago_cent") or 0),
                              int(x[0].get("divisao_pessoas") or 0),
                              int(x[0].get("divisao_partes_pagas") or 0),
                              int(x[0].get("divisao_total_cent") or 0)],
                } for x in calculadas])
                conn.execute(
                    "INSERT INTO pagamentos_parciais(comanda_id,valor,"
                    "forma_pagamento,usuario,criado_em,detalhe,itens_json)"
                    " VALUES(?,?,?,?,?,?,?)",
                    (cid, cobrar_total / 100.0, "", nome_user, agora(),
                     detalhe[:240], itens_json))
                for item, cobrar, plano, _rotulo in calculadas:
                    novo_pago = (item["valor_total_cent"]
                                 if quitar_selecionados
                                 else item["pago_cent"] + cobrar)
                    if plano is not None:
                        pessoas, pagas, base = plano
                        if quitar_selecionados or pagas >= pessoas:
                            pessoas, pagas, base = 0, 0, 0
                        conn.execute(
                            "UPDATE itens SET pago_cent=?, divisao_pessoas=?,"
                            " divisao_partes_pagas=?, divisao_total_cent=?"
                            " WHERE id=? AND comanda_id=?",
                            (novo_pago, pessoas, pagas, base, item["id"], cid))
                    elif novo_pago >= item["valor_total_cent"]:
                        conn.execute(
                            "UPDATE itens SET pago_cent=?, divisao_pessoas=0,"
                            " divisao_partes_pagas=0, divisao_total_cent=0"
                            " WHERE id=? AND comanda_id=?",
                            (novo_pago, item["id"], cid))
                    else:
                        conn.execute(
                            "UPDATE itens SET pago_cent=?"
                            " WHERE id=? AND comanda_id=?",
                            (novo_pago, item["id"], cid))
                conn.commit()
                row = conn.execute("SELECT * FROM comandas WHERE id=?", (cid,)).fetchone()
                return self.send_json({
                    "comanda": comanda_dict(conn, row, taxa_padrao(cfg)),
                    "valor_pago": cobrar_total / 100.0})
            if path == "/api/comandas/estornar-pagamento":
                # v1.36: estorno de pagamento (admin, comanda aberta).
                # Apaga o registro e, se foi por item, devolve pago/
                # divisao dos itens ao estado de antes dele. Pagamento
                # antigo sem foto: reduz o pago dos itens na proporcao.
                if user["perfil"] != "admin":
                    return self.send_json(
                        {"erro": "So o administrador pode estornar."}, 403)
                cid = dados.get("comanda_id")
                try:
                    pid = int(dados.get("pagamento_id"))
                except (TypeError, ValueError):
                    return self.send_json({"erro": "Pagamento invalido."}, 400)
                row = conn.execute("SELECT * FROM comandas WHERE id=?", (cid,)).fetchone()
                if not row or row["status"] != "aberta":
                    return self.send_json({"erro": "comanda nao esta aberta"}, 400)
                pg = conn.execute(
                    "SELECT * FROM pagamentos_parciais WHERE id=? AND comanda_id=?",
                    (pid, cid)).fetchone()
                if not pg:
                    return self.send_json({"erro": "Pagamento nao encontrado."}, 400)
                foto = []
                try:
                    foto = json.loads(pg["itens_json"] or "[]")
                except Exception:
                    foto = []
                if foto:
                    for reg in foto:
                        antes = (list(reg.get("antes") or []) + [0, 0, 0, 0])[:4]
                        conn.execute(
                            "UPDATE itens SET pago_cent=?, divisao_pessoas=?,"
                            " divisao_partes_pagas=?, divisao_total_cent=?"
                            " WHERE id=? AND comanda_id=?",
                            (*[int(x or 0) for x in antes],
                             int(reg["item_id"]), cid))
                elif (pg["detalhe"] or "").startswith("Por item"):
                    # legado sem foto: tira o valor do pago dos itens,
                    # do mais recente para o mais antigo
                    falta = _centavos(pg["valor"])
                    for it in conn.execute(
                            "SELECT id,pago_cent FROM itens WHERE comanda_id=?"
                            " AND pago_cent>0 ORDER BY id DESC", (cid,)).fetchall():
                        if falta <= 0:
                            break
                        tira = min(int(it["pago_cent"]), falta)
                        novo = int(it["pago_cent"]) - tira
                        falta -= tira
                        if novo <= 0:
                            conn.execute(
                                "UPDATE itens SET pago_cent=0, divisao_pessoas=0,"
                                " divisao_partes_pagas=0, divisao_total_cent=0"
                                " WHERE id=?", (it["id"],))
                        else:
                            conn.execute(
                                "UPDATE itens SET pago_cent=? WHERE id=?",
                                (novo, it["id"]))
                conn.execute("DELETE FROM pagamentos_parciais WHERE id=?", (pid,))
                conn.commit()
                row = conn.execute("SELECT * FROM comandas WHERE id=?", (cid,)).fetchone()
                return self.send_json({
                    "comanda": comanda_dict(conn, row, taxa_padrao(cfg)),
                    "valor_estornado": pg["valor"]})
            if path == "/api/comandas/transferir":
                cid = dados.get("comanda_id")
                row = conn.execute("SELECT * FROM comandas WHERE id=?", (cid,)).fetchone()
                if not row or row["status"] != "aberta":
                    return self.send_json({"erro": "comanda nao esta aberta"}, 400)
                tipo = row["tipo"] or "salao"
                if dados.get("tipo_destino") and dados["tipo_destino"] != tipo:
                    return self.send_json(
                        {"erro": "Nao da para transferir entre salao e delivery. "
                                 "Transfira dentro do mesmo tipo de mesa."}, 400)
                try:
                    destino = int(dados.get("mesa_destino") or 0)
                except (TypeError, ValueError):
                    destino = 0
                limite = num_mesas_delivery(cfg) if tipo == "delivery" else num_mesas(cfg)
                if not 1 <= destino <= limite:
                    return self.send_json({"erro": "mesa de destino invalida"}, 400)
                if destino == row["mesa"]:
                    return self.send_json({"erro": "A comanda ja esta nessa mesa."}, 400)
                ocupada = conn.execute(
                    "SELECT 1 FROM comandas WHERE mesa=? AND COALESCE(tipo,'salao')=?"
                    " AND status='aberta'", (destino, tipo)).fetchone() or conn.execute(
                    "SELECT 1 FROM mesas_juntadas j JOIN comandas c ON c.id=j.comanda_id"
                    " WHERE j.mesa=? AND j.tipo=? AND c.status='aberta'",
                    (destino, tipo)).fetchone()
                if ocupada:
                    return self.send_json(
                        {"erro": f"A mesa {rotulo_mesa(destino, tipo)} esta ocupada. "
                                 "Transferir so vai para mesa livre do mesmo tipo; "
                                 "para unir duas mesas ocupadas, use 'Juntar mesas'."}, 400)
                conn.execute("UPDATE comandas SET mesa=? WHERE id=? AND status='aberta'",
                             (destino, cid))
                conn.commit()
                row = conn.execute("SELECT * FROM comandas WHERE id=?", (cid,)).fetchone()
                return self.send_json({"comanda": comanda_dict(conn, row, taxa_padrao(cfg))})
            if path == "/api/comandas/juntar":
                cid = dados.get("comanda_id")
                row = conn.execute("SELECT * FROM comandas WHERE id=?", (cid,)).fetchone()
                if not row or row["status"] != "aberta":
                    return self.send_json({"erro": "comanda nao esta aberta"}, 400)
                tipo = row["tipo"] or "salao"
                if dados.get("tipo_outra") and dados["tipo_outra"] != tipo:
                    return self.send_json(
                        {"erro": "Nao da para juntar mesa do salao com delivery. "
                                 "Junte dentro do mesmo tipo de mesa."}, 400)
                try:
                    mesa_outra = int(dados.get("mesa_outra") or 0)
                except (TypeError, ValueError):
                    mesa_outra = 0
                if mesa_outra == row["mesa"]:
                    return self.send_json(
                        {"erro": "Nao da para juntar a mesa com ela mesma."}, 400)
                outra = conn.execute(
                    "SELECT * FROM comandas WHERE mesa=? AND COALESCE(tipo,'salao')=?"
                    " AND status='aberta'", (mesa_outra, tipo)).fetchone()
                if not outra:
                    # mesa juntada de outro grupo: junta o grupo inteiro dela
                    outra = conn.execute(
                        "SELECT c.* FROM mesas_juntadas j JOIN comandas c ON c.id=j.comanda_id"
                        " WHERE j.mesa=? AND j.tipo=? AND c.status='aberta'",
                        (mesa_outra, tipo)).fetchone()
                if not outra:
                    return self.send_json(
                        {"erro": f"A mesa {rotulo_mesa(mesa_outra, tipo)} nao esta ocupada. "
                                 "Juntar so une mesa ocupada do mesmo tipo; para mudar "
                                 "para mesa livre, use 'Transferir mesa'."}, 400)
                if outra["id"] == cid:
                    return self.send_json(
                        {"erro": "Essas mesas ja estao juntas na mesma comanda."}, 400)
                conn.execute("UPDATE itens SET comanda_id=? WHERE comanda_id=?",
                             (cid, outra["id"]))
                conn.execute("UPDATE pagamentos_parciais SET comanda_id=? WHERE comanda_id=?",
                             (cid, outra["id"]))
                # mesas do outro grupo passam a ficar juntas nesta comanda
                conn.execute("UPDATE mesas_juntadas SET comanda_id=? WHERE comanda_id=?",
                             (cid, outra["id"]))
                conn.execute(
                    "INSERT OR REPLACE INTO mesas_juntadas(mesa, tipo, comanda_id)"
                    " VALUES(?,?,?)", (outra["mesa"], tipo, cid))
                # encerrada como juntada: nao e venda, nao baixa estoque.
                # A(s) mesa(s) NAO ficam livres: ficam marcadas como juntas
                # na grade ate a comanda principal fechar/cancelar.
                conn.execute(
                    "UPDATE comandas SET status='juntada', fechamento=?, total=0"
                    " WHERE id=? AND status='aberta'", (agora(), outra["id"]))
                conn.commit()
                row = conn.execute("SELECT * FROM comandas WHERE id=?", (cid,)).fetchone()
                return self.send_json({"comanda": comanda_dict(conn, row, taxa_padrao(cfg))})
            if path == "/api/comandas/cancelar":
                if conn.execute("SELECT 1 FROM pagamentos_parciais WHERE comanda_id=?",
                                (dados.get("comanda_id"),)).fetchone():
                    return self.send_json(
                        {"erro": "Esta comanda ja tem pagamento parcial registrado e "
                                 "nao pode ser cancelada. Feche a conta pelo saldo."}, 400)
                cur = conn.execute(
                    "UPDATE comandas SET status='cancelada', fechamento=?"
                    " WHERE id=? AND status='aberta'",
                    (agora(), dados.get("comanda_id")))
                if cur.rowcount:
                    conn.execute("DELETE FROM mesas_juntadas WHERE comanda_id=?",
                                 (dados.get("comanda_id"),))
                conn.commit()
                if cur.rowcount == 0:
                    return self.send_json(
                        {"erro": "Esta comanda já foi fechada ou cancelada "
                                 "e não pode ser cancelada."}, 400)
                return self.send_json({"ok": True})
        return self.send_json({"erro": "rota nao encontrada"}, 404)


def main():
    init_db()
    backup_diario()
    with db() as conn:
        cfg = config(conn)
    # apos atualizacao o processo se relanca: a porta pode levar um
    # instante para liberar, entao tenta por alguns segundos
    servidor = None
    for _ in range(25):
        try:
            servidor = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
            break
        except OSError:
            time.sleep(0.2)
    if servidor is None:
        raise SystemExit(f"Nao consegui abrir a porta {PORT} (outro sistema rodando?).")
    print(f"Sistema do bar v{VERSAO} rodando em http://localhost:{PORT}")
    print(f"Nos celulares (mesma rede Wi-Fi): http://IP-DESTE-COMPUTADOR:{PORT}")
    with db() as conn:
        imps = impressoras_list(conn)
    print(f"Mesas: {num_mesas(cfg)} + {num_mesas_delivery(cfg)} delivery | "
          f"Taxa de servico padrao: {taxa_padrao(cfg)}% | Impressoras: "
          + (", ".join(f"{i['nome']} ({i['ip'] or 'navegador'})" for i in imps)
             or "nenhuma"))
    # v19: verificacao automatica ao iniciar + a cada 6 horas
    threading.Thread(target=_thread_auto_atualizacao, daemon=True).start()
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nEncerrado.")


if __name__ == "__main__":
    main()
