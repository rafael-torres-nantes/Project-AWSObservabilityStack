# 📊 AWS Observability Stack

Uma ferramenta de linha de comando (CLI) completa para monitoramento, debugging e análise de custos de ambientes AWS Serverless. Este projeto analisa sua infraestrutura (focada em Serverless/Lambda, API Gateway, etc.) e gera relatórios profissionais em `.xlsx`.

## 🚀 Features

- **Análise de Custos (Cost Explorer):** Tendências mensais, detecção de anomalias, previsão de gastos e sugestões de otimização (ex: migração para ARM64, funções ociosas).
- **Métricas de Performance (CloudWatch):** Taxa de erro, duração, throttles e invocações de todas as suas funções Lambda.
- **Rastreamento Distribuído (X-Ray):** Detecção de gargalos de performance e taxas de falha através do service graph.
- **Análise de Logs (Logs Insights):** Identificação automática de Cold Starts e sumarização de erros frequentes.
- **Health Score:** Um algoritmo que calcula uma nota de 0 a 100 (A-F) para a saúde da sua conta AWS nas dimensões de Confiabilidade, Performance, Custo e Operações.
- **Relatórios Excel (.xlsx):** Geração automática de planilhas formatadas com gráficos e abas detalhadas.

## 🛠️ Estrutura do Projeto

```text
├── config/              # Configurações centralizadas e leitura de variáveis de ambiente
├── reports/             # Pasta onde os relatórios .xlsx são salvos
├── src/
│   ├── analyzers/       # Lógica de negócio (Health Score, tendências de custo, gargalos)
│   ├── collectors/      # Integração com APIs da AWS (Boto3)
│   ├── reporters/       # Geração do relatório Excel usando openpyxl
│   ├── utils/           # Utilitários (sessão AWS, manipulação de datas, logs)
│   └── main.py          # Ponto de entrada da CLI (Click)
└── tests/               # Testes unitários com Pytest
```

## ⚙️ Como Configurar

1. **Clone/Abra o repositório**
2. **Crie e ative o ambiente virtual:**
   ```bash
   python -m venv venv
   # No Windows:
   venv\Scripts\activate
   # No Linux/Mac:
   source venv/bin/activate
   ```
3. **Instale as dependências:**
   ```bash
   pip install -r requirements.txt
   pip install -r requirements-dev.txt  # Opcional, para rodar testes
   ```
4. **Configure o ambiente:**
   Copie o arquivo de exemplo e edite com o seu profile da AWS:
   ```bash
   copy .env.example .env
   ```
   *Certifique-se de ter suas credenciais AWS configuradas em `~/.aws/credentials` ou via `aws configure`.*

## 💻 Como Usar

A CLI possui comandos modulares. Para rodar, execute o arquivo principal:

### 1. Gerar Relatório Completo (Excel)
Gera o relatório `.xlsx` dos últimos 3 meses (padrão):
```bash
python -m src.main report
```
Opções adicionais:
```bash
# Analisar os últimos 6 meses
python -m src.main report --months 6

# Pular a coleta do X-Ray e CloudWatch Logs (muito mais rápido)
python -m src.main report --skip-xray --skip-logs

# Escolher o nome do arquivo de saída
python -m src.main report -o relatorio_q3.xlsx
```

### 2. Resumo Rápido de Custos (Terminal)
Exibe uma tabela no terminal com os serviços mais caros e a tendência de custo.
```bash
python -m src.main costs --months 1
```

### 3. Check Rápido de Saúde (Terminal)
Lista todas as funções Lambda da conta com suas configurações básicas.
```bash
python -m src.main health
```

## 🧪 Rodando os Testes

Para executar a suíte de testes unitários:
```bash
pytest
```
