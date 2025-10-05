#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Servidor para Hostinger - Apenas Painel Motoristas
"""

import os
import sqlite3
from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from werkzeug.security import generate_password_hash, check_password_hash
import json
from datetime import datetime, timedelta

app = Flask(__name__)
app.secret_key = 'sua_chave_secreta_hostinger'

# Configurações para Hostinger
ONLINE_MODE = True
PORT = int(os.environ.get('PORT', 5000))

# Simulação de RFID para ambiente online
class RfidSimulator:
    def __init__(self):
        self.connected = True
        self.last_uid = None
        self.simulated_uids = [
            "12345678",
            "87654321", 
            "ABCD1234",
            "EFGH5678"
        ]
        self.uid_index = 0
    
    def simular_leitura(self):
        """Simular leitura de RFID"""
        if self.uid_index < len(self.simulated_uids):
            uid = self.simulated_uids[self.uid_index]
            self.uid_index = (self.uid_index + 1) % len(self.simulated_uids)
            return uid
        return None

# Instância global do simulador
rfid_simulator = RfidSimulator()

def conectar_banco():
    """Conectar ao banco de dados"""
    try:
        conn = sqlite3.connect('tags.db')
        conn.row_factory = sqlite3.Row
        return conn
    except Exception as e:
        print(f"[BANCO] Erro ao conectar: {e}")
        return None

def verificar_tabelas():
    """Verificar se as tabelas existem"""
    conn = conectar_banco()
    if not conn:
        return False
    
    try:
        cursor = conn.cursor()
        
        # Verificar tabelas necessárias
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name IN ('funcionarios', 'carregamentos', 'tags')")
        tables = cursor.fetchall()
        
        if len(tables) < 3:
            print("[BANCO] Tabelas não encontradas. Criando...")
            
            # Criar tabelas se não existirem
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS funcionarios (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    nome TEXT NOT NULL,
                    caminhao TEXT UNIQUE NOT NULL,
                    senha TEXT NOT NULL,
                    funcao_id INTEGER DEFAULT 2,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS carregamentos (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    prefixo TEXT NOT NULL,
                    cliente TEXT,
                    caminhao TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS tags (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    uid TEXT NOT NULL,
                    prefixo TEXT NOT NULL,
                    tipo TEXT NOT NULL,
                    caminhao TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Inserir dados de teste se necessário
            cursor.execute("SELECT COUNT(*) FROM funcionarios")
            if cursor.fetchone()[0] == 0:
                cursor.execute("""
                    INSERT INTO funcionarios (nome, caminhao, senha, funcao_id) VALUES
                    ('Motorista Teste', 'Caminhão 01', ?, 2)
                """, (generate_password_hash('123'),))
                
                cursor.execute("""
                    INSERT INTO carregamentos (prefixo, cliente, caminhao) VALUES
                    ('TESTE123', 'Cliente Teste', 'Caminhão 01')
                """)
                
                cursor.execute("""
                    INSERT INTO tags (uid, prefixo, tipo, caminhao) VALUES
                    ('12345678', 'TESTE123', 'saida', 'Caminhão 01'),
                    ('87654321', 'TESTE123', 'retorno', 'Caminhão 01')
                """)
            
            conn.commit()
            print("[BANCO] Tabelas criadas com sucesso!")
        
        return True
        
    except Exception as e:
        print(f"[BANCO] Erro ao verificar tabelas: {e}")
        return False
    finally:
        conn.close()

# Verificar tabelas na inicialização
verificar_tabelas()

# ROTAS PRINCIPAIS

@app.route('/')
def index():
    """Página inicial - Redireciona para login motorista"""
    return redirect(url_for('login_motorista'))

@app.route('/login-motorista')
def login_motorista():
    """Página de login para motoristas"""
    return render_template('login_motorista_hostinger.html')

@app.route('/api/caminhoes-publicos')
def api_caminhoes_publicos():
    """API para obter caminhões públicos"""
    try:
        conn = conectar_banco()
        if not conn:
            return jsonify({"erro": "Erro de conexão com banco"}), 500
        
        cursor = conn.cursor()
        cursor.execute("SELECT id, caminhao FROM funcionarios WHERE funcao_id = 2 ORDER BY caminhao")
        caminhoes = cursor.fetchall()
        
        return jsonify({
            "caminhoes": [{"id": c[0], "caminhao": c[1]} for c in caminhoes]
        })
        
    except Exception as e:
        print(f"[API] Erro ao obter caminhões: {e}")
        return jsonify({"erro": "Erro interno"}), 500
    finally:
        if conn:
            conn.close()

@app.route('/api/login-motorista', methods=['POST'])
def api_login_motorista():
    """API para login de motoristas"""
    try:
        data = request.get_json()
        caminhao_id = data.get('caminhao_id')
        senha = data.get('senha')
        
        if not caminhao_id or not senha:
            return jsonify({
                "sucesso": False,
                "mensagem": "Dados incompletos"
            }), 400
        
        conn = conectar_banco()
        if not conn:
            return jsonify({
                "sucesso": False,
                "mensagem": "Erro de conexão"
            }), 500
        
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, nome, caminhao, senha 
            FROM funcionarios 
            WHERE id = ? AND funcao_id = 2
        """, (caminhao_id,))
        
        funcionario = cursor.fetchone()
        
        if funcionario and check_password_hash(funcionario[3], senha):
            session['user_id'] = funcionario[0]
            session['nome'] = funcionario[1]
            session['caminhao'] = funcionario[2]
            session['caminhao_id'] = funcionario[0]
            
            return jsonify({
                "sucesso": True,
                "mensagem": "Login realizado com sucesso",
                "usuario": {
                    "id": funcionario[0],
                    "nome": funcionario[1],
                    "caminhao": funcionario[2]
                }
            })
        else:
            return jsonify({
                "sucesso": False,
                "mensagem": "Caminhão ou senha inválidos"
            }), 401
            
    except Exception as e:
        print(f"[API] Erro no login: {e}")
        return jsonify({
            "sucesso": False,
            "mensagem": "Erro interno"
        }), 500
    finally:
        if conn:
            conn.close()

@app.route('/motorista')
def painel_motorista():
    """Painel do motorista"""
    if 'user_id' not in session:
        return redirect(url_for('login_motorista'))
    
    return render_template('motorista_painel_hostinger.html')

@app.route('/api/usuario-atual')
def api_usuario_atual():
    """API para obter dados do usuário atual"""
    if 'user_id' not in session:
        return jsonify({"erro": "Não autenticado"}), 401
    
    return jsonify({
        "id": session.get('user_id'),
        "nome": session.get('nome'),
        "caminhao": session.get('caminhao'),
        "caminhao_id": session.get('caminhao_id')
    })

@app.route('/api/dados-motorista/<int:caminhao_id>')
def api_dados_motorista(caminhao_id):
    """API para obter dados específicos do motorista"""
    if 'user_id' not in session:
        return jsonify({"erro": "Não autenticado"}), 401
    
    try:
        conn = conectar_banco()
        if not conn:
            return jsonify({"erro": "Erro de conexão"}), 500
        
        cursor = conn.cursor()
        
        # Obter dados do motorista
        cursor.execute("""
            SELECT nome, caminhao 
            FROM funcionarios 
            WHERE id = ? AND funcao_id = 2
        """, (caminhao_id,))
        
        motorista = cursor.fetchone()
        if not motorista:
            return jsonify({"erro": "Motorista não encontrado"}), 404
        
        # Obter estatísticas
        cursor.execute("""
            SELECT 
                COUNT(DISTINCT c.prefixo) as total_carregamentos,
                COUNT(t.id) as total_tags,
                COUNT(CASE WHEN t.tipo = 'retorno' THEN 1 END) as tags_retorno
            FROM carregamentos c
            LEFT JOIN tags t ON c.prefixo = t.prefixo AND t.caminhao = ?
            WHERE c.caminhao = ?
        """, (motorista[1], motorista[1]))
        
        stats = cursor.fetchone()
        
        return jsonify({
            "motorista": {
                "nome": motorista[0],
                "caminhao": motorista[1]
            },
            "estatisticas": {
                "total_carregamentos": stats[0] or 0,
                "total_tags": stats[1] or 0,
                "tags_retorno": stats[2] or 0
            }
        })
        
    except Exception as e:
        print(f"[API] Erro ao obter dados do motorista: {e}")
        return jsonify({"erro": "Erro interno"}), 500
    finally:
        if conn:
            conn.close()

@app.route('/api/graficos-motorista/<int:caminhao_id>')
def api_graficos_motorista(caminhao_id):
    """API para dados dos gráficos do motorista"""
    if 'user_id' not in session:
        return jsonify({"erro": "Não autenticado"}), 401
    
    try:
        conn = conectar_banco()
        if not conn:
            return jsonify({"erro": "Erro de conexão"}), 500
        
        cursor = conn.cursor()
        
        # Obter caminhão real da sessão
        caminhao_real = session.get('caminhao', f'Caminhão {caminhao_id:02d}')
        
        # Dados para gráfico de tags por prefixo (apenas carregamentos que o motorista participou)
        cursor.execute("""
            SELECT
                c.prefixo,
                c.cliente,
                COUNT(CASE WHEN t.tipo = 'retorno' THEN 1 END) as tags_entregues,
                MAX(c.created_at) as ultima_data
            FROM carregamentos c
            INNER JOIN tags t ON c.prefixo = t.prefixo AND t.caminhao = ?
            GROUP BY c.prefixo, c.cliente
            ORDER BY ultima_data DESC
            LIMIT 10
        """, (caminhao_real,))
        
        tags_por_prefixo = cursor.fetchall()
        
        # Dados para evolução das entregas (últimos 7 dias) - apenas carregamentos que o motorista participou
        cursor.execute("""
            SELECT
                DATE(c.created_at) as data,
                COUNT(DISTINCT c.prefixo) as carregamentos,
                COUNT(CASE WHEN t.tipo = 'retorno' THEN 1 END) as tags_entregues
            FROM carregamentos c
            INNER JOIN tags t ON c.prefixo = t.prefixo AND t.caminhao = ?
            WHERE c.created_at >= date('now', '-7 days')
            GROUP BY DATE(c.created_at)
            ORDER BY data
        """, (caminhao_real,))
        
        evolucao_entregas = cursor.fetchall()
        
        # Dados para distribuição de entregas por prefixo (gráfico redondo) - apenas carregamentos que o motorista participou
        cursor.execute("""
            SELECT
                c.prefixo,
                COUNT(CASE WHEN t.tipo = 'retorno' THEN 1 END) as entregas
            FROM carregamentos c
            INNER JOIN tags t ON c.prefixo = t.prefixo AND t.caminhao = ?
            GROUP BY c.prefixo
            HAVING entregas > 0
            ORDER BY entregas DESC
            LIMIT 10
        """, (caminhao_real,))
        
        distribuicao_entregas = cursor.fetchall()
        
        return jsonify({
            "tags_por_prefixo": {
                "prefixos": [row[0] for row in tags_por_prefixo],
                "tags_entregues": [row[2] for row in tags_por_prefixo]
            },
            "evolucao_entregas": {
                "datas": [row[0] for row in evolucao_entregas],
                "carregamentos": [row[1] for row in evolucao_entregas],
                "tags_entregues": [row[2] for row in evolucao_entregas]
            },
            "distribuicao_entregas": {
                "prefixos": [row[0] for row in distribuicao_entregas],
                "quantidades": [row[1] for row in distribuicao_entregas]
            }
        })
        
    except Exception as e:
        print(f"[API] Erro ao obter dados dos gráficos: {e}")
        return jsonify({"erro": "Erro interno"}), 500
    finally:
        if conn:
            conn.close()

@app.route('/api/logout', methods=['POST'])
def api_logout():
    """API para logout"""
    session.clear()
    return jsonify({"sucesso": True, "mensagem": "Logout realizado"})

# ROTAS DE ERRO

@app.errorhandler(404)
def not_found(error):
    """Página não encontrada"""
    return redirect(url_for('login_motorista'))

@app.errorhandler(500)
def internal_error(error):
    """Erro interno"""
    return jsonify({"erro": "Erro interno do servidor"}), 500

if __name__ == '__main__':
    print("=" * 60)
    print("SERVIDOR HOSTINGER - PAINEL MOTORISTAS")
    print("=" * 60)
    print(f"[SERVIDOR] Modo: Online (Hostinger)")
    print(f"[SERVIDOR] Porta: {PORT}")
    print("=" * 60)
    print("Funcionalidades disponíveis:")
    print("  - Login de motoristas")
    print("  - Painel de motoristas")
    print("  - Gráficos e estatísticas")
    print("  - Banco de dados SQLite")
    print("=" * 60)
    
    app.run(host='0.0.0.0', port=PORT, debug=False)
